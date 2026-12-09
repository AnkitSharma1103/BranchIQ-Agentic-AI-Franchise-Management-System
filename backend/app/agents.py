"""Rule-based specialist agents over real, tenant-scoped data. No free-form SQL and no LLM: each agent calls fixed,
read-only analytics over rows the caller is already authorised to see, and returns blocks the chat UI renders.
Agents only read; they never change stock, prices or money."""
import re
from datetime import timedelta

from .ml import DAY, churn, demand, inr, now, num, rnd, segmentation, ts

AGENTS = [
    {"id": "sales", "name": "Sam", "keywords": ["sale", "revenue", "income", "transaction", "payment", "compare", "branch", "growth", "turnover", "summar"]},
    {"id": "customers", "name": "Max", "keywords": ["customer", "client", "retention", "churn", "risk", "loyal", "vip", "high-value", "segment"]},
    {"id": "inventory", "name": "Mia", "keywords": ["stock", "inventory", "restock", "reorder", "product", "suppl", "out of stock"]},
    {"id": "staff", "name": "Ben", "keywords": ["staff", "employee", "stylist", "perform", "team", "productiv", "leave"]},
    {"id": "analyst", "name": "Lily", "keywords": ["analy", "weak", "improve", "recommend", "overall", "business", "strategy", "kpi", "health"]},
    {"id": "demand", "name": "Leo", "keywords": ["predict", "forecast", "demand", "future", "upcoming", "busy", "peak", "expected", "appointment", "booking"]},
]
BY_ID = {a["id"]: a for a in AGENTS}

T = lambda text: {"type": "text", "text": text}  # noqa: E731
M = lambda items: {"type": "metrics", "items": items}  # noqa: E731
TB = lambda cols, rows, caption=None: {"type": "table", "columns": cols, "rows": rows, **({"caption": caption} if caption else {})}  # noqa: E731
BL = lambda items: {"type": "bullets", "items": items}  # noqa: E731
REC = lambda items: {"type": "recommendations", "items": items}  # noqa: E731
CH = lambda kind, title, data, **o: {"type": "chart", "kind": kind, "title": title, "data": data, "format": "num", **o}  # noqa: E731
has = lambda msg, words: any(w in msg.lower() for w in words)  # noqa: E731
avg = lambda a: (sum(a) / len(a)) if a else 0  # noqa: E731
growth = lambda a, b: ((a - b) / b * 100) if b else 0  # noqa: E731
pc = lambda n: f"{n:+.1f}%"  # noqa: E731


def group(arr, kf, vf=lambda x: 1):
    m = {}
    for x in arr:
        m[kf(x)] = m.get(kf(x), 0) + vf(x)
    return m


def win(sales, frm, to):
    t = now()
    lo, hi = t - timedelta(days=frm), t - timedelta(days=to)
    return [s for s in sales if s["status"] == "Completed" and lo <= ts(s["date"]) < hi]


amt = lambda a: sum(s["amount"] for a_ in [a] for s in a_)  # noqa: E731


def dstr(d):
    from datetime import datetime
    if not d:
        return "—"
    x = datetime.fromisoformat(str(d)[:10])
    return f"{x.day} {x.strftime('%b')}"


def scope(d):
    return d["branches"][0]["name"] if len(d["branches"]) == 1 else f"{len(d['branches'])} branches"


# ---------- routing ----------
def score_for(agent_id, msg):
    return [k for k in BY_ID[agent_id]["keywords"] if k in msg.lower()] if agent_id in BY_ID else []


