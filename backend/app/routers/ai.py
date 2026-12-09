import json
import re
import uuid
from datetime import datetime, timedelta, timezone

from ..analytics import utcnow

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from .. import gemini
from ..access import agent_allowed, allowed_ids, denial, llm_facts, policy
from .attendance import summarize
from ..agents import AGENTS, BY_ID, ENGINE, route, score_for
from ..config import settings
from ..deps import Ctx, as_uuid, current
from ..ml import churn, demand, forecast_sales, overview, segmentation
from ..models import AIAgentRun, AIInsight, Appointment, Attendance, Branch, Business, Customer, Employee, InventoryItem, Sale
from . import records

router = APIRouter()


def scoped_data(ctx: Ctx, branch_id: str | None = None) -> dict:
    """Everything an agent may see: only this business, only the caller's branches."""
    ids = set(ctx.branch_ids)
    if branch_id:
        b = as_uuid(branch_id, "branchId")
        if b not in ids:
            raise HTTPException(403, "You are not assigned to this branch.")
        ids = {b}
    db, bid = ctx.db, ctx.business_id
    rows = lambda M: db.scalars(select(M).where(M.business_id == bid, M.branch_id.in_(ids or [uuid.uuid4()]))).all()  # noqa: E731
    branches = [b for b in db.scalars(select(Branch).where(Branch.business_id == bid).order_by(Branch.created_at)) if b.id in ids]
    return {"branches": [{"id": str(b.id), "name": b.name} for b in branches], "sales": records.ser_sales(db, bid, rows(Sale)), "customers": records.ser_customers(db, bid, rows(Customer)),
            "inventory": records.ser_inventory(db, bid, rows(InventoryItem)), "employees": records.ser_employees(db, bid, rows(Employee)), "appointments": records.ser_appointments(db, bid, rows(Appointment)),
            "attendance": {r["employeeId"]: r for r in summarize(db, bid, ids, utcnow().date() - timedelta(days=29), utcnow().date())}}


def _clean(m):
    t = str(m or "").strip()
    if not t:
        raise HTTPException(400, "Type a question first.")
    if len(t) > 500:
        raise HTTPException(400, "Keep questions under 500 characters.")
    return t


def _ai_label():
    return "gemini" if gemini.enabled() else "offline"


@router.get("/agents")
def agents(ctx: Ctx = Depends(current)):
    ctx.need("ai.use")
    ok = set(allowed_ids(ctx))
    return [{"id": a["id"], "name": a["name"], "status": "online", "ai": _ai_label()} for a in AGENTS if a["id"] in ok]


class RouteIn(BaseModel):
    message: str | None = None


@router.post("/agents/route")
def route_message(body: RouteIn, ctx: Ctx = Depends(current)):
    ctx.need("ai.use")
    allowed = allowed_ids(ctx)
    if not allowed:
        raise HTTPException(403, "No AI agents are available for your account.")
    return route(_clean(body.message), allowed)


class ChatIn(BaseModel):
    agentId: str
    message: str | None = None
    routed: bool = False
    online: bool = True  # the UI toggle: false forces fully offline answers


def _log(ctx, agent_id, text, routed, source, data=None, blocks=None):
    run = AIAgentRun(business_id=ctx.business_id, user_id=ctx.user.id, agent_id=agent_id, question=text[:500], routed=routed, source=source,
                     records_read=json.dumps({k: len(v) for k, v in (data or {}).items()}), blocks_returned=len(blocks or []), blocks=blocks,
                     confidential=bool(data and data.get("policy", {}).get("finance")))
    ctx.db.add(run)
    ctx.db.flush()
    return run


def _title(text):
    t = " ".join(text.split())
    return t if len(t) <= 80 else t[:77] + "…"


def _save_insight(ctx, run, source, model=None):
    ins = ctx.db.scalar(select(AIInsight).where(AIInsight.run_id == run.id))
    if not ins:
        ins = AIInsight(business_id=ctx.business_id, user_id=ctx.user.id, run_id=run.id, agent_id=run.agent_id, title=_title(run.question), question=run.question,
                        source="gemini" if source in ("gemini", "gemini-action") else "offline", model=model, blocks=run.blocks or [], confidential=run.confidential)
        ctx.db.add(ins)
        ctx.db.flush()
    return ins


