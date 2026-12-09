"""Who may use which agent and which data. One place to read, one place to change.

OWNER   : every agent, every branch, all figures.
MANAGER : only the agents their permissions allow, only their assigned branches. Customer lifetime-spend rankings,
          revenue-at-risk and churn value need the 'finance.confidential' permission (the owner grants it per person).
STAFF   : Inventory and Demand agents only (stock counts and booking counts). No revenue, sales, customer spending,
          employee performance, or purchasing-cost figures.
Everything is enforced here on the server; the frontend only hides buttons."""
from .agents import AGENTS, BY_ID

AGENT_PERMS = {"sales": ["sales.view"], "customers": ["customers.manage"], "inventory": ["inventory.manage"],
               "staff": ["employees.view"], "analyst": ["sales.view", "analytics.view"], "demand": ["appointments.manage"]}
STAFF_AGENTS = {"inventory", "demand"}
TOPIC = {"sales": "sales and revenue", "customers": "customer information and spending", "inventory": "inventory", "staff": "staff performance",
         "analyst": "overall business performance", "demand": "appointment demand"}


def agent_allowed(ctx, agent_id: str) -> bool:
    if agent_id not in BY_ID or not ctx.can("ai.use"):
        return False
    if ctx.is_owner:
        return True
    if ctx.user.role == "STAFF" and agent_id not in STAFF_AGENTS:
        return False
    return all(ctx.can(p) for p in AGENT_PERMS[agent_id])


def allowed_ids(ctx) -> list:
    return [a["id"] for a in AGENTS if agent_allowed(ctx, a["id"])]


def denial(ctx, agent_id: str) -> str:
    topic = TOPIC.get(agent_id, "this information")
    if ctx.user.role == "STAFF":
        return f"Access restricted: your Staff role can’t view {topic}. Sales, revenue, customer spending and staff performance are limited to managers and the business owner."
    return f"Access restricted: your account doesn’t have permission to view {topic}. Ask the business owner to grant it in Settings → Team."


def policy(ctx) -> dict:
    """Flags the agents use to leave confidential fields out of their answers."""
    return {"role": ctx.user.role, "finance": ctx.can("finance.confidential"), "costs": ctx.user.role != "STAFF"}


# ---------- what may be sent to the online model ----------
PII_COLUMNS = {"Customer", "Employee", "Name"}


def llm_facts(blocks: list) -> list:
    """Reduce already-authorised answer blocks to compact facts for Gemini. Never raw records, never contact details,
    and person names are replaced by neutral labels (Customer 1, Employee 2...)."""
    facts = []
    for b in blocks:
        t = b["type"]
        if t == "metrics":
            facts.append({"metrics": [{k: m[k] for k in ("label", "value", "delta") if k in m} for m in b["items"]]})
        elif t == "table":
            cols = b["columns"]
            rows = []
            for i, r in enumerate(b["rows"][:8]):
                rows.append([f"{c} {i + 1}" if c in PII_COLUMNS else v for c, v in zip(cols, r)])
            facts.append({"table": b.get("caption") or "table", "columns": cols, "rows": rows})
        elif t == "bullets":
            facts.append({"findings": b["items"]})
        elif t == "text":
            facts.append({"summary": b["text"]})
    return facts