def route(msg, allowed=None):
    """allowed=None: consider every agent (used to detect restricted topics). Otherwise pick among the caller's allowed agents."""
    scored = sorted(((a, score_for(a["id"], msg)) for a in AGENTS), key=lambda x: -len(x[1]))
    best, hits = scored[0]
    if allowed is not None and best["id"] not in allowed:
        fb = BY_ID["analyst"] if "analyst" in allowed else BY_ID[allowed[0]] if allowed else best
        return {"agentId": fb["id"], "agentName": fb["name"], "score": len(hits), "confidence": 0.4, "fallback": True, "restricted": bool(hits),
                "reason": "That topic is restricted for your role." if hits else "No strong match."}
    if not hits:
        fb = BY_ID["analyst"] if allowed is None or "analyst" in allowed else BY_ID[allowed[0]]
        return {"agentId": fb["id"], "agentName": fb["name"], "score": 0, "confidence": 0.4, "fallback": True, "reason": f"No strong match, so {fb['name']} will take this one."}
    return {"agentId": best["id"], "agentName": best["name"], "score": len(hits), "confidence": min(0.98, 0.55 + 0.15 * len(hits)), "fallback": False, "reason": "Matched: " + ", ".join(hits[:3])}


# ---------- Sales ----------
def sales_agent(d, msg):
    cur, prev = win(d["sales"], 30, 0), win(d["sales"], 60, 30)
    rev, prev_rev = amt(cur), amt(prev)
    if not cur:
        return [T("There are no completed sales in the last 30 days for your branches yet. Record a sale and ask again.")]
    bc, bp, bt = group(cur, lambda s: s["branchName"], lambda s: s["amount"]), group(prev, lambda s: s["branchName"], lambda s: s["amount"]), group(cur, lambda s: s["branchName"])
    rows = sorted(({"n": b["name"], "c": bc.get(b["name"], 0), "p": bp.get(b["name"], 0), "t": bt.get(b["name"], 0)} for b in d["branches"]), key=lambda r: -r["c"])
    if has(msg, ["compare", "versus", " vs ", "rank", "best branch"]):
        top, low = rows[0], rows[-1]
        fastest = max(rows, key=lambda r: growth(r["c"], r["p"]))
        out = [T(f"Branch comparison for the last 30 days ({scope(d)}):"),
               CH("bar", "Revenue by branch", [{"label": r["n"], "value": r["c"], "value2": r["p"]} for r in rows], format="inr", series=[{"key": "value", "name": "Last 30 days"}, {"key": "value2", "name": "Prior 30 days"}]),
               TB(["Branch", "Revenue", "Share", "Sales", "Avg ticket", "Growth"], [[r["n"], inr(r["c"]), f"{rnd(r['c'] / rev * 100)}%", num(r["t"]), inr(r["c"] / r["t"] if r["t"] else 0), pc(growth(r["c"], r["p"]))] for r in rows]),
               BL([f"{top['n']} leads with {inr(top['c'])}" + (f", {inr(top['c'] - low['c'])} ahead of {low['n']}." if len(rows) > 1 else "."), f"{fastest['n']} is growing fastest at {pc(growth(fastest['c'], fastest['p']))}."])]
        if len(rows) > 1:
            out.append(REC([{"title": f"Lift {low['n']}", "detail": f"Run a weekday offer at {low['n']}. It earns {rnd(low['c'] / rev * 100)}% of revenue, the lowest share.", "impact": "Medium"}]))
        return out
    if has(msg, ["change", "trend", "increase", "decrease", "why", "drop", "rise"]):
        cc, cp = group(cur, lambda s: s["category"] or "Other", lambda s: s["amount"]), group(prev, lambda s: s["category"] or "Other", lambda s: s["amount"])
        cats = sorted(({"k": k, "c": cc.get(k, 0), "p": cp.get(k, 0), "ch": cc.get(k, 0) - cp.get(k, 0)} for k in set(cc) | set(cp)), key=lambda c: -abs(c["ch"]))
        up = next((c for c in cats if c["ch"] > 0), None)
        down = next((c for c in cats if c["ch"] < 0), None)
        ref = [s for s in d["sales"] if s["status"] == "Refunded" and ts(s["date"]) >= now() - timedelta(days=30)]
        sg = lambda x: f"{'+' if x >= 0 else '−'}{inr(abs(x))}"  # noqa: E731
        return [T(f"Revenue changes, last 30 days versus the 30 days before ({scope(d)}):"),
                M([{"label": "Revenue", "value": inr(rev), "delta": growth(rev, prev_rev)}, {"label": "Change", "value": sg(rev - prev_rev)}, {"label": "Sales", "value": num(len(cur)), "delta": growth(len(cur), len(prev))}]),
                CH("bar", "Change by category", [{"label": c["k"], "value": c["ch"]} for c in cats], format="inr", series=[{"key": "value", "name": "Change vs prior 30 days"}]),
                TB(["Category", "Last 30 days", "Prior 30 days", "Change"], [[c["k"], inr(c["c"]), inr(c["p"]), sg(c["ch"])] for c in cats]),
                BL([f"{up['k']} added the most (+{inr(up['ch'])})." if up else "No category grew.", f"{down['k']} fell the most (−{inr(abs(down['ch']))})." if down else "No category declined.",
                    f"{len(ref)} refund{'' if len(ref) == 1 else 's'} in the period ({inr(amt(ref))})."])]
    pay = group(cur, lambda s: s["payment"])
    top_pay = max(pay.items(), key=lambda x: x[1])
    cats = sorted(group(cur, lambda s: s["category"] or "Other", lambda s: s["amount"]).items(), key=lambda x: -x[1])
    top, low = rows[0], rows[-1]
    out = [T(f"Here’s the sales summary for the last 30 days ({scope(d)}):"),
           M([{"label": "Revenue", "value": inr(rev), "delta": growth(rev, prev_rev)}, {"label": "Sales", "value": num(len(cur)), "delta": growth(len(cur), len(prev))},
              {"label": "Avg ticket", "value": inr(rev / len(cur))}, {"label": "Top payment", "value": f"{top_pay[0]} ({rnd(top_pay[1] / len(cur) * 100)}%)"}]),
           TB(["Branch", "Revenue", "Growth"], [[r["n"], inr(r["c"]), pc(growth(r["c"], r["p"]))] for r in rows] + ([["Total", inr(rev), pc(growth(rev, prev_rev))]] if len(rows) > 1 else [])),
           BL([f"{top['n']} is the top-performing branch with {rnd(top['c'] / rev * 100)}% of revenue.", f"The {cats[0][0]} category is the biggest at {rnd(cats[0][1] / rev * 100)}% of sales."]
               + ([f"{low['n']} has the most room to grow ({pc(growth(low['c'], low['p']))})."] if len(rows) > 1 else []))]
    if len(rows) > 1:
        out.append(REC([{"title": f"Promote {low['n']}", "detail": f"A targeted offer at {low['n']} could improve footfall.", "impact": "Medium"}]))
    return out


