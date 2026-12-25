"""The real orders: load, check, and rebuild from the published files. Dates are whole days."""

from dataclasses import dataclass, fields
from pathlib import Path

import duckdb
import numpy as np

NEVER = np.datetime64("2099-01-01")
DAY = np.timedelta64(1, "D")


@dataclass(frozen=True)
class Orders:
    order: np.ndarray
    status: np.ndarray
    bought: np.ndarray
    pickup_by: np.ndarray  # last day the seller could hand it to the courier
    picked: np.ndarray  # handed to the courier, NEVER if it was not
    delivered: np.ndarray  # reached the customer, NEVER if it did not
    promised: np.ndarray  # date the customer was given

    def __len__(self) -> int:
        return len(self.order)

    def pick(self, where) -> "Orders":
        return Orders(*(getattr(self, f.name)[where] for f in fields(self)))

    @property
    def late(self) -> np.ndarray:
        """Arrived after the promised date, or never arrived."""
        return self.delivered > self.promised


def load(path: Path) -> Orders:
    if not Path(path).exists():
        raise FileNotFoundError(f"no order file at {path}")
    names = [f.name for f in fields(Orders)]
    columns = ", ".join(f'"{n}"' for n in names)
    r = duckdb.sql(f"select {columns} from read_parquet('{Path(path).as_posix()}') order by bought, \"order\"").fetchnumpy()
    text = [np.asarray(r[k]).astype(str) for k in names[:2]]
    days = []
    for k in names[2:]:
        v = np.ma.asarray(r[k]).astype("datetime64[D]")
        days.append(np.where(np.ma.getmaskarray(v) | np.isnat(v.data), NEVER, v.data))
    return Orders(*text, *days)


def checks(o: Orders) -> list[tuple[str, bool]]:
    return [
        ("there are orders", len(o) > 0),
        ("no order appears twice", len(np.unique(o.order)) == len(o)),
        ("every order has a promised date", bool((o.promised != NEVER).all())),
        ("no promise is earlier than the order", bool((o.promised >= o.bought).all())),
        ("under 0.1% were delivered before pickup", float(np.mean((o.picked != NEVER) & (o.delivered < o.picked))) < 0.001),
    ]


def require(o: Orders) -> None:
    bad = [name for name, ok in checks(o) if not ok]
    if bad:
        raise ValueError("data check failed: " + "; ".join(bad))


def extract(folder: Path, out: Path) -> int:
    """Keep only the dates from the two published files. No customer, seller or price goes in."""
    a, b = ((folder / f"olist_{n}_dataset.csv").as_posix() for n in ("orders", "order_items"))
    db = duckdb.connect()
    db.execute(
        f"""copy (
            with limits as (select order_id, min(shipping_limit_date)::date as pickup_by from read_csv('{b}') group by 1)
            select left(order_id, 12) as "order", order_status as status, order_purchase_timestamp::date as bought, pickup_by,
                   order_delivered_carrier_date::date as picked, order_delivered_customer_date::date as delivered,
                   order_estimated_delivery_date::date as promised
            from read_csv('{a}') join limits using (order_id) order by bought, 1
        ) to '{Path(out).as_posix()}' (format parquet, compression zstd)"""
    )
    return db.execute(f"select count(*) from read_parquet('{Path(out).as_posix()}')").fetchone()[0]
