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
    def test_requires_password(self):
        with patch.dict(os.environ, INSIDER_PASSWORD=''):
            with self.assertRaisesRegex(RuntimeError, 'INSIDER_PASSWORD'):
                hosted.create_app()

    def test_dashboard_and_api(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        engine = create_engine(f"sqlite:///{Path(directory) / 'demo.sqlite'}")
        self.addCleanup(engine.dispose)
        self.enterContext(patch.object(db, 'engine', engine))
        password = secrets.token_hex(20)
        self.enterContext(patch.dict(os.environ, INSIDER_PASSWORD=password))
        if not (hosted.DIST / 'index.html').exists():
            assets = Path(directory) / 'assets'
            assets.mkdir()
            (assets / 'entry.js').write_text('')
            (assets.parent / 'index.html').write_text('<title>InsiderLens</title>')
            self.enterContext(patch.object(hosted, 'DIST', assets.parent))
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
