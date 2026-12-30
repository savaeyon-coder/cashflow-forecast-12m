import csv
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cashflow_forecast import ForecastError, forecast, month_labels, occurrences, read_items  # noqa: E402

SCRIPT = ROOT / "cashflow_forecast.py"
HEADER = "name,direction,amount,frequency,start_month,end_month\n"


class ReaderTests(unittest.TestCase):
    def test_example_file(self):
        items = read_items((ROOT / "examples" / "items.csv").read_text())
        self.assertEqual(len(items), 10)

    def test_semicolon_and_decimal_comma(self):
        text = "name;direction;amount;frequency;start_month;end_month\nRent;outflow;750,50;monthly;1;\n"
        items = read_items(text)
        self.assertEqual(items[0].amount, Decimal("750.50"))
        self.assertEqual(items[0].end, 12)

    def test_absolute_months(self):
        text = HEADER + "Project,inflow,1000,once,2027-03,\n"
        items = read_items(text, start="2027-01")
        self.assertEqual(items[0].start, 3)
        with self.assertRaises(ForecastError):
            read_items(text)

    def test_errors(self):
        bad = [
            HEADER + "X,income,10,monthly,1,\n",
            HEADER + "X,inflow,10,weekly,1,\n",
            HEADER + "X,inflow,-10,monthly,1,\n",
            HEADER + "X,inflow,abc,monthly,1,\n",
            HEADER + "X,inflow,10,monthly,13,\n",
            HEADER + "X,inflow,10,monthly,5,3\n",
            HEADER + "X,inflow,10,monthly,,\n",
            "name,amount\nX,10\n",
            HEADER,
        ]
        for text in bad:
            with self.subTest(text=text), self.assertRaises(ForecastError):
                read_items(text)


class ForecastTests(unittest.TestCase):
    def test_occurrences(self):
        items = read_items(
            HEADER
            + "a,inflow,1,monthly,2,5\n"
            + "b,outflow,1,quarterly,3,\n"
            + "c,outflow,1,yearly,4,\n"
            + "d,inflow,1,once,7,\n"
            + "e,inflow,1,monthly,2026-11,2027-02\n",
            start="2027-01",
        )
        self.assertEqual(occurrences(items[0]), [2, 3, 4, 5])
        self.assertEqual(occurrences(items[1]), [3, 6, 9, 12])
        self.assertEqual(occurrences(items[2]), [4])
        self.assertEqual(occurrences(items[3]), [7])
        self.assertEqual(occurrences(items[4]), [1, 2])

    def test_balances_roll_forward(self):
        items = read_items(HEADER + "fee,inflow,100,monthly,1,\n" + "rent,outflow,40,monthly,1,\n")
        rows = forecast(items, Decimal("10"))
        self.assertEqual(rows[0]["closing"], Decimal("70"))
        self.assertEqual(rows[11]["closing"], Decimal("730"))
        self.assertEqual(rows[5]["opening"], rows[4]["closing"])

    def test_month_labels_cross_year(self):
        labels = month_labels("2026-11")
        self.assertEqual(labels[0], "2026-11")
        self.assertEqual(labels[2], "2027-01")
        self.assertEqual(labels[-1], "2027-10")
        self.assertEqual(month_labels(None)[0], "M1")


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def test_example(self):
        p = self.run_cli(str(ROOT / "examples" / "items.csv"), "-o", "5000", "-s", "2027-01")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("2027-12", p.stdout)
        self.assertIn("15,000.00", p.stdout)

    def test_csv_out_and_negative_warning(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "in.csv"
            src.write_text(HEADER + "rent,outflow,1000,monthly,1,\n")
            out = Path(d) / "out.csv"
            p = self.run_cli(str(src), "-o", "500", "--csv-out", str(out))
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("negative", p.stdout)
            with open(out) as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 12)
            self.assertEqual(rows[-1]["closing"], "-11500.00")

    def test_bad_file(self):
        p = self.run_cli("/nonexistent/items.csv")
        self.assertEqual(p.returncode, 2)
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "bad.csv"
            src.write_text(HEADER + "x,inflow,1,weekly,1,\n")
            p = self.run_cli(str(src))
            self.assertEqual(p.returncode, 2)
            self.assertIn("frequency", p.stderr)


if __name__ == "__main__":
    unittest.main()
