"""Build the wash-house: one self-contained page with its data inside."""

import json
from pathlib import Path

import numpy as np

from .chase import on_the_road
from .orders import Orders

SHOWN, LATE, PICKS = 24, 8, 8


def mornings(o: Orders, cfg: dict, n: int = 6) -> list[dict]:
    """Real mornings drawn at random. Each shows 24 orders, 8 of which ended late, so there is something to find."""
    s = cfg["study"]
    rng = np.random.default_rng(s["seed"])
    days = np.arange(np.datetime64(s["from"]), np.datetime64(s["to"]))
    out = []
    for day in np.sort(rng.choice(days, n, replace=False)):
        rows = on_the_road(o, day, cfg["chase"]["least_days_left"])
        late = o.late[rows]
        take = rng.permutation(np.concatenate([rng.choice(rows[late], LATE, replace=False), rng.choice(rows[~late], SHOWN - LATE, replace=False)]))
        out.append(
            {
                "day": str(day),
                "open": len(rows),
                "usual": round(float(late.mean()), 3),
                "orders": [[int((day - o.picked[i]).astype(int)), int((o.promised[i] - day).astype(int)), int(o.late[i])] for i in take],
            }
        )
    return out


def page_data(o: Orders, lines: list[dict], items: dict, matched: list[dict], result: dict, cfg: dict) -> dict:
    rules = {n: {k: [v["caught"], v["days_of_notice"], v["calls_that_found_a_late_order"]] for k, v in r.items()} for n, r in result["rules"].items()}
    return {
        "mornings": mornings(o, cfg),
        "picks": PICKS,
        "match": [[m["po"], items[m["sku"]]["name"], m["sent"], m["invoiced"], m["delivered"], int(m["signed"]), m["result"]] for m in matched],
        "notes": [[x["po"], x["notes"][0]] for x in lines if x["notes"]],
        "lines": len(lines),
        "rules": rules,
        "gap": result["gap"],
        "pickup": result["pickup"],
        "gaps": result["proof_gaps"],
        "late": result["rules"]["20"]["promise"]["late_orders"],
        "all": result["all_orders"],
    }


def build(data: dict, out: Path) -> None:
    page = Path(__file__).with_name("site.html").read_text(encoding="utf8")
    text = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    out.write_text(page.replace("/*DATA*/null", text), encoding="utf8", newline="\n")
