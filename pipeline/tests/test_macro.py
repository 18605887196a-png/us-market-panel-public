import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

from fetchers import macro


H15_CROSS_YEAR = '''
<html><body><p>Release date: January 5, 2027</p><table>
<tr><th>2027<br>Jan<br>4</th><th>2026<br>Dec<br>31</th><th>2026<br>Dec<br>30</th></tr>
<tr><th>10-year</th><td>4.25</td><td>n.a.</td><td>4.20</td></tr>
<tr><th>Inflation indexed</th></tr>
<tr><th>10-year</th><td>n.a.</td><td>2.10</td><td>2.11</td></tr>
</table></body></html>
'''


class H15Tests(unittest.TestCase):
    def test_year_rollover_dates_and_different_latest_dates_are_not_combined(self):
        with patch.object(macro.utils, 'http_get', return_value=H15_CROSS_YEAR):
            result = macro.fetch_h15()
        self.assertEqual(result['trading_days'], [
            '2027-01-04', '2026-12-31', '2026-12-30'])
        self.assertEqual(result['nominal_10y'], 4.25)
        self.assertEqual(result['nominal_date'], '2027-01-04')
        self.assertEqual(result['real_10y'], 2.1)
        self.assertEqual(result['real_date'], '2026-12-31')
        self.assertNotIn('breakeven', result)
        self.assertEqual(result['date'], '2027-01-04')

    def test_missing_values_remain_missing_and_same_day_values_can_compute(self):
        markup = '''<table>
        <tr><th>2026<br>Dec<br>11</th><th>2026<br>Dec<br>10</th></tr>
        <tr><th>10-year</th><td>n.a.</td><td>4.20</td></tr>
        <tr><th>Inflation indexed</th></tr>
        <tr><th>10-year</th><td>.</td><td>2.10</td></tr>
        </table>'''
        with patch.object(macro.utils, 'http_get', return_value=markup):
            result = macro.fetch_h15()
        self.assertEqual(result['nominal_date'], '2026-12-10')
        self.assertEqual(result['real_date'], '2026-12-10')
        self.assertAlmostEqual(result['breakeven'], 2.1)

    def test_infers_year_rollover_when_year_is_written_once(self):
        markup = '''<table>
        <tr><th></th><th>2027<br>Jan<br>4</th><th>Dec<br>31</th></tr>
        <tr><th>10-year</th><td>4.25</td><td>4.20</td></tr>
        <tr><th>Inflation indexed</th></tr>
        <tr><th>10-year</th><td>2.10</td><td>2.11</td></tr>
        </table>'''
        with patch.object(macro.utils, 'http_get', return_value=markup):
            result = macro.fetch_h15()
        self.assertEqual(result['trading_days'], ['2027-01-04', '2026-12-31'])
        self.assertEqual(result['nominal_date'], '2027-01-04')
        self.assertEqual(result['real_date'], '2027-01-04')

    def test_no_valid_series_returns_none(self):
        markup = '''<table><tr><th>2026<br>Dec<br>11</th></tr>
        <tr><th>10-year</th><td>n.a.</td></tr>
        <tr><th>Inflation indexed</th></tr><tr><th>10-year</th><td>.</td></tr></table>'''
        with patch.object(macro.utils, 'http_get', return_value=markup):
            self.assertIsNone(macro.fetch_h15())