# ---------- Customers ----------
def customer_agent(d, msg):
    cs = d["customers"]
    if not cs:
        return [T("There are no customers in your branches yet.")]
    fin = d.get("policy", {}).get("finance", True)
    if has(msg, ["risk", "churn", "lapse", "leaving", "lost"]):
        c = churn(d)
        metrics = [{"label": "High risk", "value": str(c["distribution"][2]["count"])}, {"label": "Medium risk", "value": str(c["distribution"][1]["count"])}] + ([{"label": "Revenue at risk (3 mo)", "value": inr(c["revenueAtRisk"])}] if fin else [])
        cols = ["Customer", "Branch", "Last visit", "Churn risk"] + (["Lifetime spend"] if fin else [])
        rows = [[r["name"], r["branchName"], f"{dstr(r['lastVisit'])} ({r['daysSince']}d ago)", f"{rnd(r['probability'] * 100)}%"] + ([inr(r["lifetimeValue"])] if fin else []) for r in c["atRisk"][:8]]
        recs = [x for x in c["recommendations"] if fin or "high-value" not in x["title"].lower()][:2]
        return [T(f"I scored {c['scored']} customers on how likely they are to stop visiting ({scope(d)}):"), M(metrics), TB(cols, rows), REC(recs)]
    if has(msg, ["high-value", "vip", "best customer", "top customer", "loyal"]) and not fin:
        return [T("Access restricted: high-value customer rankings include lifetime spending, which is confidential. Ask the business owner for ‘Confidential finance’ access.")]
    if has(msg, ["high-value", "vip", "best customer", "top customer", "loyal"]):
        s = segmentation(d)
        hv = s["segments"][0]
        return [T(f"Your high-value customers (₹25,000+ lifetime spend) across {scope(d)}:"),
                M([{"label": "High-value customers", "value": str(hv["count"])}, {"label": "Share of revenue", "value": f"{hv['revenueShare']}%"}, {"label": "Avg spend", "value": inr(hv["avgSpend"])}]),
                TB(["Customer", "Branch", "Visits", "Total spent", "Last visit"], [[r["name"], r["branchName"], str(r["visits"]), inr(r["totalSpend"]), dstr(r["lastVisit"])] for r in s["top"][:8]]),
                REC([{"title": "Reward your best customers", "detail": "Offer priority booking and a loyalty perk. They bring most of your revenue.", "impact": "High"}])]
    total, returning = len(cs), sum(1 for c in cs if c["visits"] >= 2)
    fresh = sum(1 for c in cs if now() - ts(c["joinedOn"]) <= timedelta(days=30))
    s = segmentation(d)
    return [T(f"Customer retention insights for {scope(d)}:"),
            M([{"label": "Retention rate", "value": f"{rnd(returning / total * 100)}%"}, {"label": "New (30 days)", "value": str(fresh)}, {"label": "Avg visits", "value": f"{avg([c['visits'] for c in cs]):.1f}"}]),
            CH("bar", "Customers by segment", [{"label": x["name"], "value": x["count"]} for x in s["segments"]]), BL(s["insights"] if fin else s["insights"][1:])]


