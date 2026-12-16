import datetime
import tempfile
import unittest
from pathlib import Path

from fetchers.ps import fetch_dqydj_ps, parse_dqydj_ps


NOW = datetime.datetime(2026, 12, 7, 8, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=8)))


def page(month="11-2026", price="7390.204000", sales="$2,192.80", value="3.37",
         method=True, updated="Dec 6, 2026"):
    methodology = (
        "The index value is the average closing price in a given month, while the sales are "
        "the trailing 12-month (TTM) revenues. Again, the data is trailing twelve-month data, "
        "not point estimates for a given month. In the leading edge quarters, the tool extends "
        "the last known sales data forward. Since 2026, the newest quarters are derived from "
        "the fact sheet's price-to-sales ratio and are approximate. The last 'full month' of sales data."
    ) if method else "Monthly index information with no verified calculation basis."
    return f"""<!doctype html><html><body>
    <p>{methodology}</p>
    <table class="has-fixed-layout sp500-ps-enhanced"><thead>
      <tr><th>Month</th><th>Index Average</th><th>TTM Sales/Sh</th><th>Price/Sales</th></tr>
    </thead><tbody><tr><td>{month}</td><td>{price}</td><td>{sales}</td><td>{value}</td></tr></tbody></table>
    <span>Data last updated: {updated}</span></body></html>"""


class DQYDJPSParserTests(unittest.TestCase):
    def test_positive_latest_complete_month_and_provenance(self):
        result = parse_dqydj_ps(page(), now=NOW)
        self.assertIsNotNone(result)
        self.assertEqual(result["month"], "2026-11")
        self.assertAlmostEqual(result["price"], 7390.204)
        self.assertAlmostEqual(result["sales"], 2192.80)
        self.assertEqual(result["value"], 3.37)
        self.assertEqual(result["source_updated_at"], "2026-12-06")
        self.assertFalse(result["stale"])
        self.assertFalse(result["static_fallback"])
        self.assertIn("approximate", result["method"])

    def test_rejects_missing_or_changed_methodology(self):
        original = page()
        for fragment in (
            "average closing price in a given month",
            "trailing 12-month",
            "(TTM) revenues",
            "leading edge quarters",
            "extends the last known sales data forward",
            "the newest quarters are derived from the fact sheet's price-to-sales ratio and are approximate",
            "last 'full month' of sales data",
        ):
            with self.subTest(fragment=fragment):
                self.assertIsNone(parse_dqydj_ps(original.replace(fragment, "missing"), now=NOW))
        self.assertIsNone(parse_dqydj_ps(page(method=False), now=NOW))

    def test_rejects_value_and_header_errors(self):
        self.assertIsNone(parse_dqydj_ps(page(value="3.40"), now=NOW))
        self.assertIsNone(parse_dqydj_ps(page(price="0"), now=NOW))
        bad_header = page().replace("<th>Price/Sales</th>", "<th>Price/Earnings</th>")
        self.assertIsNone(parse_dqydj_ps(bad_header, now=NOW))

    def test_rejects_invalid_and_incomplete_future_months(self):
        self.assertIsNone(parse_dqydj_ps(page(month="13-2026"), now=NOW))
        self.assertIsNone(parse_dqydj_ps(page(month="12-2026"), now=NOW))
        self.assertIsNone(parse_dqydj_ps(page(month="02-2026"), now=NOW.replace(month=1)))
        # Beijing has entered December, but New York is still in November.
        boundary = datetime.datetime(2026, 12, 1, 1, 0,
                                     tzinfo=datetime.timezone(datetime.timedelta(hours=8)))
        self.assertIsNone(parse_dqydj_ps(page(updated="Nov 30, 2026"), now=boundary))

    def test_rejects_missing_or_future_source_timestamp(self):
        self.assertIsNone(parse_dqydj_ps(page(updated="bad date"), now=NOW))
        self.assertIsNone(parse_dqydj_ps(page(updated="Dec 8, 2026"), now=NOW))


class DQYDJPSFetchTests(unittest.TestCase):
    def test_failed_fetch_uses_last_verified_cache_and_marks_stale(self):
        with tempfile.TemporaryDirectory() as td:
            cache = Path(td) / "ps-cache.json"
            first = fetch_dqydj_ps(fetcher=lambda _url: page(), cache_path=cache, now=NOW)
            self.assertEqual(first["month"], "2026-11")
            self.assertTrue(cache.exists())
            result = fetch_dqydj_ps(fetcher=lambda _url: "", cache_path=cache, now=NOW)
            self.assertEqual(result["month"], "2026-11")
            self.assertEqual(result["value"], 3.37)
            self.assertTrue(result["stale"])
            self.assertFalse(result["static_fallback"])
            self.assertTrue(result["status_reason"])
            self.assertEqual(result["retrieved_at"], first["retrieved_at"])

    def test_older_response_cannot_roll_back_cache(self):
        with tempfile.TemporaryDirectory() as td:
            cache = Path(td) / "ps-cache.json"
            first = fetch_dqydj_ps(fetcher=lambda _url: page(), cache_path=cache, now=NOW)
            older = page(month="10-2026", price="7000", sales="$2,100.00", value="3.33")
            result = fetch_dqydj_ps(fetcher=lambda _url: older, cache_path=cache, now=NOW)
            self.assertEqual(result["month"], "2026-11")
            self.assertEqual(result["value"], first["value"])
            self.assertTrue(result["stale"])
            self.assertIn("早于", result["status_reason"])

    def test_no_cache_failure_returns_explicit_static_sample(self):
        with tempfile.TemporaryDirectory() as td:
            result = fetch_dqydj_ps(fetcher=lambda _url: None,
                                     cache_path=Path(td) / "absent.json", now=NOW)
            self.assertEqual((result["month"], result["price"], result["sales"], result["value"]),
                             ("2026-11", 7390.204, 2192.80, 3.37))
            self.assertTrue(result["static_fallback"])
            self.assertTrue(result["stale"])
            self.assertTrue(result["needs_manual_verification"])
            self.assertIsNone(result["retrieved_at"])
            self.assertIn("不会自动更新", result["status_reason"])
            self.assertFalse((Path(td) / "absent.json").exists())


if __name__ == "__main__":
    unittest.main()
