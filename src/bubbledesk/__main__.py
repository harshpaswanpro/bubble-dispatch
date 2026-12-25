"""Commands: intake, dispatch, match, chase, study, report, extract."""

import argparse
import json
import logging
import sys
from pathlib import Path

import numpy as np
import yaml

from . import charts, reports, site
from .chase import chase_list, overdue
from .intake import dispatch, intake
from .match import ACTIONS, match
from .orders import checks, extract, load, require
from .study import study

log = logging.getLogger("desk")
SHOW_DAY = "2018-06-20"


def settings(path: Path) -> dict:
    cfg = yaml.safe_load(path.read_text(encoding="utf8"))
    for k in ("orders", "inbox"):
        cfg[k] = path.parent / cfg[k]
    return cfg


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="desk", description="From order files to signed delivery proof")
    p.add_argument("--config", type=Path, default=Path("config.yml"))
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("intake", help="read every portal file and list what needs fixing")
    sub.add_parser("dispatch", help="give stock to clean orders, earliest slot first")
    sub.add_parser("match", help="compare sent, invoiced and delivered units")
    c = sub.add_parser("chase", help="which orders to call the courier about on a day")
    c.add_argument("--on", default=SHOW_DAY)
    c.add_argument("--calls", type=int)
    sub.add_parser("study", help="replay every day and compare chase rules")
    sub.add_parser("report", help="Excel tracker, chart and the page")
    e = sub.add_parser("extract", help="rebuild data/orders.parquet from the published files")
    e.add_argument("folder", type=Path)
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        cfg = settings(a.config)
        root = a.config.resolve().parent
        if a.command == "extract":
            log.info("%d orders written", extract(a.folder, cfg["orders"]))
            return 0
        if a.command in ("intake", "dispatch", "match"):
            lines, items = intake(cfg)
            if a.command == "intake":
                for x in lines:
                    print(f"{x['po']:9s}{x['sku']:8s}{x['qty']:>5d}  {'; '.join(x['notes']) or 'ok'}")
                log.info("%d of %d lines are clean", sum(x["ok"] for x in lines), len(lines))
            elif a.command == "dispatch":
                for x in dispatch(lines, items):
                    print(f"{x['deliver_by']}  {x['po']:9s}{x['sku']:8s}send {x['send']:>4d} in {x['cases']:>3d} cases" + (f", short {x['short']}" if x["short"] else ""))
            else:
                for m in match(dispatch(lines, items), cfg["inbox"]):
                    print(f"{m['po']:9s}{m['sku']:8s}{m['sent']:>5d}{m['invoiced']:>6d}{m['delivered']:>6d}  {m['result']}: {ACTIONS[m['result']]}")
            return 0
        o = load(cfg["orders"])
        require(o)
        if a.command == "chase":
            day = np.datetime64(a.on)
            print(", ".join(f"{k.replace('_', ' ')} {v:,}" for k, v in overdue(o, day).items()))
            for x in chase_list(o, day, a.calls or cfg["chase"]["calls_a_day"], cfg["chase"]["least_days_left"]):
                print(f"{x['order']}  {x['days_on_road']:>3d} days on the road, {x['days_left']:>2d} left, promised {x['promised']}")
        elif a.command == "study":
            out = study(o, cfg)
            (root / "reports/results.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf8", newline="\n")
            log.info("nearest promise caught %.0f%% of late orders", out["rules"][str(out["usual_calls"])]["promise"]["caught"] * 100)
        elif a.command == "report":
            result = json.loads((root / "reports/results.json").read_text(encoding="utf8"))
            for name, ok in checks(o):
                log.info("check: %s: %s", name, "ok" if ok else "FAILED")
            lines, items = intake(cfg)
            sent = dispatch(lines, items)
            matched = match(sent, cfg["inbox"])
            reports.tracker(lines, items, sent, matched, o, np.datetime64(SHOW_DAY), result, cfg, root / "reports/daily_tracker.xlsx")
            charts.rules(result, root / "assets/rules.png")
            site.build(site.page_data(o, lines, items, matched, result, cfg), root / "docs/index.html")
            log.info("tracker, chart and page written")
    except (FileNotFoundError, ValueError, KeyError) as err:
        log.error("%s", err)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
