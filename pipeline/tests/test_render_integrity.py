import unittest
from render import page


class MacroRenderingIntegrityTests(unittest.TestCase):
    def test_independent_dates_and_restricted_credit_values(self):
        data = {'h15': {'real_10y': 2.79, 'real_date': '2026-12-11',
                        'nominal_10y': 4.88, 'nominal_date': '2026-12-10'},
                'credit': {'HY_OAS': {'latest': 3.80, 'date': '2026-12-11'},
                           'IG_OAS': {'latest': 0.99, 'date': '2026-12-11'}}}
        html = page.render_macro(data)
        self.assertIn('2.79%', html)
        self.assertIn('2026-12-11', html)
        self.assertIn('4.88%', html)
        self.assertIn('2026-12-10', html)
        self.assertIn('series/BAMLH0A0HYM2', html)
        self.assertIn('series/BAMLC0A0CM', html)
        self.assertEqual(html.count('受来源许可限制，查看来源'), 2)
        self.assertNotIn('3.80%', html)
        self.assertNotIn('0.99%', html)
        self.assertNotIn('380bp', html)
        self.assertNotIn('99bp', html)

    def test_undated_interest_rate_is_not_published(self):
        html = page.render_macro({'h15': {'real_10y': 2.79}})
        self.assertNotIn('2.79%', html)
        self.assertIn('日期未核实', html)


class VolatilityRenderingIntegrityTests(unittest.TestCase):
    def test_matching_dates_and_full_history_percentile(self):
        html = page.render_volatility({
            'VIX': {'close': 24.61, 'prev': 23.25, 'date': '2026-12-14',
                    'percentile': 81.6, 'sample_count': 9337, 'percentile_status': 'ok'},
            'VIX3M': {'close': 25.06, 'prev': 24.22, 'date': '2026-12-14',
                      'percentile': 81.3, 'sample_count': 4336, 'percentile_status': 'ok'}})
        self.assertIn('81.6%', html)
        self.assertIn('9,337日', html)
        self.assertIn('0.982', html)
        self.assertIn('严格低于当前收盘', html)

    def test_mismatched_dates_do_not_create_term_structure(self):
        html = page.render_volatility({
            'VIX': {'close': 24.61, 'prev': 23.25, 'date': '2026-12-14'},
            'VIX3M': {'close': 25.06, 'prev': 24.22, 'date': '2026-12-11'}})
        self.assertNotIn('0.982', html)
        self.assertIn('暂无/待核实', html)


if __name__ == '__main__':
    unittest.main()