# ---------- Inventory ----------
def inventory_agent(d, msg=""):
    need = sorted((i for i in d["inventory"] if i["status"] != "In stock"), key=lambda i: i["quantity"] / (i["reorderLevel"] or 1))
    if not need:
        return [T(f"All {len(d['inventory'])} products are above their reorder levels. Nothing to restock right now.")]
    order = lambda i: max(i["reorderLevel"] * 2 - i["quantity"], i["reorderLevel"])  # noqa: E731
    cost = sum(order(i) * i["unitPrice"] for i in need)
    out = [i for i in need if i["quantity"] == 0]
    recs = ([{"title": "Order out-of-stock items today", "detail": f"{', '.join(i['name'] for i in out[:3])}{' and more' if len(out) > 3 else ''} are at zero, so sales are being missed.", "impact": "High"}] if out else []) + [
        {"title": "Order to twice the reorder level", "detail": "This avoids repeat small orders and covers the weekend peak. Suggestions only: nothing is ordered automatically.", "impact": "Medium"}]
    costs = d.get("policy", {}).get("costs", True)
    metrics = [{"label": "Out of stock", "value": str(len(out))}, {"label": "Low stock", "value": str(len(need) - len(out))}] + ([{"label": "Est. reorder cost", "value": inr(cost)}] if costs else [])
    cols = ["Product", "Branch", "Stock", "Reorder at", "Order qty"] + (["Est. cost"] if costs else [])
    rows = [[i["name"], i["branchName"], str(i["quantity"]), str(i["reorderLevel"]), str(order(i))] + ([inr(order(i) * i["unitPrice"])] if costs else []) for i in need[:10]]
    return [T(f"{len(need)} of {len(d['inventory'])} products need restocking ({scope(d)}):"), M(metrics), TB(cols, rows), REC(recs)]


