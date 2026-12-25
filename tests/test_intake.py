from datetime import date

import pytest

from bubbledesk.intake import check, dispatch, intake, read_portal

ITEMS = {"A": {"name": "a", "case": 12, "price": 100.0, "stock": 60}}


def line(**k):
    return {"portal": "p", "line": 2, "po": "1", "sku": "A", "pin": "560067", "qty": 24, "price": 100.0, "date": date(2027, 1, 1), "deliver_by": date(2027, 1, 5), "notes": [], **k}


def test_planted_mistakes_are_the_only_ones_found(cfg):
    lines, _ = intake(cfg)
    found = {(x["po"], x["sku"]): x["notes"][0] for x in lines if x["notes"]}
    assert found == {
        ("PA-7103", "LL-1L"): "130 is not full cases of 12",
        ("PA-7104", "LL-3L"): "same order and product as line 7",
        ("PA-7105", "DW-1L"): "price 149.00, list says 155.00",
        ("B/2208", "SC-500"): "PIN code 41104 is not 6 digits",
        ("B/2210", "HW-250"): "unknown product HW-250",
        ("D-320", "DW-1L"): "date not readable: 2027-01-14",
    }


def test_cases_become_units_and_codes_become_capitals(cfg):
    lines, _ = intake(cfg)
    by = {(x["po"], x["sku"]): x for x in lines}
    assert by["D-318", "LL-1L"]["qty"] == 20 * 12
    assert by["B/2207", "FC-1L"]["date"] == date(2027, 1, 4)


@pytest.mark.parametrize(
    "change,note",
    [
        ({"qty": 0}, "not above zero"),
        ({"pin": "012345"}, "PIN code"),
        ({"deliver_by": date(2026, 12, 1)}, "needed before"),
        ({"price": 103.0}, "list says"),
        ({"qty": 13}, "full cases"),
    ],
)
def test_each_check(change, note):
    assert any(note in n for n in check([line(**change)], ITEMS, 0.01)[0]["notes"])


def test_a_small_price_difference_is_allowed():
    assert check([line(price=100.9)], ITEMS, 0.01)[0]["ok"]


def test_changed_portal_layout_is_a_clear_error(tmp_path):
    (tmp_path / "x.csv").write_text("PO,Amount\n1,2\n", encoding="utf8")
    with pytest.raises(ValueError, match="no column Qty"):
        read_portal("x", {"file": "x.csv", "columns": {"po": "PO", "qty": "Qty"}, "date_format": "%Y", "qty_in": "units"}, tmp_path, {})


def test_unreadable_numbers_do_not_stop_the_run(tmp_path):
    (tmp_path / "x.csv").write_text("po,date,sku,qty,price,pin,by\n1,2027-01-01,A,two,,560067,2027-01-02\n", encoding="utf8")
    cols = {"po": "po", "date": "date", "sku": "sku", "qty": "qty", "price": "price", "pin": "pin", "deliver_by": "by"}
    x = read_portal("x", {"file": "x.csv", "columns": cols, "date_format": "%Y-%m-%d", "qty_in": "units"}, tmp_path, ITEMS)[0]
    assert x["notes"] == ["qty not readable: two", "price not readable: blank"]


def test_earliest_slot_gets_the_stock_in_full_cases():
    a, b = line(po="late", qty=48, deliver_by=date(2027, 1, 9)), line(po="soon", qty=36, deliver_by=date(2027, 1, 3))
    out = dispatch(check([a, b], ITEMS, 0.01), ITEMS)
    assert [(x["po"], x["send"], x["short"]) for x in out] == [("soon", 36, 0), ("late", 24, 24)]


def test_stock_is_never_oversold(cfg):
    lines, items = intake(cfg)
    out = dispatch(lines, items)
    for sku, item in items.items():
        assert sum(x["send"] for x in out if x["sku"] == sku) <= item["stock"]
    assert all(x["send"] % items[x["sku"]]["case"] == 0 for x in out)
