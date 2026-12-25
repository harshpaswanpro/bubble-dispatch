"""Ordered, invoiced, delivered: do the three agree, and is there signed proof?"""

from collections import defaultdict
from pathlib import Path

from .intake import rows_of

ACTIONS = {
    "ok": "Nothing to do",
    "no proof": "Ask the courier for signed proof before the customer pays",
    "billed too much": "Issue a credit note for the extra units",
    "short delivery": "Claim from the courier, then credit the customer",
    "sent without invoice": "Raise the missing invoice",
    "delivered too much": "Ask the customer to keep and pay, or return",
}


def match(planned: list[dict], inbox: Path) -> list[dict]:
    billed, got, signed = defaultdict(int), defaultdict(int), {}
    for r in rows_of(Path(inbox) / "invoices.csv"):
        billed[r["po"], r["sku"]] += int(r["qty"])
    for r in rows_of(Path(inbox) / "receipts.csv"):
        got[r["po"], r["sku"]] += int(r["qty"])
        signed[r["po"], r["sku"]] = signed.get((r["po"], r["sku"]), True) and r["signed"].lower() == "yes"
    sent = {(x["po"], x["sku"]): x["send"] for x in planned if x["send"]}
    out = []
    for key in sorted(sent.keys() | billed.keys() | got.keys()):
        row = {"po": key[0], "sku": key[1], "sent": sent.get(key, 0), "invoiced": billed.get(key, 0), "delivered": got.get(key, 0), "signed": signed.get(key, False)}
        out.append({**row, "result": verdict(**{k: row[k] for k in ("sent", "invoiced", "delivered", "signed")})})
    return out


def verdict(sent: int, invoiced: int, delivered: int, signed: bool) -> str:
    """The first problem that must be solved. Without proof, the delivered number cannot be trusted."""
    if not invoiced and (sent or delivered):
        return "sent without invoice"
    if not signed:
        return "no proof"
    if invoiced > sent:
        return "billed too much"
    if delivered < invoiced:
        return "short delivery"
    if delivered > invoiced:
        return "delivered too much"
    return "ok"
