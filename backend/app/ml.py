"""Statistical analytics over real, tenant-scoped records (port of the demo models; no data is invented).
Models are deliberately simple and each response labels what it was fitted on."""
import math
from datetime import date, datetime, timedelta, timezone

DAY = 86400
DOW = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def rnd(x):
    return int(math.floor(x + 0.5))


def avg(a):
    a = list(a)
    return sum(a) / len(a) if a else 0.0


def clamp(n, a, b):
    return min(b, max(a, n))


def now():
    return datetime.now(timezone.utc)


def ts(s):  # ISO string -> aware datetime
    d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def iso(d):
    return d.strftime("%Y-%m-%d")


def lab(k):
    d = datetime.strptime(k, "%Y-%m-%d")
    return f"{d.day} {MON[d.month - 1]}"


def dow_of(k):
    return (datetime.strptime(k, "%Y-%m-%d").weekday() + 1) % 7  # Sunday = 0


def inr(n):
    n = rnd(n)
    sign, s = ("-" if n < 0 else ""), str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return f"{sign}₹{s}"


def num(n):
    return inr(n)[1:] if rnd(n) >= 0 else "-" + inr(n)[2:]


def _fit(train):
    mean = avg(p["v"] for p in train) or 1
    tot, cnt = [0.0] * 7, [0] * 7
    for p in train:
        tot[p["dow"]] += p["v"]
        cnt[p["dow"]] += 1
    f = [clamp(tot[i] / cnt[i] / mean, 0.3, 2.5) if cnt[i] else 1 for i in range(7)]
    ds = [p["v"] / f[p["dow"]] for p in train]
    level = avg(ds[-28:])
    w = ds[-56:]
    xs = list(range(len(w)))
    mx, my = avg(xs), avg(w)
    den = sum((x - mx) ** 2 for x in xs) or 1
    slope = sum((x - mx) * (w[i] - my) for i, x in enumerate(xs)) / den
    sd = math.sqrt(avg((p["v"] - f[p["dow"]] * level) ** 2 for p in train[-56:]))
    return {"f": f, "level": level, "slope": slope, "sd": sd}


def _predict(m, h, dow):
    return max(0, (m["level"] + 0.5 * m["slope"] * h) * m["f"][dow])


def forecast_sales(d):
    N, today = 90, now()
    by = {}
    for s in d["sales"]:
        if s["status"] == "Completed":
            k = s["date"][:10]
            by[k] = by.get(k, 0) + s["amount"]
    series = []
    for i in range(N):
        k = iso(today - timedelta(days=N - i))
        series.append({"k": k, "v": by.get(k, 0), "dow": dow_of(k)})
    m, mb, sd = _fit(series), _fit(series[:-14]), None
    sd = m["sd"]
    actual14 = sum(p["v"] for p in series[-14:])
    pred14 = sum(_predict(mb, j + 1, p["dow"]) for j, p in enumerate(series[-14:]))
    backtest = abs(pred14 - actual14) / actual14 * 100 if actual14 else 0
    fc = []
    for j in range(30):
        k = iso(today + timedelta(days=j))
        p = _predict(m, j + 1, dow_of(k))
        fc.append({"date": k, "label": lab(k), "predicted": rnd(p), "band": [rnd(max(0, p - 1.28 * sd)), rnd(p + 1.28 * sd)]})
    next7, next30 = sum(x["predicted"] for x in fc[:7]), sum(x["predicted"] for x in fc)
    prev7, prev30 = sum(p["v"] for p in series[-7:]), sum(p["v"] for p in series[-30:])
    week_avg = sum(p["v"] for p in series[-28:]) / 4
    g = lambda a, b: (a - b) / b * 100 if b else 0  # noqa: E731
    peak = DOW[m["f"].index(max(m["f"]))]
    band = lambda n: 1.28 * sd * math.sqrt(n)  # noqa: E731
    history_days = max(0, (today.date() - min((ts(s["date"]).date() for s in d["sales"] if s["status"] == "Completed"), default=today.date())).days + 1)
    quality = "Limited history" if history_days < 28 else "Developing baseline" if history_days < 90 else "90 day baseline"
    return {"history": [{"date": p["k"], "label": lab(p["k"]), "actual": rnd(p["v"])} for p in series[-30:]], "forecast": fc,
            "totals": {"next7": next7, "next30": next30, "prev7": prev7, "prev30": prev30, "weekAvg": rnd(week_avg), "growth7": g(next7, week_avg), "growth30": g(next30, prev30),
                       "range7": [rnd(max(0, next7 - band(7))), rnd(next7 + band(7))], "range30": [rnd(max(0, next30 - band(30))), rnd(next30 + band(30))]},
            "model": {"name": "Weekday seasonality + damped trend", "trainedOn": "Last 90 days of completed sales", "historyDays": history_days, "quality": quality, "backtestError": round(backtest, 1), "interval": "80% prediction band"},
            "peakDay": peak,
            "summary": f"Expected revenue is {inr(next7)} over the next 7 days ({g(next7, week_avg):+.1f}% vs your 4-week weekly average) and {inr(next30)} over 30 days ({g(next30, prev30):+.1f}% vs the last 30). {peak} is the strongest day of the week."}


