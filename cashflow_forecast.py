#!/usr/bin/env python3
"""cashflow-forecast-12m: build a 12-month cash forecast from a CSV of cash items.

Standard library only (Python 3.9+).

CSV columns (header required, comma or semicolon separated):
    name,direction,amount,frequency,start_month,end_month

    direction   : inflow | outflow
    amount      : positive number (per occurrence)
    frequency   : once | monthly | quarterly | yearly
    start_month : first month of the item, 1-12 (1 = first forecast month)
                  or YYYY-MM (absolute, needs --start)
    end_month   : last month, same format; empty = month 12

Usage:
    python3 cashflow_forecast.py items.csv --opening-balance 5000
    python3 cashflow_forecast.py items.csv --start 2027-01 --csv-out forecast.csv
"""
from __future__ import annotations

import argparse
import csv
import io
import sys
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

__version__ = "1.0.0"

MONTHS = 12
DIRECTIONS = {"inflow", "outflow"}
FREQUENCIES = {"once", "monthly", "quarterly", "yearly"}
STEP = {"once": None, "monthly": 1, "quarterly": 3, "yearly": 12}
CENT = Decimal("0.01")


class ForecastError(ValueError):
    """Invalid input."""


@dataclass
class Item:
    name: str
    direction: str
    amount: Decimal
    frequency: str
    start: int  # 1-based index in the forecast window (may be < 1 if it started earlier)
    end: int


def parse_month_label(value: str) -> tuple[int, int]:
    """Parse YYYY-MM into (year, month)."""
    try:
        y, m = value.strip().split("-")
        year, month = int(y), int(m)
    except ValueError as exc:
        raise ForecastError(f"invalid month '{value}', expected YYYY-MM") from exc
    if not 1 <= month <= 12 or len(y) != 4:
        raise ForecastError(f"invalid month '{value}', expected YYYY-MM")
    return year, month


def month_labels(start: str | None) -> list[str]:
    if start is None:
        return [f"M{i}" for i in range(1, MONTHS + 1)]
    year, month = parse_month_label(start)
    labels = []
    for i in range(MONTHS):
        idx = (month - 1) + i
        labels.append(f"{year + idx // 12:04d}-{idx % 12 + 1:02d}")
    return labels


def _to_index(value: str, start: str | None, field: str, line: int) -> int:
    value = value.strip()
    if "-" in value:
        if start is None:
            raise ForecastError(f"line {line}: {field} '{value}' is absolute (YYYY-MM); pass --start YYYY-MM")
        y0, m0 = parse_month_label(start)
        y, m = parse_month_label(value)
        return (y - y0) * 12 + (m - m0) + 1
    try:
        return int(value)
    except ValueError as exc:
        raise ForecastError(f"line {line}: {field} '{value}' must be 1-12 or YYYY-MM") from exc


def _parse_amount(value: str, line: int) -> Decimal:
    v = value.strip().replace(" ", "")
    if "," in v and "." not in v:
        v = v.replace(",", ".")
    try:
        amount = Decimal(v)
    except InvalidOperation as exc:
        raise ForecastError(f"line {line}: amount '{value}' is not a number") from exc
    if not amount.is_finite() or amount < 0:
        raise ForecastError(f"line {line}: amount must be a positive number (use 'direction' for the sign)")
    return amount


def read_items(text: str, start: str | None = None) -> list[Item]:
    sample = text.lstrip("\ufeff")
    first_line = sample.splitlines()[0] if sample.strip() else ""
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    reader = csv.DictReader(io.StringIO(sample), delimiter=delimiter)
    if not reader.fieldnames:
        raise ForecastError("CSV is empty")
    fields = {f.strip().lower(): f for f in reader.fieldnames}
    required = ["name", "direction", "amount", "frequency", "start_month"]
    missing = [f for f in required if f not in fields]
    if missing:
        raise ForecastError("missing column(s): " + ", ".join(missing))

    items: list[Item] = []
    for line, row in enumerate(reader, start=2):
        get = lambda key: (row.get(fields[key]) or "").strip() if key in fields else ""
        if not any((v or "").strip() for v in row.values() if isinstance(v, str)):
            continue
        name = get("name") or f"item {line}"
        direction = get("direction").lower()
        frequency = get("frequency").lower()
        if direction not in DIRECTIONS:
            raise ForecastError(f"line {line}: direction must be inflow or outflow (got '{direction}')")
        if frequency not in FREQUENCIES:
            raise ForecastError(f"line {line}: frequency must be one of {', '.join(sorted(FREQUENCIES))} (got '{frequency}')")
        amount = _parse_amount(get("amount"), line)
        start_raw = get("start_month")
        if not start_raw:
            raise ForecastError(f"line {line}: start_month is required")
        s = _to_index(start_raw, start, "start_month", line)
        end_raw = get("end_month")
        e = _to_index(end_raw, start, "end_month", line) if end_raw else MONTHS
        if "-" not in start_raw and not 1 <= s <= MONTHS:
            raise ForecastError(f"line {line}: start_month must be between 1 and 12")
        if e < s:
            raise ForecastError(f"line {line}: end_month is before start_month")
        items.append(Item(name, direction, amount, frequency, s, e))
    if not items:
        raise ForecastError("CSV contains no items")
    return items


