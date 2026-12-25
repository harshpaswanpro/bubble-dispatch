"""Turn every portal's file into one clean order sheet, and say in plain words what is wrong."""

import csv
import re
from datetime import date, datetime
from pathlib import Path


def rows_of(path: Path, separator: str = ",") -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=separator))


def products(inbox: Path) -> dict[str, dict]:
    return {r["sku"]: {"name": r["name"], "case": int(r["case_size"]), "price": float(r["price"]), "stock": int(r["stock"])} for r in rows_of(inbox / "products.csv")}


def read_portal(name: str, spec: dict, inbox: Path, items: dict) -> list[dict]:
    rows = rows_of(inbox / spec["file"], spec.get("separator", ","))
    lost = [c for c in spec["columns"].values() if rows and c not in rows[0]]
    if lost:
        raise ValueError(f"{spec['file']} has no column {', '.join(lost)}. Has the portal changed its export?")
    out = []
    for n, r in enumerate(rows, 2):
        g = {k: (r[c] or "").strip() for k, c in spec["columns"].items()}
        line = {"portal": name, "line": n, "po": g["po"], "sku": g["sku"].upper(), "pin": g["pin"], "notes": []}
        for k in ("date", "deliver_by"):
            try:
                line[k] = datetime.strptime(g[k], spec["date_format"]).date()
            except ValueError:
                line[k] = None
                line["notes"].append(f"date not readable: {g[k] or 'blank'}")
        for k, kind in (("qty", int), ("price", float)):
            try:
                line[k] = kind(g[k])
            except ValueError:
                line[k] = 0
                line["notes"].append(f"{k} not readable: {g[k] or 'blank'}")
        if spec["qty_in"] == "cases" and line["sku"] in items:
            line["qty"] *= items[line["sku"]]["case"]
        out.append(line)
    return out


def check(lines: list[dict], items: dict, tolerance: float) -> list[dict]:
    seen = {}
    for x in lines:
        item, key = items.get(x["sku"]), (x["portal"], x["po"], x["sku"])
        if item is None:
            x["notes"].append(f"unknown product {x['sku']}")
        else:
            if x["qty"] % item["case"]:
                x["notes"].append(f"{x['qty']} is not full cases of {item['case']}")
            if x["price"] and abs(x["price"] / item["price"] - 1) > tolerance:
                x["notes"].append(f"price {x['price']:.2f}, list says {item['price']:.2f}")
        if x["qty"] <= 0:
            x["notes"].append("quantity is not above zero")
        if not re.fullmatch(r"[1-9]\d{5}", x["pin"]):
            x["notes"].append(f"PIN code {x['pin'] or 'blank'} is not 6 digits")
        if x["date"] and x["deliver_by"] and x["deliver_by"] < x["date"]:
            x["notes"].append("needed before it was ordered")
        if key in seen:
            x["notes"].append(f"same order and product as line {seen[key]}")
        else:
            seen[key] = x["line"]
        x["ok"] = not x["notes"]
    return lines


def intake(cfg: dict) -> tuple[list[dict], dict]:
    inbox = Path(cfg["inbox"])
    items = products(inbox)
    lines = [x for name, spec in cfg["portals"].items() for x in read_portal(name, spec, inbox, items)]
    return check(lines, items, cfg["price_tolerance"]), items


def dispatch(lines: list[dict], items: dict) -> list[dict]:
    """Give stock to clean lines, earliest delivery slot first. Only full cases leave the warehouse."""
    left = {k: v["stock"] for k, v in items.items()}
    out = []
    for x in sorted((x for x in lines if x["ok"]), key=lambda x: (x["deliver_by"] or date.max, x["date"], x["po"], x["sku"])):
        case = items[x["sku"]]["case"]
        send = min(x["qty"], left[x["sku"]] // case * case)
        left[x["sku"]] -= send
        out.append({**x, "send": send, "short": x["qty"] - send, "cases": send // case})
    return out