def overview(d):
    """Executive view: recent performance, operational signals and a short-horizon projection."""
    today = now().date()
    current_start = today - timedelta(days=29)
    prior_start = current_start - timedelta(days=30)
    completed = [s for s in d.get("sales", []) if s.get("status") == "Completed"]
    recent = [s for s in completed if current_start <= ts(s["date"]).date() <= today]
    prior = [s for s in completed if prior_start <= ts(s["date"]).date() < current_start]
    revenue = sum(s["amount"] for s in recent)
    prior_revenue = sum(s["amount"] for s in prior)
    change = (revenue - prior_revenue) / prior_revenue * 100 if prior_revenue else None

    fc = forecast_sales(d)
    series = [{"label": x["label"], "date": x["date"], "actual": x["actual"], "forecast": None, "lower": None, "spread": None}
              for x in fc["history"][-30:]]
    series += [{"label": x["label"], "date": x["date"], "actual": None, "forecast": x["predicted"],
                "lower": x["band"][0], "spread": max(0, x["band"][1] - x["band"][0])} for x in fc["forecast"][:14]]

    branches = []
    branch_names = {b["id"]: b["name"] for b in d.get("branches", [])}
    for branch_id, name in branch_names.items():
        cur = [s for s in recent if s.get("branchId") == branch_id]
        prev = [s for s in prior if s.get("branchId") == branch_id]
        amount, before = sum(s["amount"] for s in cur), sum(s["amount"] for s in prev)
        branches.append({"name": name, "revenue": round(amount), "previous": round(before), "sales": len(cur),
                         "change": round((amount - before) / before * 100, 1) if before else 0})
    branches.sort(key=lambda x: x["revenue"], reverse=True)

    categories = {}
    for s in recent:
        key = s.get("category") or "Other"
        categories[key] = categories.get(key, 0) + s["amount"]
    category_mix = [{"name": k, "value": round(v)} for k, v in sorted(categories.items(), key=lambda x: -x[1])[:8]]

    appointments = d.get("appointments", [])
    recent_appointments = [a for a in appointments if current_start.isoformat() <= a.get("date", "") <= today.isoformat()]
    cancelled = sum(a.get("status") == "Cancelled" for a in recent_appointments)
    cancellation_rate = cancelled / len(recent_appointments) * 100 if recent_appointments else 0
    weekday_counts = [0] * 7
    for a in appointments:
        day = a.get("date", "")
        if (today - timedelta(days=89)).isoformat() <= day <= today.isoformat() and a.get("status") != "Cancelled":
            weekday_counts[date.fromisoformat(day).weekday()] += 1
    weekday_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    weekday_demand = [{"day": weekday_names[i], "appointments": weekday_counts[i]} for i in range(7)]

    low_stock = sum(i.get("status") != "In stock" for i in d.get("inventory", []))
    active_staff = sum(e.get("status") == "Active" for e in d.get("employees", []))
    new_customers = sum(current_start.isoformat() <= c.get("joinedOn", "") <= today.isoformat() for c in d.get("customers", []))
    customers = d.get("customers", [])
    returning_rate = sum(c.get("visits", 0) >= 2 for c in customers) / len(customers) * 100 if customers else 0
    insights = []
    if prior_revenue:
        insights.append({"kind": "positive" if change >= 0 else "warning", "title": f"Revenue {'up' if change >= 0 else 'down'} {abs(change):.1f}%", "detail": f"Completed sales totaled {inr(revenue)} in the last 30 days, versus {inr(prior_revenue)} in the previous 30."})
    elif revenue:
        insights.append({"kind": "info", "title": "Revenue baseline is forming", "detail": f"Completed sales totaled {inr(revenue)} in the last 30 days. There is not enough previous-period revenue to calculate a meaningful growth rate."})
    if len(branches) > 1:
        leader = max(branches, key=lambda b: b["change"])
        lagger = min(branches, key=lambda b: b["change"])
        if leader["name"] != lagger["name"]:
            insights.append({"kind": "info", "title": f"Branch momentum: {leader['name']}", "detail": f"Its revenue changed {leader['change']:+.1f}%; {lagger['name']} changed {lagger['change']:+.1f}%. Compare staffing, bookings, and service mix to find the cause."})
    if category_mix and revenue:
        share = category_mix[0]["value"] / revenue * 100
        insights.append({"kind": "info", "title": f"{category_mix[0]['name']} leads sales mix", "detail": f"It contributed about {share:.0f}% of revenue this month ({inr(category_mix[0]['value'])}). Compare its trend with other categories before changing your service mix."})
    if low_stock:
        insights.append({"kind": "warning", "title": f"{low_stock} products need attention", "detail": "Review items at or below their reorder level before they affect sales."})
    if recent_appointments and cancellation_rate >= 10:
        insights.append({"kind": "warning", "title": f"Cancellation rate is {cancellation_rate:.1f}%", "detail": f"{cancelled} of {len(recent_appointments)} appointments in the last 30 days were cancelled. Check reminder timing and cancellation patterns."})
    if fc["model"]["historyDays"] < 28:
        insights.append({"kind": "warning", "title": "Forecast has limited history", "detail": f"Only {fc['model']['historyDays']} days of sales history are available. Treat projections as a rough starting point until more data is recorded."})
    elif fc["model"]["backtestError"] > 30:
        insights.append({"kind": "warning", "title": "Forecast uncertainty is elevated", "detail": f"The recent 14-day backtest error was {fc['model']['backtestError']}%. Treat the projection as a directional estimate."})
    if not insights:
        insights.append({"kind": "info", "title": "More history will improve these insights", "detail": "Record sales and appointments regularly to build a useful trend baseline."})

    return {"kpis": {"revenue30": round(revenue), "revenueChange": round(change, 1) if change is not None else None, "hasRevenueBaseline": prior_revenue > 0, "sales30": len(recent),
                     "avgTicket": round(revenue / len(recent)) if recent else 0, "appointments30": len(recent_appointments),
                     "cancellationRate": round(cancellation_rate, 1), "newCustomers30": new_customers,
                     "returningCustomerRate": round(returning_rate, 1), "lowStock": low_stock, "activeEmployees": active_staff},
            "revenueSeries": series, "branches": branches, "categoryMix": category_mix,
            "weekdayDemand": weekday_demand, "insights": insights[:5],
            "forecast": {"next7": fc["totals"]["next7"], "next30": fc["totals"]["next30"], "growth30": round(fc["totals"]["growth30"], 1) if fc["totals"]["prev30"] else None,
                         "backtestError": fc["model"]["backtestError"], "historyDays": fc["model"]["historyDays"], "quality": fc["model"]["quality"], "peakDay": fc["peakDay"]},
            "period": {"from": current_start.isoformat(), "to": today.isoformat()}}