class FredCSVTests(unittest.TestCase):
    def test_date_and_observation_date_headers_and_missing_cells(self):
        csv_date = 'DATE,DFII10\n2026-12-10,.\n2026-12-11,2.79\n'
        result = macro.parse_fred_csv(csv_date, 'DFII10', now='2026-12-15')
        self.assertEqual(result['latest'], 2.79)
        self.assertEqual(result['date'], '2026-12-11')
        self.assertEqual(result['source'], 'FRED CSV')
        self.assertTrue(result['automatic_refresh'])

        csv_observation_date = ('observation_date,value\n2026-12-10,3.75\n'
                                '2026-12-11,.\n2026-12-12,3.80\n')
        result = macro.parse_fred_csv(csv_observation_date, 'BAMLH0A0HYM2', now='2026-12-15')
        self.assertEqual(result['latest'], 3.8)
        self.assertEqual(result['prev'], 3.75)
        self.assertTrue(result['private_use_only'])

    def test_rejects_invalid_future_and_empty_observations(self):
        self.assertIsNone(macro.parse_fred_csv('wrong,value\n2026-12-11,2.79\n', 'DFII10',
                                               now='2026-12-15'))
        self.assertIsNone(macro.parse_fred_csv(
            'observation_date,value\n2026-12-16,2.80\n2026-12-11,.\n', 'DFII10',
            now='2026-12-15'))

    def test_short_timeout_and_official_series_page_fallback(self):
        page = '''<script>const x = [{"date":"2026-12-11","value":"2.79"},
        {"date":"2026-12-10","value":"2.80"}];</script>'''
        with patch.object(macro.utils, 'http_get', side_effect=['', page]) as get:
            result = macro.fetch_fred_series('DFII10', now='2026-12-15')
        self.assertEqual(result['latest'], 2.79)
        self.assertEqual(result['date'], '2026-12-11')
        self.assertEqual(result['source'], 'FRED official series page')
        self.assertTrue(result['automatic_refresh'])
        self.assertEqual(get.call_args_list, [
            call('https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFII10', timeout=7, retries=0),
            call('https://fred.stlouisfed.org/series/DFII10', timeout=7, retries=0),
        ])


class FredSnapshotTests(unittest.TestCase):
    def test_local_page_evidence_fallback_records_capture_time_and_no_refresh(self):
        with tempfile.TemporaryDirectory() as tempdir:
            snapshot = Path(tempdir) / 'evidence.json'
            snapshot.write_text(json.dumps({
                'BAMLH0A0HYM2': {
                    'latest': 3.80,
                    'observation_date': '2026-12-11',
                    'retrieved_at': '2026-12-15T08:00:00Z',
                    'source_url': 'https://fred.stlouisfed.org/series/BAMLH0A0HYM2',
                }
            }), encoding='utf-8')
            with patch.object(macro.utils, 'http_get', side_effect=['', '']):
                result = macro.fetch_fred_series('BAMLH0A0HYM2', snapshot_path=snapshot,
                                                  now='2026-12-15T16:00:00+08:00')
        self.assertEqual(result['latest'], 3.8)
        self.assertEqual(result['date'], '2026-12-11')
        self.assertEqual(result['retrieved_at'], '2026-12-15T08:00:00Z')
        self.assertFalse(result['automatic_refresh'])
        self.assertTrue(result['snapshot_only'])
        self.assertTrue(result['stale'])
        self.assertTrue(result['private_use_only'])
        self.assertIn('not refreshed', result['refresh_status'])

    def test_snapshot_without_real_capture_time_or_with_future_data_is_rejected(self):
        with tempfile.TemporaryDirectory() as tempdir:
            snapshot = Path(tempdir) / 'evidence.json'
            for observation_date, retrieved_at in (
                    ('2026-12-16', '2026-12-15T08:00:00Z'),
                    ('2026-12-11', '2026-12-15')):
                snapshot.write_text(json.dumps({'DFII10': {
                    'latest': 2.79, 'observation_date': observation_date,
                    'retrieved_at': retrieved_at,
                    'source_url': 'https://fred.stlouisfed.org/series/DFII10',
                }}), encoding='utf-8')
                with patch.object(macro.utils, 'http_get', side_effect=['', '']):
                    result = macro.fetch_fred_series('DFII10', snapshot_path=snapshot,
                                                      now='2026-12-15T16:00:00+08:00')
                self.assertIsNone(result)


if __name__ == '__main__':
    unittest.main()
