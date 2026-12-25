"""Replay every day of 2018 and count how many late orders each chase rule would have caught in time."""

import numpy as np

from .chase import RULES, Risk, on_the_road, proof_gaps, rank
from .orders import DAY, NEVER, Orders


def replay(o: Orders, rule: str, calls: int, cfg: dict) -> dict:
    """One order is chased once. Caught means chased before its promise ran out, and it then ended late."""
    s, least = cfg["study"], cfg["chase"]["least_days_left"]
    first, last = np.datetime64(s["from"]), np.datetime64(s["to"])
    o = o.pick((o.picked != NEVER) & (o.promised >= first - (s["learn_days"] + 1) * DAY) & (o.picked < last))
    rng, risk = np.random.default_rng(s["seed"]), None
    done = np.zeros(len(o), bool)
    notice = np.zeros(len(o), int)
    for i, day in enumerate(np.arange(first, last)):
        if rule == "risk" and i % s["refit_every"] == 0:
            risk = Risk.learn(o, day, s["learn_days"])
        rows = on_the_road(o, day, least)
        rows = rank(o, rows[~done[rows]], day, rule, risk, rng)[:calls]
        done[rows] = True
        notice[rows] = (o.promised[rows] - day).astype(int)
    could = o.late & (o.promised >= first + least * DAY) & (o.promised < last) & (o.promised - o.picked >= least * DAY)
    hit = done & could
    week = ((o.promised - first).astype(int) // 7)[could]
    weeks = week.max() + 1
    return {
        "calls": int(done.sum()),
        "calls_that_found_a_late_order": round(float((done & o.late).sum() / done.sum()), 4),
        "late_orders": int(could.sum()),
        "caught": round(float(hit.sum() / could.sum()), 4),
        "days_of_notice": float(np.median(notice[hit])),
        "by_week": [np.bincount(week, hit[could], weeks).astype(int).tolist(), np.bincount(week, minlength=weeks).astype(int).tolist()],
    }


def spread(a: dict, b: dict, seed: int, rounds: int = 2000) -> list[float]:
    """Likely range of the gap in caught share, by redrawing whole weeks."""
    (ha, n), (hb, _) = (np.array(x["by_week"]) for x in (a, b))
    pick = np.random.default_rng(seed).integers(0, len(n), (rounds, len(n)))
    gap = (ha[pick].sum(1) - hb[pick].sum(1)) / n[pick].sum(1)
    return [round(float(v), 4) for v in np.quantile(gap, [0.025, 0.975])]


def pickup(o: Orders) -> dict:
    """Does missing the pickup date go with a late delivery?"""
    d = o.pick((o.picked != NEVER) & (o.delivered != NEVER))
    missed = d.picked > d.pickup_by
    return {
        "orders": len(d),
        "late": round(float(d.late.mean()), 4),
        "missed_pickup": round(float(missed.mean()), 4),
        "late_if_missed": round(float(d.late[missed].mean()), 4),
        "late_if_on_time": round(float(d.late[~missed].mean()), 4),
        "late_orders_that_missed_pickup": round(float(missed[d.late].mean()), 4),
    }


def study(o: Orders, cfg: dict) -> dict:
    s = cfg["study"]
    rules = {str(n): {r: replay(o, r, n, cfg) for r in RULES} for n in s["calls"]}
    usual = str(cfg["chase"]["calls_a_day"])
    return {
        "from": str(s["from"]),
        "to": str(s["to"]),
        "usual_calls": int(usual),
        "rules": rules,
        "gap": {n: spread(r["promise"], r["oldest"], s["seed"]) for n, r in rules.items()},
        "risk_gap": {n: spread(r["risk"], r["promise"], s["seed"]) for n, r in rules.items()},
        "pickup": pickup(o),
        "proof_gaps": proof_gaps(o),
        "all_orders": len(o),
    }