SEGS = ["High-value", "Regular", "Occasional", "At-risk"]


def segmentation(d):
    cs = d["customers"]
    total_spend = sum(c["totalSpend"] for c in cs) or 1
    segs = []
    for s in SEGS:
        c = [x for x in cs if x["segment"] == s]
        segs.append({"name": s, "count": len(c), "share": rnd(len(c) / len(cs) * 100) if cs else 0, "avgSpend": rnd(avg(x["totalSpend"] for x in c)),
                     "avgVisits": round(avg(x["visits"] for x in c), 1), "revenueShare": rnd(sum(x["totalSpend"] for x in c) / total_spend * 100)})
    hv, risk = segs[0], segs[3]
    top = sorted(cs, key=lambda c: -c["totalSpend"])[:8]
    return {"total": len(cs), "segments": segs,
            "top": [{"id": c["id"], "name": c["name"], "branchName": c["branchName"], "visits": c["visits"], "totalSpend": c["totalSpend"], "lastVisit": c["lastVisit"], "segment": c["segment"]} for c in top],
            "insights": [f"High-value customers are {hv['share']}% of customers but {hv['revenueShare']}% of revenue.", f"{risk['count']} customers ({risk['share']}%) are at risk of lapsing.",
                         f"Regular customers average {segs[1]['avgVisits']} visits. Moving occasional customers to regular is the biggest growth lever."],
            "model": {"name": "Rule-based RFM segmentation", "trainedOn": "Completed sales per customer"}}