def occurrences(item: Item) -> list[int]:
    """Forecast months (1-12) in which the item occurs."""
    out = []
    step = STEP[item.frequency]
    if step is None:
        if 1 <= item.start <= MONTHS and item.start <= item.end:
            out.append(item.start)
        return out
    m = item.start
    # Items that began before the window: advance to the first occurrence inside it.
    while m < 1:
        m += step
    while m <= min(item.end, MONTHS):
        out.append(m)
        m += step
    return out


def forecast(items: list[Item], opening_balance: Decimal) -> list[dict]:
    inflows = [Decimal(0)] * MONTHS
    outflows = [Decimal(0)] * MONTHS
    for item in items:
        for m in occurrences(item):
            if item.direction == "inflow":
                inflows[m - 1] += item.amount
            else:
                outflows[m - 1] += item.amount
    rows = []
    balance = opening_balance
    for i in range(MONTHS):
        opening = balance
        net = inflows[i] - outflows[i]
        balance = opening + net
        rows.append({
            "opening": opening,
            "inflows": inflows[i],
            "outflows": outflows[i],
            "net": net,
            "closing": balance,
        })
    return rows


def _fmt(d: Decimal) -> str:
    return f"{d.quantize(CENT, rounding=ROUND_HALF_UP):,.2f}"


def format_table(rows: list[dict], labels: list[str], currency: str) -> str:
    header = ["Month", "Opening", "Inflows", "Outflows", "Net", "Closing"]
    body = [[labels[i], _fmt(r["opening"]), _fmt(r["inflows"]), _fmt(r["outflows"]), _fmt(r["net"]), _fmt(r["closing"])]
            for i, r in enumerate(rows)]
    total_in = sum((r["inflows"] for r in rows), Decimal(0))
    total_out = sum((r["outflows"] for r in rows), Decimal(0))
    body.append(["Total", "", _fmt(total_in), _fmt(total_out), _fmt(total_in - total_out), _fmt(rows[-1]["closing"])])
    widths = [max(len(header[c]), *(len(b[c]) for b in body)) for c in range(len(header))]
    def line(cells):
        return "  ".join(c.ljust(widths[i]) if i == 0 else c.rjust(widths[i]) for i, c in enumerate(cells))
    sep = "  ".join("-" * w for w in widths)
    out = [f"12-month cash forecast ({currency})", line(header), sep]
    out += [line(b) for b in body[:-1]]
    out += [sep, line(body[-1])]
    lowest = min(rows, key=lambda r: r["closing"])
    if lowest["closing"] < 0:
        out.append("")
        out.append(f"Warning: closing balance goes negative (lowest {_fmt(lowest['closing'])} {currency} in {labels[rows.index(lowest)]}).")
    return "\n".join(out)


def write_csv(rows: list[dict], labels: list[str], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["month", "opening", "inflows", "outflows", "net", "closing"])
        for label, r in zip(labels, rows):
            w.writerow([label] + [str(r[k].quantize(CENT, rounding=ROUND_HALF_UP)) for k in ("opening", "inflows", "outflows", "net", "closing")])


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cashflow-forecast", description="12-month cash forecast from a CSV of cash items (no dependencies).")
    p.add_argument("csv_file", help="CSV with columns name,direction,amount,frequency,start_month,end_month")
    p.add_argument("-o", "--opening-balance", default="0", help="cash at the start of month 1 (default 0)")
    p.add_argument("-s", "--start", help="first forecast month as YYYY-MM (labels months and allows absolute months in the CSV)")
    p.add_argument("--csv-out", help="also write the forecast to this CSV file")
    p.add_argument("-c", "--currency", default="EUR", help="currency label (default EUR)")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.start:
            parse_month_label(args.start)
        with open(args.csv_file, encoding="utf-8-sig") as fh:
            items = read_items(fh.read(), args.start)
        opening = Decimal(str(args.opening_balance).replace(",", "."))
        rows = forecast(items, opening)
        labels = month_labels(args.start)
        print(format_table(rows, labels, args.currency))
        if args.csv_out:
            write_csv(rows, labels, args.csv_out)
    except FileNotFoundError:
        print(f"error: file not found: {args.csv_file}", file=sys.stderr)
        return 2
    except (ForecastError, InvalidOperation) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
