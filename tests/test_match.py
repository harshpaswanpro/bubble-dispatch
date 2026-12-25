import pytest

from bubbledesk.intake import dispatch, intake
from bubbledesk.match import ACTIONS, match, verdict


@pytest.mark.parametrize(
    "numbers,result",
    [
        ((24, 24, 24, True), "ok"),
        ((24, 24, 24, False), "no proof"),
        ((24, 36, 24, True), "billed too much"),
        ((24, 24, 12, True), "short delivery"),
        ((24, 24, 36, True), "delivered too much"),
        ((24, 0, 24, True), "sent without invoice"),
        ((24, 0, 0, False), "sent without invoice"),
        ((0, 24, 0, False), "no proof"),
    ],
)
def test_verdicts(numbers, result):
    assert verdict(*numbers) == result
    assert result in ACTIONS


def test_planted_mismatches(cfg):
    got = {(m["po"], m["sku"]): m["result"] for m in match(dispatch(*intake(cfg)), cfg["inbox"])}
    assert len(got) == 13
    assert {k: v for k, v in got.items() if v != "ok"} == {
        ("PA-7101", "LL-1L"): "short delivery",
        ("B/2209", "DW-1L"): "no proof",
        ("PA-7102", "SC-500"): "delivered too much",
        ("D-318", "FC-1L"): "billed too much",
        ("D-319", "LL-3L"): "no proof",
        ("D-321", "LL-1L"): "sent without invoice",
    }


def test_part_deliveries_add_up(tmp_path):
    (tmp_path / "invoices.csv").write_text("invoice,po,sku,qty\n1,P,A,24\n", encoding="utf8")
    (tmp_path / "receipts.csv").write_text("po,sku,qty,signed\nP,A,12,yes\nP,A,12,yes\n", encoding="utf8")
    assert match([{"po": "P", "sku": "A", "send": 24}], tmp_path)[0]["result"] == "ok"
