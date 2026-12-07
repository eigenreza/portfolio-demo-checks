import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.request import Request

import warm_demos as warm


class CostSafeguards(unittest.TestCase):
    def test_workflows_use_only_guarded_public_standard_runners(self):
        workflows = list((warm.ROOT / '.github' / 'workflows').glob('*.yml'))
        self.assertEqual({path.name for path in workflows}, {'azure.yml', 'streamlit.yml'})
        for path in workflows:
            text = path.read_text(encoding='utf-8')
            with self.subTest(workflow=path.name):
                self.assertEqual(text.count('runs-on:'), 1)
                self.assertIn('runs-on: ubuntu-24.04', text)
                self.assertIn("github.repository == 'eigenreza/portfolio-demo-checks'", text)
                self.assertIn("github.event.repository.private == false", text)
                self.assertIn("github.event.repository.visibility == 'public'", text)
                self.assertIn('permissions:\n  contents: read', text)
                for prohibited in ('upload-artifact@', 'actions/cache@', 'secrets.', 'self-hosted', 'azure/login@'):
                    self.assertNotIn(prohibited, text)

    def test_only_reviewed_free_deployments(self):
        inventory = warm.load_demos()
        self.assertEqual(len(inventory['azure']), 14)
        self.assertEqual(len(inventory['streamlit']), 5)
        for group in inventory.values():
            for app in group:
                self.assertNotIn('azurecontainerapps.io', app['url'])
                self.assertNotIn('financial-risk-assistant', app['url'])

    def test_url_boundary_blocks_paid_hosts_and_application_actions(self):
        allowed = {'lakselus-risiko.azurewebsites.net'}
        forbidden = [
            'https://financial-risk-assistant.salmonsmoke-c7ee3b6a.westeurope.azurecontainerapps.io/',
            'https://coastcast-vestland-eigenreza.victoriouswater-20593983.norwayeast.azurecontainerapps.io/',
            'https://lakselus-risiko.azurewebsites.net.evil.example/',
            'https://lakselus-risiko.azurewebsites.net/api/generate',
            'https://lakselus-risiko.azurewebsites.net/?run=true',
            'https://lakselus-risiko.azurewebsites.net/#run',
            'http://lakselus-risiko.azurewebsites.net/',
            'https://user:pass@lakselus-risiko.azurewebsites.net/',
            'https://lakselus-risiko.azurewebsites.net:8080/',
        ]
        for url in forbidden:
            with self.subTest(url=url), self.assertRaises(ValueError):
                warm.validate_url(url, allowed)

    def test_new_backends_allow_only_health(self):
        for host in warm.HEALTH_ONLY_HOSTS:
            self.assertEqual(warm.validate_url(f'https://{host}/health', warm.AZURE_HOSTS), host)
            for path in ('/', '/ask', '/assistant', '/audit', '/score', '/health?run=true'):
                with self.subTest(host=host, path=path), self.assertRaises(ValueError):
                    warm.validate_url(f'https://{host}{path}', warm.AZURE_HOSTS)

    def test_http_redirect_cannot_reach_paid_deployment(self):
        redirect = warm.SameHostRedirects()
        request = Request('https://lakselus-risiko.azurewebsites.net/')
        with self.assertRaises(ValueError):
            redirect.redirect_request(request, None, 302, 'Found', {},
                                      'https://paid.example.azurecontainerapps.io/')

    def test_private_missing_or_copied_repository_stops_before_requests(self):
        cases = [
            {},
            {'repository': {'full_name': warm.EXPECTED_REPOSITORY, 'private': True}},
            {'repository': {'full_name': warm.EXPECTED_REPOSITORY}},
            {'repository': {'full_name': 'someone/other', 'private': False}},
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'event.json'
            with patch.dict(os.environ, {'GITHUB_ACTIONS': 'true', 'GITHUB_EVENT_PATH': str(path)}):
                for event in cases:
                    path.write_text(json.dumps(event), encoding='utf-8')
                    with self.subTest(event=event), self.assertRaises(ValueError):
                        warm.check_public_repository()
                path.write_text(json.dumps({'repository': {
                    'full_name': warm.EXPECTED_REPOSITORY, 'private': False,
                }}), encoding='utf-8')
                warm.check_public_repository()

    def test_browser_blocks_unreviewed_and_paid_destinations(self):
        host = next(iter(warm.STREAMLIT_HOSTS))
        for blocked in ['api.openai.com', 'unknown.example', 'paid.azurecontainerapps.io',
                        'lakselus-risiko.azurewebsites.net', 'streamlit.io.evil.example']:
            self.assertFalse(warm.browser_host_allowed(blocked, host))
        self.assertTrue(warm.browser_host_allowed(host, host))
        self.assertTrue(warm.browser_host_allowed('share.streamlit.io', host))


if __name__ == '__main__':
    unittest.main()
