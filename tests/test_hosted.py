import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from backend import database as db, hosted


class HostedTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ))
        os.environ.pop('INSIDER_AUTH_ENABLED', None)
        os.environ.pop('INSIDER_PASSWORD', None)
        self.enterContext(patch.object(hosted, 'ENV_FILE', Path(directory) / '.env'))
        engine = create_engine(f"sqlite:///{Path(directory) / 'demo.sqlite'}")
        self.addCleanup(engine.dispose)
        self.enterContext(patch.object(db, 'engine', engine))
        if not (hosted.DIST / 'index.html').exists():
            assets = Path(directory) / 'assets'
            assets.mkdir()
            (assets / 'entry.js').write_text('')
            (assets.parent / 'index.html').write_text('<title>InsiderLens</title>')
            self.enterContext(patch.object(hosted, 'DIST', assets.parent))
    def test_requires_password(self):
        with self.assertRaisesRegex(RuntimeError, 'INSIDER_PASSWORD'):
            hosted.create_app()
        os.environ['INSIDER_AUTH_ENABLED'] = 'invalid'
        with self.assertRaisesRegex(RuntimeError, 'INSIDER_AUTH_ENABLED'):
            hosted.create_app()

    def test_environment_overrides_file(self):
        password = secrets.token_hex(20)
        hosted.ENV_FILE.write_text(f'INSIDER_AUTH_ENABLED=true\nINSIDER_PASSWORD={password}\n')
        self.assertEqual(hosted.auth_password(), password)
        os.environ['INSIDER_PASSWORD'] = secrets.token_hex(20)
        self.assertEqual(hosted.auth_password(), os.environ['INSIDER_PASSWORD'])
        os.environ['INSIDER_AUTH_ENABLED'] = 'false'
        self.assertIsNone(hosted.auth_password())

    def test_public_demo(self):
        hosted.ENV_FILE.write_text('INSIDER_AUTH_ENABLED=false\n')
        headers = {'X-InsiderLens':'dashboard'}
        with TestClient(hosted.create_app()) as client:
            self.assertEqual(client.get('/').status_code, 200)
            self.assertTrue(client.get('/api/dashboard').json()['public_demo'])
            self.assertEqual(client.post('/api/scenario/reset', headers=headers).status_code, 403)
            with patch.object(hosted, 'PUBLIC_WRITES_PER_MINUTE', 2):
                response = client.post('/api/scenario/trigger', json={'scenario':'midnight'}, headers=headers)
                self.assertEqual(response.status_code, 200)
                limited = client.post('/api/scenario/pause', headers=headers)
                self.assertEqual(limited.status_code, 429)
                self.assertGreater(int(limited.headers['Retry-After']), 0)
                self.assertEqual(client.get('/api/dashboard/statistics').status_code, 200)
                with patch.object(hosted, 'monotonic', return_value=hosted.monotonic()+61):
                    self.assertEqual(client.post('/api/scenario/pause', headers=headers).status_code, 200)

    def test_dashboard_and_api(self):
        password = secrets.token_hex(20)
        os.environ.update(INSIDER_AUTH_ENABLED='true', INSIDER_PASSWORD=password)
        with TestClient(hosted.create_app()) as client:
            self.assertEqual(client.get('/api/health').json(), {'status':'ok'})
            asset = '/assets/' + next((hosted.DIST / 'assets').glob('*.js')).name
            for path in ('/', asset, '/api/dashboard', '/docs', '/openapi.json'):
                self.assertEqual(client.get(path).status_code, 401)
            credentials = ('analyst', password)
            self.assertIn('InsiderLens', client.get('/', auth=credentials).text)
            self.assertEqual(client.get(asset, auth=credentials).status_code, 200)
            self.assertEqual(client.get('/api/dashboard', auth=credentials).json()['statistics']['employees'], 100)
            url = '/api/scenario/trigger'
            payload = {'scenario':'exfiltration'}
            self.assertEqual(client.post(url, json=payload, auth=credentials).status_code, 403)
            response = client.post(url, json=payload, auth=credentials, headers={'X-InsiderLens':'dashboard'})
            self.assertIsNotNone(response.json()['incident_id'])
            response = client.post('/api/scenario/reset', auth=credentials, headers={'X-InsiderLens':'dashboard'})
            self.assertEqual(response.status_code, 200)
