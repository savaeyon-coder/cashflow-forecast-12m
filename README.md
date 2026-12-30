# cashflow-forecast-12m

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](cashflow_forecast.py)

Build a **12-month cash forecast** from a simple CSV of expected income and expenses. For each month you get the opening balance, inflows, outflows, net cash flow and closing balance, plus a warning if the balance goes negative.

- Standard library only: Python 3.9 or newer, nothing to install.
- One-off, monthly, quarterly and yearly items.
- Comma or semicolon separated CSV (semicolon files may use decimal commas).
- Export the forecast to CSV.

## CSV format

| Column | Meaning |
| --- | --- |
| `name` | Label of the item |
| `direction` | `inflow` or `outflow` |
| `amount` | Positive amount per occurrence |
| `frequency` | `once`, `monthly`, `quarterly` or `yearly` |
| `start_month` | First month, `1`-`12` (1 = first forecast month) or `YYYY-MM` (requires `--start`) |
| `end_month` | Last month, same format; empty means the end of the forecast |

See [examples/items.csv](examples/items.csv):

```csv
name,direction,amount,frequency,start_month,end_month
Monthly retainer - Client A,inflow,1800,monthly,1,12
Website project - Client B,inflow,2400,once,3,
Rent and utilities,outflow,750,monthly,1,12
Accountant,outflow,150,quarterly,3,12
Professional insurance,outflow,420,yearly,2,
```

## Installation

```bash
git clone https://github.com/savaeyon-coder/cashflow-forecast-12m.git
cd cashflow-forecast-12m
```

## Usage

```bash
python3 cashflow_forecast.py examples/items.csv --opening-balance 5000 --start 2027-01
```

```text
12-month cash forecast (EUR)
Month      Opening    Inflows   Outflows        Net    Closing
-------  ---------  ---------  ---------  ---------  ---------
2027-01   5,000.00   1,800.00     840.00     960.00   5,960.00
2027-02   5,960.00   1,800.00   1,260.00     540.00   6,500.00
2027-03   6,500.00   4,200.00     990.00   3,210.00   9,710.00
2027-04   9,710.00   1,800.00   2,240.00    -440.00   9,270.00
2027-05   9,270.00   1,800.00     840.00     960.00  10,230.00
2027-06  10,230.00   1,800.00   3,590.00  -1,790.00   8,440.00
2027-07   8,440.00   1,800.00     840.00     960.00   9,400.00
2027-08   9,400.00   5,000.00     840.00   4,160.00  13,560.00
2027-09  13,560.00   1,800.00     990.00     810.00  14,370.00
2027-10  14,370.00   1,800.00     840.00     960.00  15,330.00
2027-11  15,330.00   1,800.00   2,940.00  -1,140.00  14,190.00
2027-12  14,190.00   1,800.00     990.00     810.00  15,000.00
-------  ---------  ---------  ---------  ---------  ---------
Total               27,200.00  17,200.00  10,000.00  15,000.00
```

Write the result to a CSV file:

```bash
python3 cashflow_forecast.py examples/items.csv -o 5000 -s 2027-01 --csv-out forecast.csv
```

Options:

```text
  -o, --opening-balance   cash at the start of month 1 (default 0)
  -s, --start             first forecast month as YYYY-MM
      --csv-out FILE      also write the forecast to a CSV file
  -c, --currency          currency label (default EUR)
```

The forecast is a planning aid based on the items you enter; it is not accounting or financial advice.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Need a ready-made Excel version?

If you prefer spreadsheets, see the [SAVAELYON tools](https://savaeyon-coder.github.io/): **SVC-COM-01**, an Excel cash-flow dashboard, and **DP-003**, a macro-free Excel quote builder and job tracker.

## License

[MIT](LICENSE)
