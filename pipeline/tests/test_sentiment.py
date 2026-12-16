import datetime
import unittest
from unittest.mock import patch

from fetchers.sentiment import component_close_status, fetch_cnn
from render.page import render_sentiment


class CNNComponentCloseTests(unittest.TestCase):
    def test_winter_dst_boundary_and_beijing_045959(self):
        before = '2026-12-15T20:59:59Z'  # 15:59:59 EST = 次日04:59:59北京时间
        at_close = '2026-12-15T21:00:00Z'  # 16:00:00 EST
        self.assertEqual(component_close_status(before),
                         (False, '来源快照早于当日16:00美东正式收盘'))
        self.assertEqual(component_close_status(at_close), (True, ''))
        beijing = datetime.datetime.fromisoformat(before.replace('Z', '+00:00')).astimezone(
            datetime.timezone(datetime.timedelta(hours=8)))
        self.assertEqual(beijing.strftime('%Y-%m-%d %H:%M:%S'), '2026-12-16 04:59:59')

    def test_summer_dst_boundary_uses_edt_offset(self):
        before = '2026-07-10T19:59:59Z'  # 15:59:59 EDT = 次日03:59:59北京时间
        at_close = '2026-07-10T20:00:00Z'  # 16:00:00 EDT
        self.assertFalse(component_close_status(before)[0])
        self.assertEqual(component_close_status(at_close), (True, ''))
        beijing = datetime.datetime.fromisoformat(before.replace('Z', '+00:00')).astimezone(
            datetime.timezone(datetime.timedelta(hours=8)))
        self.assertEqual(beijing.strftime('%Y-%m-%d %H:%M:%S'), '2026-07-11 03:59:59')

    def test_early_close_uses_1300_not_1600(self):
        # 2026-11-27 是感恩节后的提前收盘日；13:00 EST = 18:00Z。
        before = '2026-11-27T17:59:59Z'
        at_close = '2026-11-27T18:00:00Z'
        self.assertEqual(component_close_status(before),
                         (False, '来源快照早于当日13:00美东正式收盘（提前收盘日）'))
        self.assertEqual(component_close_status(at_close), (True, ''))

    def test_weekend_and_exchange_holiday_never_count_as_close(self):
        self.assertFalse(component_close_status('2026-12-19T22:00:00Z')[0])
        self.assertIn('周末', component_close_status('2026-12-19T22:00:00Z')[1])
        self.assertFalse(component_close_status('2026-12-25T22:00:00Z')[0])
        self.assertIn('休市日', component_close_status('2026-12-25T22:00:00Z')[1])

    def test_missing_invalid_or_timezone_naive_timestamp_fails_closed(self):
        for stamp in (None, '', 'not-a-time', '2026-12-15T16:00:00', '2026-12-15'):
            with self.subTest(stamp=stamp):
                complete, reason = component_close_status(stamp)
                self.assertFalse(complete)
                self.assertIn('时区未知', reason)

    def test_millisecond_unix_timestamp_is_supported(self):
        stamp = 1797368400000  # 2026-12-15 16:00 EST
        self.assertEqual(component_close_status(stamp), (True, ''))

    def test_fetch_marks_component_using_original_api_timestamp(self):
        payload = {
            'fear_and_greed': {'score': 30, 'rating': 'fear',
                               'timestamp': '2026-12-15T21:01:00Z'},
            'market_momentum_sp500': {
                'score': 44.4, 'rating': 'neutral', 'timestamp': '2026-12-15T20:59:59Z'},
            'stock_price_strength': {
                'score': 55, 'rating': 'greed', 'timestamp': '2026-12-15T21:00:00Z'},
            'stock_price_breadth': {'score': 50, 'rating': 'neutral'},
        }
        with patch('fetchers.sentiment.utils.http_get_json', return_value=payload):
            result = fetch_cnn()
        items = {item['key']: item for item in result['components']}
        self.assertFalse(items['market_momentum_sp500']['is_complete_close'])
        self.assertTrue(items['stock_price_strength']['is_complete_close'])
        self.assertFalse(items['stock_price_breadth']['is_complete_close'])
        self.assertEqual(items['market_momentum_sp500']['timestamp'],
                         '2026-12-15T20:59:59Z')


class CNNSentimentRenderingTests(unittest.TestCase):
    def test_preclose_score_is_hidden_and_source_time_explained(self):
        cnn = {
            'score': 23.9, 'rating': 'extreme fear',
            'timestamp': '2026-12-15T20:59:59Z',
            'components': [{
                'label': '市场动量', 'score': 1.4, 'rating': 'extreme fear',
                'timestamp': '2026-12-15T20:59:59Z',
            }],
        }
        rendered = render_sentiment(cnn)
        self.assertIn('暂无', rendered)
        self.assertIn('待核实：来源快照早于当日16:00美东正式收盘', rendered)
        self.assertIn('2026-12-16 04:59:59（北京时间）', rendered)
        self.assertNotIn('>1.4<', rendered)
        self.assertIn('总指数数据时间：2026-12-16 04:59:59（北京时间）', rendered)
        self.assertNotIn('交易日 2026-', rendered)

    def test_after_close_score_is_shown_but_unknown_zone_is_pending(self):
        cnn = {
            'score': 35, 'rating': 'fear', 'timestamp': '2026-12-15T21:00:00Z',
            'components': [
                {'label': '完整', 'score': 60.5, 'rating': 'greed',
                 'timestamp': '2026-12-15T21:00:00Z'},
                {'label': '缺时区', 'score': 49.5, 'rating': 'neutral',
                 'timestamp': '2026-12-15T16:00:00'},
            ],
        }
        rendered = render_sentiment(cnn)
        self.assertIn('60.5', rendered)
        self.assertIn('待核实：来源时间缺失、格式无法识别或时区未知', rendered)
        self.assertIn('2026-12-15T16:00:00（来源时区未知）', rendered)


if __name__ == '__main__':
    unittest.main()
