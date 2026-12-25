import numpy as np
import pytest

from bubbledesk.chase import Risk, chase_list, on_the_road, proof_gaps, rank
from bubbledesk.orders import NEVER, checks, load
from bubbledesk.study import replay

DAY = np.datetime64("2018-01-10")


def test_only_open_orders_with_time_left_are_chased(make):
    o = make([("2018-01-05", None, "2018-01-12"), ("2018-01-05", "2018-01-09", "2018-01-12"), ("2018-01-11", None, "2018-01-20"), ("2018-01-05", None, "2018-01-11")])
    assert on_the_road(o, DAY).tolist() == [0]


def test_rules_put_different_orders_first(make):
    o = make([("2018-01-02", None, "2018-01-30"), ("2018-01-08", None, "2018-01-12")])
    rows = on_the_road(o, DAY)
    assert rank(o, rows, DAY, "oldest").tolist() == [0, 1]
    assert rank(o, rows, DAY, "promise").tolist() == [1, 0]
    with pytest.raises(ValueError, match="unknown rule"):
        rank(o, rows, DAY, "luck")


def test_same_promise_longest_on_the_road_goes_first(make):
    o = make([("2018-01-08", None, "2018-01-12"), ("2018-01-03", None, "2018-01-12")])
    assert [x["order"] for x in chase_list(o, DAY, 5)] == ["o1", "o0"]


def test_the_list_does_not_depend_on_what_happens_later(make):
    a = make([("2018-01-05", "2018-01-11", "2018-01-14"), ("2018-01-04", "2018-02-20", "2018-01-15")])
    b = make([("2018-01-05", None, "2018-01-14"), ("2018-01-04", "2018-01-12", "2018-01-15")])
    assert chase_list(a, DAY, 5) == chase_list(b, DAY, 5)


def test_risk_score_never_sees_open_promises(make):
    past = [("2017-12-20", "2018-01-02", "2017-12-30")] * 40
    a = make([*past, ("2018-01-05", None, "2018-01-12")], bought="2017-12-15")
    b = make([*past, ("2018-01-05", "2018-01-11", "2018-01-12")], bought="2017-12-15")
    assert np.array_equal(Risk.learn(a, DAY, 60).table, Risk.learn(b, DAY, 60).table)


def test_an_order_is_chased_once_and_caught_once(make):
    cfg = {"chase": {"least_days_left": 2}, "study": {"from": "2018-01-05", "to": "2018-01-20", "learn_days": 30, "refit_every": 5, "seed": 1}}
    r = replay(make([("2018-01-04", "2018-01-18", "2018-01-12"), ("2018-01-04", "2018-01-10", "2018-01-12")]), "promise", 5, cfg)
    assert (r["calls"], r["late_orders"], r["caught"]) == (2, 1, 1.0)
    assert sum(r["by_week"][0]) == 1


def test_real_orders_pass_every_check(real):
    assert all(ok for _, ok in checks(real))
    assert len(real) == 98666
    assert (real.delivered == NEVER).sum() > 0


def test_proof_gaps_on_real_orders(real):
    g = proof_gaps(real)
    assert g["marked delivered, no delivery date"] == 8
    assert g["cancelled, but has a delivery date"] == 6


def test_missing_file_is_a_clear_error(tmp_path):
    with pytest.raises(FileNotFoundError, match="no order file"):
        load(tmp_path / "none.parquet")