def churn(d):
    t = now().timestamp()
    visits = {}
    for s in d["sales"]:
        if s["status"] == "Completed" and s["customerId"]:
            visits.setdefault(s["customerId"], []).append(ts(s["date"]).timestamp())
    rows = []
    for c in d["customers"]:
        v = sorted(visits.get(c["id"], []))
        if not v:
            continue
        since = (t - v[-1]) / DAY
        gap = (v[-1] - v[0]) / DAY / (len(v) - 1) if len(v) > 1 else 45
        r = since / max(14, gap)
        p = 1 / (1 + math.exp(-2.2 * (r - 1.7)))
        months = max(1, (t - v[0]) / (30 * DAY))
        rows.append({"id": c["id"], "name": c["name"], "branchName": c["branchName"], "lastVisit": c["lastVisit"], "daysSince": rnd(since), "probability": round(p, 2),
                     "lifetimeValue": c["totalSpend"], "monthlySpend": c["totalSpend"] / months, "segment": c["segment"]})
    level = lambda p: "High" if p >= 0.6 else "Medium" if p >= 0.3 else "Low"  # noqa: E731
    dist = [{"name": n, "count": sum(1 for r in rows if level(r["probability"]) == n)} for n in ("Low", "Medium", "High")]
    top = sorted((r for r in rows if r["probability"] >= 0.3), key=lambda r: (-r["probability"], -r["lifetimeValue"]))[:10]
    top = [{**r, "action": "Personal call and a priority slot" if r["lifetimeValue"] >= 25000 else "20% win-back offer" if r["daysSince"] > 90 else "Friendly reminder message"} for r in top]
    at_risk = [r for r in rows if r["probability"] >= 0.3]
    rev_risk = rnd(sum(r["probability"] * r["monthlySpend"] * 3 for r in at_risk))
    high = dist[2]["count"]
    vip = sum(1 for r in rows if r["probability"] >= 0.6 and r["lifetimeValue"] >= 25000)
    recs = ([{"title": "Call high-value customers first", "detail": f"{vip} high-risk customer{' has' if vip == 1 else 's have'} spent ₹25,000 or more. A personal call costs little and protects the most revenue.", "impact": "High"}] if vip else []) + [
        {"title": "Send a win-back offer", "detail": f"{high} customers are at high risk. A 20% offer valid for 14 days works well for those absent 90+ days.", "impact": "High"},
        {"title": "Nudge medium-risk customers", "detail": f"{dist[1]['count']} customers are drifting. A booking reminder after their usual gap keeps them on track.", "impact": "Medium"}]
    return {"scored": len(rows), "distribution": dist, "atRisk": top, "revenueAtRisk": rev_risk, "avgProbability": round(avg(r["probability"] for r in rows), 2), "recommendations": recs,
            "model": {"name": "Recency-vs-usual-gap logistic score", "trainedOn": "Visit history per customer", "note": "Probability that a customer does not return in the next 30 days."}}


