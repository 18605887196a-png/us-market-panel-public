import unittest
from unittest.mock import patch

import run
from render import page


class PSIntegrationTests(unittest.TestCase):
    def collect_with_ps(self, result=None, failure=None):
        def cache(_name, fn):
            return fn(), '2026-12-07 21:23:54', False

        patches = [
            patch.object(run.utils, 'fetch_with_cache', side_effect=cache),
            patch.object(run.quotes, 'fetch_all_quotes', return_value=None),
            patch.object(run.history, 'update_all', return_value={}),
            patch.object(run.utils, 'load_history', return_value=[]),
            patch.object(run.breadth, 'fetch_breadth', return_value=None),
            patch.object(run.sentiment, 'fetch_cnn', return_value=None),
            patch.object(run.volatility, 'fetch_series', return_value=None),
            patch.object(run.valuation, 'fetch_all_valuation', return_value={
                'danjuan': {'pe': 22.82, 'date': '2026-12-04', 'percentile': 25.08},
                'wsj_asreported_pe': {'pe': 21.09, 'date': '2026-12-04', 'stale': False},
                'shiller': {'cape': 37.8},
            }),
            patch.object(run.macro, 'fetch_all_macro', return_value=None),
            patch.object(run.ps, 'fetch_dqydj_ps', side_effect=failure, return_value=result),
        ]
        with patch.object(run.utils, 'log'):
            for p in patches:
                p.start()
            try:
                return run.collect(update_hist=False)
            finally:
                for p in reversed(patches):
                    p.stop()

    def test_collection_and_render_keep_ps_and_other_valuations(self):
        ps = {'value': 3.37, 'month': '2026-11', 'price': 7390.204,
              'sales': 2192.8, 'source_updated_at': '2026-12-06',
              'stale': False, 'static_fallback': False,
              'checked_at': '2026-12-07 21:23:54', 'retrieved_at': '2026-12-07 21:23:54'}
        result = self.collect_with_ps(result=ps)
        html = page.render_page(result)
        for text in ('正式当前值：暂无', 'DQYDJ · 月度估算候选', '3.37×', '观察月 2026-11',
                     '普通 PE-TTM', '22.82×', 'As-reported PE-TTM', '21.09×', 'Shiller CAPE'):
            self.assertIn(text, html)

    def test_ps_exception_does_not_remove_pe_and_falls_back_statically(self):
        result = self.collect_with_ps(failure=RuntimeError('test source failure'))
        self.assertIsNone(result['ps_monthly'])
        html = page.render_page(result)
        for text in ('静态快照 · 非自动更新', '正式当前值：暂无', '22.82×', '21.09×', 'Shiller CAPE'):
            self.assertIn(text, html)


if __name__ == '__main__':
    unittest.main()
