from pathlib import Path

import numpy as np
import pytest

from bubbledesk.__main__ import settings
from bubbledesk.orders import NEVER, Orders, load

ROOT = Path(__file__).parents[1]


@pytest.fixture(scope="session")
def cfg():
    return settings(ROOT / "config.yml")


@pytest.fixture(scope="session")
def real(cfg):
    return load(cfg["orders"])


@pytest.fixture
def make():
    """Orders from (picked, delivered or None, promised), all bought on 1 January 2018."""

    def build(rows, bought="2018-01-01"):
        day = [np.array([NEVER if v is None else np.datetime64(v) for v in col], "datetime64[D]") for col in zip(*rows, strict=True)]
        n = len(rows)
        same = np.full(n, np.datetime64(bought), "datetime64[D]")
        return Orders(np.array([f"o{i}" for i in range(n)]), np.array(["shipped"] * n), same, same + np.timedelta64(3, "D"), *day)

    return build
