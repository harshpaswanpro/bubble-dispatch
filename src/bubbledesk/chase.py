"""Which orders should someone call the courier about today? Rules only see what was known that morning."""

import numpy as np

from .orders import DAY, NEVER, Orders

RULES = {
    "oldest": "Longest on the road first",
    "oldest_order": "Oldest order first",
    "promise": "Nearest promised date first",
    "risk": "Risk score learned from past orders",
    "random": "Any order",
}


def on_the_road(o: Orders, day: np.datetime64, least_left: int = 2) -> np.ndarray:
    """Row numbers of orders with the courier that morning and at least `least_left` days before the promise."""
    return np.flatnonzero((o.picked <= day) & (o.delivered > day) & (o.promised >= day + least_left * DAY))


def rank(o: Orders, rows: np.ndarray, day: np.datetime64, rule: str, risk=None, rng=None) -> np.ndarray:
    """The same rows, most urgent first."""
    if rule == "oldest":
        return rows[np.lexsort((o.promised[rows], o.picked[rows]))]
    if rule == "oldest_order":
        return rows[np.lexsort((o.promised[rows], o.bought[rows]))]
    if rule == "promise":
        return rows[np.lexsort((o.picked[rows], o.promised[rows]))]
    if rule == "risk":
        return rows[np.argsort(-risk.score(o, rows, day), kind="stable")]
    if rule == "random":
        return rng.permutation(rows)
    raise ValueError(f"unknown rule {rule!r}, use one of {', '.join(RULES)}")


def chase_list(o: Orders, day: np.datetime64, calls: int, least_left: int = 2) -> list[dict]:
    """Today's calls, nearest promised date first."""
    rows = rank(o, on_the_road(o, day, least_left), day, "promise")[:calls]
    return [
        {"order": str(o.order[i]), "days_on_road": int((day - o.picked[i]).astype(int)), "promised": str(o.promised[i]), "days_left": int((o.promised[i] - day).astype(int))}
        for i in rows
    ]


def overdue(o: Orders, day: np.datetime64) -> dict:
    late = (o.picked <= day) & (o.delivered > day) & (o.promised < day)
    waiting = (o.bought <= day) & (o.picked > day) & (o.pickup_by < day) & ~np.isin(o.status, ["canceled", "unavailable"])
    return {"on_the_road": int(((o.picked <= day) & (o.delivered > day)).sum()), "past_promise": int(late.sum()), "missed_pickup": int(waiting.sum())}


def proof_gaps(o: Orders) -> dict:
    """Records that do not add up and need delivery proof or a correction."""
    got, went = o.delivered != NEVER, o.picked != NEVER
    return {
        "marked delivered, no delivery date": int(((o.status == "delivered") & ~got).sum()),
        "cancelled, but has a delivery date": int(((o.status == "canceled") & got).sum()),
        "handed to courier, never delivered": int((went & ~got & (o.status == "shipped")).sum()),
        "delivered before it was picked up": int((went & got & (o.delivered < o.picked)).sum()),
    }


class Risk:
    """Share of past orders that ended late, by days on the road, days left and length of the promise."""

    def __init__(self, n: np.ndarray, k: np.ndarray):
        def near(z):
            q = np.pad(z, ((2, 2), (2, 2), (0, 0)))
            return sum(q[2 + i : 33 + i, 2 + j : 33 + j] for i in range(-2, 3) for j in range(-2, 3))

        n, k = near(n), near(k)
        mean = k.sum() / max(n.sum(), 1)
        both = (k.sum(2, keepdims=True) + 20 * mean) / (n.sum(2, keepdims=True) + 20)
        self.table = (k + 30 * both) / (n + 30)

    @staticmethod
    def cell(o: Orders, rows, day):
        road = np.minimum((day - o.picked[rows]).astype(int), 30)
        left = np.clip((o.promised[rows] - day).astype(int), 0, 30)
        return road, left, np.digitize((o.promised[rows] - o.bought[rows]).astype(int), [15, 22, 29, 40])

    def score(self, o, rows, day):
        return self.table[self.cell(o, rows, day)]

    @classmethod
    def learn(cls, o: Orders, day: np.datetime64, days: int) -> "Risk":
        """Only orders whose promised date has already passed, so nothing from the future leaks in."""
        n, k = np.zeros((31, 31, 5)), np.zeros((31, 31, 5))
        known = o.pick((o.promised < day) & (o.picked != NEVER) & (o.promised >= day - days * DAY))
        for t in np.arange(day - days * DAY, day):
            rows = on_the_road(known, t, 0)
            c = cls.cell(known, rows, t)
            np.add.at(n, c, 1)
            np.add.at(k, c, known.late[rows])
        return cls(n, k)
