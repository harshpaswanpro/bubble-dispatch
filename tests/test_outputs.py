import json

import numpy as np
import pytest
from conftest import ROOT
from openpyxl import load_workbook

from bubbledesk import reports, site
from bubbledesk.__main__ import main
from bubbledesk.intake import dispatch, intake
from bubbledesk.match import match
from bubbledesk.study import pickup, replay, spread


@pytest.fixture(scope="session")
def saved():
    return json.loads((ROOT / "reports/results.json").read_text(encoding="utf8"))


@pytest.fixture(scope="session")
def desk(cfg):
    lines, items = intake(cfg)
    sent = dispatch(lines, items)
    return lines, items, sent, match(sent, cfg["inbox"])


@pytest.mark.parametrize("rule", ["promise", "oldest", "risk"])
def test_published_results_can_be_repeated(real, cfg, saved, rule):
    assert replay(real, rule, 20, cfg) == saved["rules"]["20"][rule]


def test_published_gap_and_pickup_can_be_repeated(real, cfg, saved):
    r = saved["rules"]["20"]
    assert spread(r["promise"], r["oldest"], cfg["study"]["seed"]) == pytest.approx(saved["gap"]["20"], abs=0.002)
    assert pickup(real) == saved["pickup"]


def test_tracker_formulas(real, cfg, saved, desk, tmp_path):
    lines, items, sent, matched = desk
    path = tmp_path / "t.xlsx"
    reports.tracker(lines, items, sent, matched, real, np.datetime64("2018-06-20"), saved, cfg, path)
    book = load_workbook(path)
    assert book.sheetnames == ["Orders", "Dispatch", "Matching", "Chase today", "Which rule works"]
    assert book["Orders"].max_row == 4 + len(lines)
    assert book["Matching"]["G5"].value.startswith("=IF(AND(D5=0")
    assert book["Chase today"].max_row == 4 + cfg["chase"]["calls_a_day"]


def test_page_is_complete(real, cfg, saved, desk, tmp_path):
    lines, items, _, matched = desk
    data = site.page_data(real, lines, items, matched, saved, cfg)
    assert [len(m["orders"]) for m in data["mornings"]] == [site.SHOWN] * 6
    assert all(sum(x[2] for x in m["orders"]) == site.LATE for m in data["mornings"])
    out = tmp_path / "index.html"
    site.build(data, out)
    page = out.read_text(encoding="utf8")
    assert "/*DATA*/" not in page and "src=" not in page


def test_commands_run(capsys):
    cfg = ["--config", str(ROOT / "config.yml")]
    for c, text in (("intake", "not full cases"), ("dispatch", "short 60"), ("match", "credit note")):
        assert main([*cfg, c]) == 0
        assert text in capsys.readouterr().out
    assert main([*cfg, "chase", "--on", "2018-03-05", "--calls", "3"]) == 0
    assert len(capsys.readouterr().out.splitlines()) == 4


def test_missing_settings_are_a_clear_failure(tmp_path):
    assert main(["--config", str(tmp_path / "none.yml"), "intake"]) == 1
