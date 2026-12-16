import datetime as dt
import unittest
from unittest.mock import patch

from fetchers import volatility


NY = dt.timezone(dt.timedelta(hours=-5))
NOW_BEFORE_OPEN = dt.datetime(2026, 12, 15, 3, 5, tzinfo=NY)


def cboe_csv(rows):
    lines = ['DATE,OPEN,HIGH,LOW,CLOSE']
    lines.extend(f'{day},{close},{close},{close},{close}' for day, close in rows)
    return '\n'.join(lines) + '\n'


class VolatilityParserTests(unittest.TestCase):
    def test_parse_csv_keeps_all_finite_positive_close_observations(self):
        txt = '\ufeffDATE,OPEN,HIGH,LOW,CLOSE\n'
        txt += '12/14/2026,1,2,1,20.5\n'
        txt += 'bad-date,1,2,1,21\n'
        txt += '12/11/2026,1,2,1,NaN\n'
        txt += '12/10/2026,1,2,1,-1\n'
        txt += '12/11/2026,1,2,1,18.25\n'
        self.assertEqual(
            volatility._parse_csv(txt),
            [('2026-12-11', 18.25), ('2026-12-14', 20.5)],
        )

    def test_calculates_strict_percentile_and_excludes_today_and_future(self):
        txt = cboe_csv([
            ('12/10/2026', 10),
            ('12/11/2026', 20),
            ('12/14/2026', 20),  # current close ties an earlier value; comparison is strict
            ('12/15/2026', 999),  # current New York day is not yet a completed close
            ('12/16/2026', 1000),
        ])
        with patch.object(volatility.utils, 'http_get', return_value=txt):
            data = volatility.fetch_series(now=NOW_BEFORE_OPEN)

        vix = data['VIX']
        self.assertEqual(vix['close'], 20)
        self.assertEqual(vix['prev'], 20)
        self.assertEqual(vix['date'], '2026-12-14')
        self.assertEqual(vix['last_close_date'], '2026-12-14')
        self.assertEqual(vix['history'], [
            ('2026-12-10', 10.0), ('2026-12-11', 20.0), ('2026-12-14', 20.0),
        ])
        self.assertEqual(vix['sample_count'], 3)
        self.assertEqual(vix['strict_less_count'], 1)
        self.assertAlmostEqual(vix['strict_less_ratio'], 1 / 3)
        self.assertEqual(vix['percentile'], 33.3)
        self.assertEqual(vix['percentile_status'], 'ok')
        self.assertNotIn('status_note', data)

    def test_percentile_uses_full_history_while_history_remains_260_rows(self):
        day = dt.date(2026, 12, 14)
        dates = []
        while len(dates) < 300:
            if day.weekday() < 5:
                dates.append(day)
            day -= dt.timedelta(days=1)
        dates.reverse()
        rows = [(d.strftime('%m/%d/%Y'), float(index + 1))
                for index, d in enumerate(dates)]
        with patch.object(volatility.utils, 'http_get', return_value=cboe_csv(rows)):
            data = volatility.fetch_series(now=NOW_BEFORE_OPEN)

        vix = data['VIX']
        self.assertEqual(vix['sample_count'], 300)
        self.assertEqual(vix['strict_less_count'], 299)
        self.assertAlmostEqual(vix['strict_less_ratio'], 299 / 300)
        self.assertEqual(vix['percentile'], 99.7)
        self.assertEqual(len(vix['history']), 260)
        self.assertEqual(vix['history'][0][1], rows[-260:][0][1])
        self.assertEqual(vix['history'][0][0], dates[-260].isoformat())
        self.assertEqual(vix['last_close_date'], '2026-12-14')

    def test_missing_latest_complete_session_preserves_close_but_marks_failure(self):
        txt = cboe_csv([
            ('12/10/2026', 15),
            ('12/11/2026', 18),
            ('12/15/2026', 999),  # must not be used to fill missing 12/14 close
        ])
        with patch.object(volatility.utils, 'http_get', return_value=txt):
            data = volatility.fetch_series(now=NOW_BEFORE_OPEN)

        vix = data['VIX']
        self.assertEqual(vix['close'], 18)
        self.assertEqual(vix['date'], '2026-12-11')
        self.assertEqual(vix['last_close_date'], '2026-12-11')
        self.assertEqual(vix['history'], [('2026-12-10', 15.0), ('2026-12-11', 18.0)])
        self.assertEqual(vix['percentile_status'], 'failed')
        self.assertIsNone(vix['percentile'])
        self.assertIsNone(vix['sample_count'])
        self.assertIn('2026-12-14', vix['percentile_error'])
        self.assertIn('2026-12-14', data['status_note'])

    def test_expected_session_skips_weekend_and_common_market_holiday(self):
        monday_before_open = dt.datetime(2026, 12, 14, 8, 0, tzinfo=NY)
        self.assertEqual(volatility._latest_expected_close_date(monday_before_open), '2026-12-11')
        mlk_tuesday_before_open = dt.datetime(2027, 1, 19, 8, 0, tzinfo=NY)
        self.assertEqual(volatility._latest_expected_close_date(mlk_tuesday_before_open), '2027-01-15')


if __name__ == '__main__':
    unittest.main()