def _gemini_context(agent_id: str, data: dict, ctx: Ctx) -> dict:
    """Small, role-scoped facts for Gemini. Excludes contact details and unrelated sensitive rows."""
    out = {"branches": data["branches"]}
    if agent_id == "staff":
        out["employees"] = [{k: e[k] for k in ("name", "position", "salary", "status", "performance", "branchName", "completed", "upcoming") if k != "salary" or ctx.is_owner}
                             for e in data["employees"]]
    elif agent_id == "inventory":
        out["inventory"] = [{k: i[k] for k in ("name", "category", "quantity", "reorderLevel", "status", "branchName")} for i in data["inventory"]]
    elif agent_id == "demand":
        out["appointments"] = [{k: a[k] for k in ("service", "date", "time", "status", "branchName")} for a in data["appointments"]]
    elif agent_id == "sales":
        out["sales"] = [{k: s[k] for k in ("item", "category", "amount", "payment", "status", "date", "branchName")} for s in data["sales"]]
    elif agent_id == "customers":
        out["customers"] = [{k: c[k] for k in ("name", "visits", "segment", "branchName") + (("totalSpend",) if ctx.can("finance.confidential") else ())} for c in data["customers"]]
    else:
        out.update({"sales": [{"amount": s["amount"], "status": s["status"], "date": s["date"], "branchName": s["branchName"]} for s in data["sales"]],
                    "inventory": [{"name": i["name"], "quantity": i["quantity"], "status": i["status"], "branchName": i["branchName"]} for i in data["inventory"]],
                    "employees": [{"name": e["name"], "performance": e["performance"], "status": e["status"], "branchName": e["branchName"]} for e in data["employees"]],
                    "customerCount": len(data["customers"]), "appointmentCount": len(data["appointments"])})
    return out


def _explicit_staff_request(message: str) -> bool:
    text = message.lower()
    return any(v in text for v in ("add", "create", "hire", "onboard")) and any(n in text for n in ("employee", "staff", "team member", "team", "stylist"))


def _action_matches_message(employee: dict, message: str, branches: list) -> bool:
    text = message.casefold()
    name, position = str(employee.get("name", "")).strip(), str(employee.get("position", "")).strip()
    branch = next((b for b in branches if employee.get("branchId") in (b["id"], b["name"])), None)
    if not name or name.casefold() not in text or not position or position.casefold() not in text or not branch:
        return False
    if len(branches) > 1 and branch["name"].casefold() not in text and branch["id"].casefold() not in text:
        return False
    salary = employee.get("salary")
    if salary is not None:
        wanted = round(float(salary), 2)
        amounts = [round(float(x.replace(",", "")), 2) for x in re.findall(r"\d[\d,]*(?:\.\d{1,2})?", message)]
        if wanted not in amounts:
            return False
    return True


@router.post("/agents/chat")
def chat(body: ChatIn, ctx: Ctx = Depends(current)):
    ctx.need("ai.use")
    text = _clean(body.message)
    if body.agentId not in ENGINE:
        raise HTTPException(400, "Unknown agent.")
    t0 = datetime.now(timezone.utc).isoformat()
    deny = lambda aid: ({"agentId": body.agentId, "at": t0, "source": "denied", "blocks": [{"type": "text", "text": denial(ctx, aid)}]})  # noqa: E731

    # 1. the chosen agent must be allowed for this role/permissions
    if not agent_allowed(ctx, body.agentId):
        _log(ctx, body.agentId, text, body.routed, "denied"); ctx.db.commit()
        return deny(body.agentId)
    # 2. the question may be about a topic this user is not allowed to see (e.g. staff asking for revenue)
    allowed = allowed_ids(ctx)
    topic = route(text)  # across all agents
    mine = len(score_for(body.agentId, text))
    if topic["score"] > mine and topic["agentId"] not in allowed:
        _log(ctx, topic["agentId"], text, body.routed, "denied"); ctx.db.commit()
        return deny(topic["agentId"])
    # 3. hand-off, only to agents this user may use
    r = route(text, allowed)
    if not body.routed and r["score"] > 0 and not r.get("restricted") and r["agentId"] != body.agentId and not mine:
        return {"agentId": body.agentId, "at": t0, "source": "offline", "blocks": [{"type": "handoff", "agentId": r["agentId"], "text": f"That sounds like a question for {r['agentName']}. I focus on a different area."}]}

    # 4. Read only the caller's tenant and assigned branches. Gemini receives a small, role-filtered view.
    data = scoped_data(ctx)
    data["policy"] = policy(ctx)
    blocks = None
    source = "offline"

    # 5. Gemini provides the main conversational answer and may request one server-validated employee create action.
    if gemini.enabled(body.online):
        biz = ctx.db.get(Business, ctx.business_id)
        out = gemini.respond(text, BY_ID[body.agentId]["name"], ctx.user.role, biz.type, _gemini_context(body.agentId, data, ctx))
        if out:
            reply = out["response"]
            action = out.get("action")
            if action and action.get("type") == "add_employee" and _explicit_staff_request(text):
                if not ctx.is_owner:
                    reply = "Only the business owner can add employees. I have not changed anything."
                else:
                    emp = action["employee"]
                    # Resolve a branch name only against the authenticated user's actual branch list.
                    branch = next((b for b in data["branches"] if emp.get("branchId") in (b["id"], b["name"])), None)
                    if not _action_matches_message(emp, text, data["branches"]):
                        reply = "Please include the employee's exact name, role, salary (if applicable), and branch so I can add the right person. Nothing was changed."
                    elif not branch:
                        reply = "I need the employee's name, role, and a valid branch before I can add them. Nothing was changed."
                    else:
                        rec = records.clean("employees", {"branchId": branch["id"], "name": emp["name"], "position": emp["position"], "salary": emp.get("salary")})
                        records.need_fields("employees", rec)
                        records.check_refs(ctx, rec)
                        rec["emp_code"] = records.next_emp_code(ctx.db, ctx.business_id)
                        obj = Employee(business_id=ctx.business_id, **rec)
                        ctx.db.add(obj)
                        ctx.db.flush()
                        created = records.ser_employees(ctx.db, ctx.business_id, [obj])[0]
                        reply = f"Added {created['name']} as {created['position']} at {created['branchName']} (employee ID {created['empCode']})."
                        if created.get("salary") is not None:
                            reply += f" Monthly salary: ₹{created['salary']:,.2f}."
                        source = "gemini-action"
            blocks = [{"type": "text", "text": reply}]
            if source != "gemini-action":
                source = "gemini"
        else:
            source = "offline-fallback"
    if blocks is None:
        blocks = ENGINE[body.agentId](data, text)
        if source == "offline-fallback":
            blocks.append({"type": "note", "text": "Online AI is unavailable right now, so this answer uses the offline analysis only."})
    run = _log(ctx, body.agentId, text, body.routed, source, data, blocks)
    if source in ("gemini", "gemini-action") and len(text.split()) > 2:  # don't save greetings as insights
        _save_insight(ctx, run, source, settings.gemini_model)
    ctx.db.commit()
    return {"agentId": body.agentId, "at": t0, "source": source, "blocks": blocks, "runId": str(run.id)}


