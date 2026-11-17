"""Cold-start recovery tests, without real requests or waiting."""
import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

import warm_demos as warm


class StartupRecovery(unittest.TestCase):
    def run_check(self, responses):
        clock = [0.0]
        timeouts = []
        opener = MagicMock()
        outcomes = iter(responses)

        def open_response(request, timeout):
            timeouts.append(timeout)
            outcome = next(outcomes)
            if isinstance(outcome, TimeoutError):
                clock[0] += timeout
                raise outcome
            if isinstance(outcome, Exception):
                raise outcome
            response = MagicMock()
            response.__enter__.return_value.status = outcome
            response.__enter__.return_value.read.return_value = b'<html>'
            return response

        opener.open.side_effect = open_response
        with patch.object(warm.time, 'monotonic', side_effect=lambda: clock[0]), \
             patch.object(warm.time, 'sleep', side_effect=lambda seconds: clock.__setitem__(0, clock[0] + seconds)), \
             patch.object(warm.urllib.request, 'build_opener', return_value=opener):
            result = warm.azure_check(warm.load_demos()['azure'][0])
        return result, timeouts

    def test_slow_cold_start_succeeds_after_original_window(self):
        result, timeouts = self.run_check([TimeoutError('cold'), TimeoutError('cold'), 200])
        self.assertTrue(result['ok'])
        self.assertEqual(result['attempts'], 3)
        self.assertEqual(result['seconds'], 225)
        self.assertEqual(timeouts, [90, 90, 90])

    def test_persistent_timeout_is_bounded_and_remains_a_failure(self):
        result, timeouts = self.run_check([TimeoutError('offline')] * 4)
        self.assertFalse(result['ok'])
        self.assertEqual(result['attempts'], 4)
        self.assertEqual(result['seconds'], warm.AZURE_STARTUP_BUDGET)
        self.assertEqual(timeouts, [90, 90, 90, 60])

    def test_transient_service_unavailable_is_retried(self):
        result, _ = self.run_check([HTTPError('url', 503, 'Starting', {}, None), 200])
        self.assertTrue(result['ok'])
        self.assertEqual(result['attempts'], 2)

    def test_permanent_http_error_and_blocked_redirect_are_not_retried(self):
        for error in [HTTPError('url', 404, 'Missing', {}, None), ValueError('Blocked destination')]:
            with self.subTest(error=error):
                result, timeouts = self.run_check([error])
                self.assertFalse(result['ok'])
                self.assertEqual(result['attempts'], 1)
                self.assertEqual(len(timeouts), 1)

    def test_report_names_failed_demo_and_preserves_successes(self):
        results = [
            {'name':'Working', 'url':'https://example.invalid/', 'ok':True, 'detail':'HTTP 200', 'seconds':1, 'attempts':1},
            {'name':'Slow demo', 'url':'https://example.invalid/', 'ok':False, 'detail':'timed out', 'seconds':420, 'attempts':4},
        ]
        with tempfile.TemporaryDirectory() as folder:
            summary = Path(folder) / 'summary.md'
            with patch.dict(os.environ, {'GITHUB_ACTIONS':'true', 'GITHUB_STEP_SUMMARY':str(summary)}), \
                 contextlib.redirect_stdout(io.StringIO()) as output:
                warm.report('azure', results)
            self.assertIn('1/2 demos reachable', output.getvalue())
            self.assertIn('::error title=Demo did not respond::Slow demo:', output.getvalue())
            self.assertIn('| Reachable |', summary.read_text())
            self.assertIn('| Needs attention |', summary.read_text())


if __name__ == '__main__':
    unittest.main()
