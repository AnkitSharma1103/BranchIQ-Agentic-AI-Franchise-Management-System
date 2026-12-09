"""The data bundle sent to Gemini together with the question. Built only from rows the caller is already allowed to see,
shaped per agent. Customers are anonymised; no phone numbers, emails or credentials are ever included. Money figures appear only
for roles/permissions that may see them (sales for sales.view, customer spending for finance.confidential, purchase costs for non-staff)."""
from datetime import timedelta

from .agents import amt, group, growth, win
from .ml import demand, now, rnd, ts

R = lambda x: round(x, 1)  # noqa: E731


def _base(d, job):
    return {"today": now().strftime("%A, %d %B %Y"), "yourRoleFocus": job, "branchesInScope": [b["name"] for b in d["branches"]]}


def sales_facts(d):
    cur, prev = win(d["sales"], 30, 0), win(d["sales"], 60, 30)
    rev, prev_rev = amt(cur), amt(prev)
    bc, bp = group(cur, lambda s: s["branchName"], lambda s: s["amount"]), group(prev, lambda s: s["branchName"], lambda s: s["amount"])
    recent = win(d["sales"], 14, 0)
    refunds = [s for s in d["sales"] if s["status"] == "Refunded" and ts(s["date"]) >= now() - timedelta(days=30)]
    items = sorted(group(cur, lambda s: s["item"], lambda s: s["amount"]).items(), key=lambda x: -x[1])[:6]
    return {"last30Days": {"revenueInr": rnd(rev), "sales": len(cur), "avgTicketInr": rnd(rev / len(cur)) if cur else 0}, "previous30Days": {"revenueInr": rnd(prev_rev), "sales": len(prev)},
            "revenueGrowthPercent": R(growth(rev, prev_rev)),
            "byBranch": [{"branch": b["name"], "revenueInr": rnd(bc.get(b["name"], 0)), "previousInr": rnd(bp.get(b["name"], 0))} for b in d["branches"]],
            "byCategoryInr": {k: rnd(v) for k, v in group(cur, lambda s: s["category"] or "Other", lambda s: s["amount"]).items()},
            "paymentMethodCounts": group(cur, lambda s: s["payment"]), "topItemsInr": {k: rnd(v) for k, v in items},
            "dailyRevenueLast14Days": {k: rnd(v) for k, v in sorted(group(recent, lambda s: s["date"][:10], lambda s: s["amount"]).items())},
            "refundsLast30Days": {"count": len(refunds), "amountInr": rnd(amt(refunds))}}


def staff_facts(d):
    es, att = d["employees"], d.get("attendance", {})
    rate = lambda e: (att.get(e["id"]) or {}).get("rate")  # noqa: E731
    rates = [rate(e) for e in es if rate(e) is not None]
    return {"headcount": {"total": len(es), "byStatus": group(es, lambda e: e["status"]), "byBranch": group(es, lambda e: e["branchName"]), "byPosition": group(es, lambda e: e["position"])},
            "averagePerformanceScore": R(sum(e["performance"] for e in es) / len(es)) if es else None, "averageAttendanceRate30dPercent": R(sum(rates) / len(rates)) if rates else None,
            "employees": [{"name": e["name"], "branch": e["branchName"], "position": e["position"], "status": e["status"], "performanceScore": e["performance"],
                           "servicesCompleted": e["completed"], "upcomingBookings": e["upcoming"], "attendanceRate30dPercent": rate(e)} for e in sorted(es, key=lambda e: -e["performance"])[:40]]}


def customer_facts(d, fin):
    cs = d["customers"]
    seg = group(cs, lambda c: c["segment"])
    out = {"totalCustomers": len(cs), "byBranch": group(cs, lambda c: c["branchName"]), "segmentCounts": seg, "newInLast30Days": sum(1 for c in cs if (now() - ts(c["joinedOn"])).days <= 30),
           "averageVisits": R(sum(c["visits"] for c in cs) / len(cs)) if cs else 0, "customersAtRiskOfLapsing": seg.get("At-risk", 0)}
    if fin:  # lifetime spending is confidential: only with the permission, and customers stay anonymous
        top = sorted(cs, key=lambda c: -c["totalSpend"])[:5]
        out["averageLifetimeSpendInr"] = rnd(sum(c["totalSpend"] for c in cs) / len(cs)) if cs else 0
        out["topSpendersAnonymised"] = [{"customer": f"Customer {i + 1}", "visits": c["visits"], "lifetimeSpendInr": rnd(c["totalSpend"])} for i, c in enumerate(top)]
    return out


def inventory_facts(d, costs):
    inv = d["inventory"]
    need = [i for i in inv if i["status"] != "In stock"]
    out = {"totalProducts": len(inv), "statusCounts": group(inv, lambda i: i["status"]), "productsByBranch": group(inv, lambda i: i["branchName"]),
           "needRestocking": [{"product": i["name"], "branch": i["branchName"], "inStock": i["quantity"], "reorderLevel": i["reorderLevel"], "status": i["status"],
                               **({"estReorderCostInr": rnd(max(i["reorderLevel"] * 2 - i["quantity"], i["reorderLevel"]) * i["unitPrice"])} if costs else {})} for i in need[:15]]}
    return out


def demand_facts(d):
    f = demand(d)
    today = now().strftime("%Y-%m-%d")
    live = [a for a in d["appointments"] if a["status"] != "Cancelled"]
    recent = [a for a in d["appointments"] if a["date"] >= (now() - timedelta(days=30)).strftime("%Y-%m-%d") and a["date"] <= today]
    return {"appointmentsToday": sum(1 for a in live if a["date"] == today), "upcomingScheduled": sum(1 for a in d["appointments"] if a["status"] == "Scheduled" and a["date"] >= today),
            "last30DaysByStatus": group(recent, lambda a: a["status"]), "expectedNext7Days": f["expectedNext7"], "bookedNext7Days": f["bookedNext7"], "expectedNext14Days": f["expectedNext14"],
            "busiestWeekday": f["peakDay"], "popularServices": [{"service": s["service"], "bookings": s["bookings"], "sharePercent": s["share"]} for s in f["byService"][:6]],
            "expectedNext7DaysByBranch": f["byBranch"]}


def build(agent_id, d, job, pol):
    fin, costs = pol.get("finance", False), pol.get("costs", True)
    base = _base(d, job)
    if agent_id == "sales":
        return {**base, **sales_facts(d)}
    if agent_id == "staff":
        return {**base, **staff_facts(d)}
    if agent_id == "customers":
        return {**base, **customer_facts(d, fin)}
    if agent_id == "inventory":
        return {**base, **inventory_facts(d, costs)}
    if agent_id == "demand":
        return {**base, **demand_facts(d)}
    st = staff_facts(d)  # analyst: a compact view across the business
    return {**base, "sales": sales_facts(d), "staffHeadcount": st["headcount"], "averageAttendance30dPercent": st["averageAttendanceRate30dPercent"], "customers": customer_facts(d, fin),
            "inventory": {k: v for k, v in inventory_facts(d, costs).items() if k != "productsByBranch"}, "appointments": demand_facts(d)}