# ---------- Staff ----------
def staff_agent(d, msg):
    es = d["employees"]
    if not es:
        return [T("There are no employees in your branches yet.")]
    s = sorted(es, key=lambda e: -e["performance"])
    leave = [e for e in es if e["status"] == "On leave"]
    att = d.get("attendance", {})
    rate = lambda e: (att.get(e["id"]) or {}).get("rate")  # noqa: E731
    rates = [rate(e) for e in s if rate(e) is not None]
    row = lambda e: [e["name"], e["branchName"], e["position"], f"{e['performance']}%", str(e["completed"])] + ([f"{rate(e):.0f}%" if rate(e) is not None else "—"] if rates else [])  # noqa: E731
    top, low = s[:5], list(reversed(s[-3:]))
    cols = ["Employee", "Branch", "Position", "Performance", "Completed"] + (["Attendance (30d)"] if rates else [])
    metrics = [{"label": "Avg performance", "value": f"{rnd(avg([e['performance'] for e in s]))}%"}, {"label": "Employees", "value": str(len(s))}, {"label": "On leave", "value": str(len(leave))}] + ([{"label": "Avg attendance (30d)", "value": f"{avg(rates):.0f}%"}] if rates else [])
    base = [M(metrics), TB(cols, [row(e) for e in top], "Top performers")]
    if has(msg, ["top", "best", "leader"]):
        return [T(f"Your top performers across {scope(d)}:"), *base, BL([f"{top[0]['name']} ({top[0]['branchName']}) leads at {top[0]['performance']}%."])]
    recs = [{"title": f"Coach {low[0]['name']}", "detail": f"At {low[0]['performance']}%, {low[0]['name']} is the lowest. Pair them with {top[0]['name']} for a week.", "impact": "Medium"}]
    worst_att = min((e for e in s if rate(e) is not None), key=rate, default=None)
    if worst_att and rate(worst_att) < 85:
        recs.append({"title": f"Talk to {worst_att['name']} about attendance", "detail": f"Attendance is {rate(worst_att):.0f}% over the last 30 days.", "impact": "Medium"})
    if leave:
        recs.append({"title": "Check coverage", "detail": f"{len(leave)} employee{' is' if len(leave) == 1 else 's are'} on leave. Confirm weekend rosters.", "impact": "Low"})
    return [T(f"Staff performance overview for {scope(d)}:"), *base, TB(cols, [row(e) for e in low], "Needs support"), REC(recs)]