# ---------- saved insights ----------
def _visible(ctx: Ctx, i: AIInsight) -> bool:
    if ctx.is_owner:
        return True
    return i.user_id == ctx.user.id and agent_allowed(ctx, i.agent_id) and (not i.confidential or ctx.can("finance.confidential"))


def _insight_out(ctx, i, authors):
    biz_agent = BY_ID.get(i.agent_id, {"name": i.agent_id})
    return {"id": str(i.id), "title": i.title, "question": i.question, "agentId": i.agent_id, "agentName": biz_agent["name"], "source": i.source, "model": i.model,
            "blocks": i.blocks, "createdAt": i.created_at.isoformat(), "author": authors.get(i.user_id, "—"), "mine": i.user_id == ctx.user.id}


class SaveIn(BaseModel):
    runId: str


@router.post("/ai/insights")
def save_insight(body: SaveIn, ctx: Ctx = Depends(current)):
    ctx.need("ai.use")
    run = ctx.db.scalar(select(AIAgentRun).where(AIAgentRun.id == as_uuid(body.runId, "runId"), AIAgentRun.business_id == ctx.business_id, AIAgentRun.user_id == ctx.user.id))
    if not run or not run.blocks:
        raise HTTPException(404, "That answer can’t be saved.")
    ins = _save_insight(ctx, run, run.source)
    ctx.db.commit()
    return _insight_out(ctx, ins, {ctx.user.id: ctx.user.name})


@router.get("/ai/insights")
def list_insights(ctx: Ctx = Depends(current)):
    ctx.need("ai.use")
    rows = ctx.db.scalars(select(AIInsight).where(AIInsight.business_id == ctx.business_id).order_by(AIInsight.created_at.desc()).limit(200)).all()
    from ..models import User
    authors = {u.id: u.name for u in ctx.db.scalars(select(User).where(User.business_id == ctx.business_id))}
    return [_insight_out(ctx, i, authors) for i in rows if _visible(ctx, i)][:100]


@router.delete("/ai/insights/{iid}")
def delete_insight(iid: str, ctx: Ctx = Depends(current)):
    ctx.need("ai.use")
    i = ctx.db.scalar(select(AIInsight).where(AIInsight.id == as_uuid(iid), AIInsight.business_id == ctx.business_id))
    if not i or not (ctx.is_owner or i.user_id == ctx.user.id):
        raise HTTPException(404, "Insight not found.")
    ctx.db.delete(i)
    ctx.db.commit()
    return {"removed": True}


def _analytics(fn, *perms):
    def h(branchId: str | None = None, ctx: Ctx = Depends(current)):
        for p in perms:
            if not ctx.can(p):
                raise HTTPException(403, "This report contains confidential customer spending. Ask the business owner for access." if p == "finance.confidential"
                                    else "You don’t have permission to view this report.")
        return fn(scoped_data(ctx, branchId or None))
    return h


for name, fn, perms in (("forecast", forecast_sales, ("analytics.view", "sales.view")), ("segmentation", segmentation, ("analytics.view", "finance.confidential")),
                        ("churn", churn, ("analytics.view", "finance.confidential")), ("demand", demand, ("analytics.view",))):
    router.add_api_route(f"/analytics/{name}", _analytics(fn, *perms), methods=["GET"])


@router.get("/analytics/overview")
def analytics_overview(branchId: str | None = None, ctx: Ctx = Depends(current)):
    ctx.need("analytics.view")
    data = scoped_data(ctx, branchId or None)
    permissions = {"sales": ctx.can("sales.view"), "customers": ctx.can("customers.manage"),
                   "inventory": ctx.can("inventory.manage"), "employees": ctx.can("employees.view"),
                   "appointments": ctx.can("appointments.manage")}
    for key, allowed in permissions.items():
        if not allowed:
            data[key] = []
    return {**overview(data), "available": permissions}