def demand(d):
    today_dt = now()
    today = iso(today_dt)
    live = [a for a in d["appointments"] if a["status"] != "Cancelled"]
    per_day = {}
    for a in live:
        per_day[a["date"]] = per_day.get(a["date"], 0) + 1
    past = [k for k in per_day if k < today]
    overall = avg(per_day[k] for k in past) or 1
    dow_avg = []
    for i in range(7):
        v = [per_day[k] for k in past if dow_of(k) == i]
        dow_avg.append(0.5 * avg(v) + 0.5 * overall if v else overall)
    expect = lambda k: max(per_day.get(k, 0), rnd(dow_avg[dow_of(k)]))  # noqa: E731
    series = []
    for i in range(-13, 15):
        k = iso(today_dt + timedelta(days=i))
        series.append({"date": k, "label": lab(k), "actual": per_day.get(k, 0)} if i <= 0 else {"date": k, "label": lab(k), "expected": expect(k), "booked": per_day.get(k, 0)})
    nxt = [p for p in series if "expected" in p]
    by_branch = []
    for b in d["branches"]:
        pd = {}
        for a in live:
            if a["branchId"] == b["id"]:
                pd[a["date"]] = pd.get(a["date"], 0) + 1
        ov = avg(pd[k] for k in pd if k < today) or 0.5
        by_branch.append({"name": b["name"], "expected7": sum(max(pd.get(iso(today_dt + timedelta(days=i + 1)), 0), rnd(ov)) for i in range(7))})
    half, svc = iso(today_dt - timedelta(days=6)), {}
    for a in live:
        if a["date"] <= today:
            s = svc.setdefault(a["service"], {"service": a["service"], "bookings": 0, "recent": 0, "earlier": 0})
            s["bookings"] += 1
            s["recent" if a["date"] >= half else "earlier"] += 1
    total = sum(s["bookings"] for s in svc.values()) or 1
    by_service = [{"service": s["service"], "bookings": s["bookings"], "share": rnd(s["bookings"] / total * 100), "trend": rnd((s["recent"] - s["earlier"]) / s["earlier"] * 100) if s["earlier"] else 0}
                  for s in sorted(svc.values(), key=lambda s: -s["bookings"])]
    peak = DOW[dow_avg.index(max(dow_avg))]
    e7, b7 = sum(p["expected"] for p in nxt[:7]), sum(p["booked"] for p in nxt[:7])
    return {"expectedNext7": e7, "expectedNext14": sum(p["expected"] for p in nxt), "bookedNext7": b7, "series": series, "byBranch": by_branch, "byService": by_service, "peakDay": peak,
            "insights": [f"{peak} is the busiest day, so schedule your strongest staff then.", f"{by_service[0]['service']} leads with {by_service[0]['share']}% of bookings." if by_service else "No bookings yet.",
                         f"{b7} of the {e7} expected bookings next week are already scheduled."],
            "model": {"name": "Weekday average blended with overall average", "trainedOn": "Non-cancelled appointments", "note": "Never predicts fewer than already booked."}}