# ---------- Business analyst ----------
def analyst_agent(d, msg):
    cur, prev = win(d["sales"], 30, 0), win(d["sales"], 60, 30)
    rev = amt(cur)
    g = growth(rev, amt(prev))
    bc, bp = group(cur, lambda s: s["branchName"], lambda s: s["amount"]), group(prev, lambda s: s["branchName"], lambda s: s["amount"])
    sc = [{"n": b["name"], "c": bc.get(b["name"], 0), "g": growth(bc.get(b["name"], 0), bp.get(b["name"], 0)),
           "low": sum(1 for i in d["inventory"] if i["branchName"] == b["name"] and i["status"] != "In stock"),
           "perf": rnd(avg([e["performance"] for e in d["employees"] if e["branchName"] == b["name"]]))} for b in d["branches"]]
    weakest = min(sc, key=lambda x: x["g"], default=None)
    ch = churn(d)
    at_risk, low_stock = ch["distribution"][2]["count"], sum(1 for i in d["inventory"] if i["status"] != "In stock")
    past = [a for a in d["appointments"] if a["date"] < now().strftime("%Y-%m-%d")]
    cancel = sum(1 for a in past if a["status"] == "Cancelled") / len(past) * 100 if past else 0
    worst_staff = min(d["employees"], key=lambda e: e["performance"], default=None)
    weak = [x for x in [f"{weakest['n']} has the slowest revenue growth ({pc(weakest['g'])})." if weakest and len(sc) > 1 else None, f"{at_risk} customers are at high risk of leaving." if at_risk else None,
                        f"{low_stock} products are low or out of stock." if low_stock else None, f"{cancel:.0f}% of recent bookings were cancelled." if cancel > 8 else None,
                        f"{worst_staff['name']} is at {worst_staff['performance']}% performance." if worst_staff and worst_staff["performance"] < 75 else None] if x]
    recs = ([{"title": f"Run a promotion at {weakest['n']}", "detail": "Target weekday slots to lift footfall and close the growth gap.", "impact": "High"}] if weakest and len(sc) > 1 else []) \
        + ([{"title": "Launch a win-back campaign", "detail": f"Contact the {at_risk} high-risk customers this week.", "impact": "High"}] if at_risk else []) \
        + ([{"title": "Reorder low-stock products", "detail": "Place orders before the weekend peak.", "impact": "Medium"}] if low_stock else []) \
        + [{"title": "Review cancellations", "detail": "Add reminder messages 24 hours before each booking.", "impact": "Low"}]
    card = TB(["Branch", "Revenue (30d)", "Growth", "Low-stock items", "Avg staff score"], [[r["n"], inr(r["c"]), pc(r["g"]), str(r["low"]), f"{r['perf'] or '—'}%"] for r in sc], "Branch scorecard")
    if has(msg, ["weak"]):
        return [T(f"Weak spots I found across {scope(d)}:"), BL(weak or ["No major weaknesses found. Growth, stock and retention look healthy."]), card]
    if has(msg, ["recommend", "improve"]):
        return [T("Here’s what I’d do next, in priority order:"), REC(recs)]
    return [T(f"Business performance review for {scope(d)}:"),
            M([{"label": "Revenue (30d)", "value": inr(rev), "delta": g}, {"label": "Customers at high risk", "value": str(at_risk)}, {"label": "Cancellation rate", "value": f"{cancel:.0f}%"}, {"label": "Low-stock items", "value": str(low_stock)}]),
            card, BL(weak or ["No major weaknesses found."]), REC(recs[:3])]


# ---------- Demand ----------
def demand_agent(d, msg):
    f = demand(d)
    if has(msg, ["service", "high-demand", "popular", "busiest service"]):
        return [T(f"Service demand over the recent bookings ({scope(d)}):"), CH("bar", "Bookings by service", [{"label": s["service"], "value": s["bookings"]} for s in f["byService"][:8]]),
                TB(["Service", "Bookings", "Share", "Last 7 days vs before"], [[s["service"], str(s["bookings"]), f"{s['share']}%", f"{s['trend']:+d}%"] for s in f["byService"][:8]]), BL(f["insights"][:2])]
    out = [T(f"Expected appointments for the next two weeks ({scope(d)}):"),
           M([{"label": "Next 7 days", "value": str(f["expectedNext7"])}, {"label": "Already booked", "value": str(f["bookedNext7"])}, {"label": "Next 14 days", "value": str(f["expectedNext14"])}, {"label": "Busiest day", "value": f["peakDay"]}]),
           CH("line", "Appointments per day", [{"label": p["label"], "value": p.get("actual"), "value2": p.get("expected")} for p in f["series"]], series=[{"key": "value", "name": "Actual"}, {"key": "value2", "name": "Expected"}]), BL(f["insights"])]
    if len(f["byBranch"]) > 1:
        out.append(TB(["Branch", "Expected next 7 days"], [[b["name"], str(b["expected7"])] for b in f["byBranch"]]))
    return out


ENGINE = {"sales": sales_agent, "customers": customer_agent, "inventory": inventory_agent, "staff": staff_agent, "analyst": analyst_agent, "demand": demand_agent}


