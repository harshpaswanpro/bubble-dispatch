"""The daily tracker: an Excel workbook whose checks are live formulas, so it keeps working after new rows are pasted in."""

from pathlib import Path

import numpy as np
from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .chase import RULES, chase_list, overdue
from .match import ACTIONS
from .orders import Orders

HEAD, INPUT, ALERT = PatternFill("solid", fgColor="1F4FA8"), PatternFill("solid", fgColor="FFF3C9"), PatternFill("solid", fgColor="F9C9C1")


def sheet(book: Workbook, name: str, note: str, head: list[str], widths: list[int]):
    ws = book.create_sheet(name)
    ws["A1"], ws["A2"] = name, note
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(head))
    ws.row_dimensions[2].height = 32
    for c, (h, w) in enumerate(zip(head, widths, strict=True), 1):
        cell = ws.cell(4, c, h)
        cell.font, cell.fill = Font(bold=True, color="FFFFFF"), HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.freeze_panes = "A5"
    return ws


def tracker(lines: list[dict], items: dict, sent: list[dict], matched: list[dict], o: Orders, day: np.datetime64, result: dict, cfg: dict, out: Path) -> None:
    book = Workbook()
    book.remove(book.active)

    ws = sheet(
        book,
        "Orders",
        "Every line from every portal in one layout. Lines with a note wait until someone fixes them.",
        ["Portal", "Order", "Product", "Name", "Ordered on", "Units", "Price", "PIN code", "Deliver by", "What to fix"],
        [13, 12, 10, 24, 12, 9, 10, 10, 12, 52],
    )
    for x in lines:
        ws.append(
            [
                x["portal"],
                x["po"],
                x["sku"],
                items.get(x["sku"], {}).get("name", "Not in the product list"),
                x["date"],
                x["qty"],
                x["price"],
                x["pin"],
                x["deliver_by"],
                "; ".join(x["notes"]),
            ]
        )
    ws.conditional_formatting.add(f"A5:J{ws.max_row}", FormulaRule(formula=['$J5<>""'], fill=ALERT))
    ws.auto_filter.ref = f"A4:J{ws.max_row}"

    ws = sheet(
        book,
        "Dispatch",
        "Stock goes to the earliest delivery slot first, in full cases. Short units need a second dispatch or a call to the buyer.",
        ["Deliver by", "Order", "Product", "Ordered", "Send", "Short", "Cases", "PIN code", "Label printed", "Picked up"],
        [12, 12, 10, 10, 10, 10, 9, 10, 13, 12],
    )
    for i, x in enumerate(sent, 5):
        ws.append([x["deliver_by"], x["po"], x["sku"], x["qty"], x["send"], f"=D{i}-E{i}", x["cases"], x["pin"], "", ""])
        for c in "IJ":
            ws[f"{c}{i}"].fill = INPUT
    yes = DataValidation(type="list", formula1='"Yes,No"', allow_blank=True)
    yes.add(f"I5:J{ws.max_row}")
    ws.add_data_validation(yes)
    ws.conditional_formatting.add(f"F5:F{ws.max_row}", FormulaRule(formula=["$F5>0"], fill=ALERT))

    ws = sheet(
        book,
        "Matching",
        "Sent, invoiced and delivered units side by side. Type over the yellow cells: the result and the action update.",
        ["Order", "Product", "Sent", "Invoiced", "Delivered", "Signed proof", "Result", "Action"],
        [12, 10, 9, 10, 11, 13, 22, 62],
    )
    for i, x in enumerate(matched, 5):
        verdict = f'=IF(AND(D{i}=0,OR(C{i}>0,E{i}>0)),"sent without invoice",IF(F{i}<>"Yes","no proof",IF(D{i}>C{i},"billed too much",IF(E{i}<D{i},"short delivery",IF(E{i}>D{i},"delivered too much","ok")))))'
        ws.append(
            [
                x["po"],
                x["sku"],
                x["sent"],
                x["invoiced"],
                x["delivered"],
                "Yes" if x["signed"] else "No",
                verdict,
                f"=INDEX($L$5:$L${4 + len(ACTIONS)},MATCH(G{i},$K$5:$K${4 + len(ACTIONS)},0))",
            ]
        )
        for c in "CDEF":
            ws[f"{c}{i}"].fill = INPUT
    last = ws.max_row
    ws["K4"], ws["L4"], ws["M4"] = "Result", "Action", "Lines"
    for i, (k, v) in enumerate(ACTIONS.items(), 5):
        ws[f"K{i}"], ws[f"L{i}"], ws[f"M{i}"] = k, v, f"=COUNTIF($G$5:$G${last},K{i})"
    for c, w in zip("KLM", (22, 62, 8), strict=True):
        ws[f"{c}4"].font, ws[f"{c}4"].fill = Font(bold=True, color="FFFFFF"), HEAD
        ws.column_dimensions[c].width = w
    ws.conditional_formatting.add(f"A5:H{last}", FormulaRule(formula=['$G5<>"ok"'], fill=ALERT))

    now = overdue(o, day)
    ws = sheet(
        book,
        "Chase today",
        f"Real orders as they stood on {day}. {now['on_the_road']:,} were with the courier, {now['past_promise']:,} already past their date, and {now['missed_pickup']:,} had missed pickup.",
        ["Call", "Order", "Days on the road", "Promised", "Days left", "Message to the courier", "Courier's answer"],
        [7, 16, 12, 12, 10, 88, 30],
    )
    for i, x in enumerate(chase_list(o, day, cfg["chase"]["calls_a_day"], cfg["chase"]["least_days_left"]), 5):
        ws.append(
            [
                i - 4,
                x["order"],
                x["days_on_road"],
                np.datetime64(x["promised"]).astype(object),
                x["days_left"],
                f'="Order "&B{i}&" is promised for "&TEXT(D{i},"d mmm")&", "&E{i}&" days from now. It has been with you "&C{i}&" days. Where is it, and when will it arrive?"',
                "",
            ]
        )
        ws[f"G{i}"].fill = INPUT

    ws = sheet(
        book,
        "Which rule works",
        f"Every day from {result['from']} to {result['to']} replayed. Share of late orders each rule found at least 2 days before the promised date.",
        ["Rule", *[f"{n} calls a day" for n in result["rules"]], f"Median days of notice, {result['usual_calls']} calls"],
        [40, 14, 14, 14, 14, 22],
    )
    for k, name in RULES.items():
        ws.append([name, *[v[k]["caught"] for v in result["rules"].values()], result["rules"][str(result["usual_calls"])][k]["days_of_notice"]])
        for c in range(2, 2 + len(result["rules"])):
            ws.cell(ws.max_row, c).number_format = "0%"
    for ws in book:
        for row in ws.iter_rows(min_row=5):
            for c in row:
                if hasattr(c.value, "year"):
                    c.number_format = "dd mmm yyyy"
    book.save(out)