# ---------- conversation helpers ----------
JOB = {"sales": "sales analyst", "customers": "customer analyst", "inventory": "inventory manager", "staff": "staff analyst", "analyst": "business analyst", "demand": "demand forecaster"}
EXAMPLES = {"sales": ["Summarize this month’s sales", "Compare branch performance", "What changed in revenue?"],
            "customers": ["How many customers do we have?", "Which customers are at risk?", "Show customer retention insights"],
            "inventory": ["Which products need restocking?", "How many products are out of stock?"],
            "staff": ["How many staff members do we have?", "Who are my top performers?", "How is attendance?"],
            "analyst": ["Analyze business performance", "Where are we weakest?", "Recommend improvements"],
            "demand": ["How many appointments are booked next week?", "Which services are in demand?"]}
_GREET = re.compile(r"^\s*(hi+|hello+|hey+|hola|namaste|yo|good\s+(morning|afternoon|evening)|how are you|thanks?|thank you|ok(ay)?|help|what can you do|who are you)\W*$", re.I)
_DETAIL = re.compile(r"\b(table|list|breakdown|break down|detail|details|detailed|report|chart|graph|compare|comparison|summary|summari[sz]e|analy[sz]e|analysis|rank|top|full)\b", re.I)


def is_smalltalk(msg):
    return bool(_GREET.match(msg))


ASK_ABOUT = {"sales": "sales and revenue", "customers": "your customers", "inventory": "stock levels", "staff": "your team", "analyst": "how the business is doing", "demand": "bookings and demand"}


def greeting(agent_id):
    a = BY_ID[agent_id]
    return [T(f"Hi! I’m {a['name']}, your {JOB[agent_id]}. Ask me about {ASK_ABOUT[agent_id]} in plain words. For example:"), BL(EXAMPLES[agent_id])]


def wants_detail(msg):
    """True when the user asked for a report, table, comparison or analysis rather than a simple answer."""
    return bool(_DETAIL.search(msg))


def quick_answer(agent_id, msg, d):
    """Short offline answers to simple 'how many' questions, so they don’t trigger a full report."""
    m = msg.lower()
    if not re.search(r"\bhow many\b|\bnumber of\b|\bcount\b|\btotal number\b", m):
        return None
    where = scope(d)
    if agent_id == "staff" and re.search(r"staff|employee|team|stylist|people|worker", m):
        es = d["employees"]
        st = group(es, lambda e: e["status"])
        by = group(es, lambda e: e["branchName"])
        parts = ", ".join(f"{n} {k.lower()}" for k, n in st.items())
        return f"You have {len(es)} staff member{'' if len(es) == 1 else 's'} across {where} ({parts}). " + (" By branch: " + ", ".join(f"{b} {n}" for b, n in by.items()) + "." if len(by) > 1 else "")
    if agent_id == "customers" and re.search(r"customer|client", m):
        cs = d["customers"]
        new = sum(1 for c in cs if (now() - ts(c["joinedOn"])).days <= 30)
        return f"You have {len(cs)} customer{'' if len(cs) == 1 else 's'} across {where}, and {new} joined in the last 30 days."
    if agent_id == "inventory" and re.search(r"product|item|stock|inventory", m):
        inv = d["inventory"]
        low, out = sum(i["status"] == "Low stock" for i in inv), sum(i["status"] == "Out of stock" for i in inv)
        return f"You track {len(inv)} products across {where}: {len(inv) - low - out} in stock, {low} low and {out} out of stock."
    if agent_id == "sales" and re.search(r"sale|transaction|order", m):
        cur = win(d["sales"], 30, 0)
        return f"There were {len(cur)} completed sale{'' if len(cur) == 1 else 's'} in the last 30 days across {where}, worth {inr(amt(cur))}."
    if agent_id == "demand" and re.search(r"appointment|booking", m):
        today = now().strftime("%Y-%m-%d")
        sch = [a for a in d["appointments"] if a["status"] == "Scheduled" and a["date"] >= today]
        return f"There are {len(sch)} upcoming scheduled appointment{'' if len(sch) == 1 else 's'} across {where}, {sum(1 for a in sch if a['date'] == today)} of them today."
    return None
