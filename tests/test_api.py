import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event

from backend import database as db, ml_adapter
from backend.main import app


class DemoTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        engine = create_engine(f"sqlite:///{Path(directory.name) / 'test.sqlite'}")
        event.listen(engine, 'connect', db.foreign_keys)
        self.addCleanup(engine.dispose)
        self.enterContext(patch.object(db, 'engine', engine))
        self.client = self.enterContext(TestClient(app))

    def post(self, path, **body):
        response = self.client.post('/api/' + path, json=body)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def get(self, path):
        response = self.client.get('/api/' + path)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def trigger(self, kind):
        return self.post('scenario/trigger', scenario=kind)

    def test_scenarios_and_profiles(self):
        self.assertEqual(len(self.get('users')), 100)
        self.assertEqual(len(self.get('users/EMP_042/profile')['history']), 30)
        normal, night, compromise, bulk, backup = [self.trigger(kind) for kind in
            ['normal', 'midnight', 'compromise', 'exfiltration', 'backup']]
        self.assertLess(normal['risk_score'], night['risk_score'])
        self.assertLess(night['risk_score'], compromise['risk_score'])
        self.assertGreaterEqual(bulk['risk_score'], 80)
        self.assertLess(backup['risk_score'], bulk['risk_score'])
        self.assertTrue(backup['approved_activity'])
        self.assertTrue(bulk['v2']['shap_log_odds'])
        self.assertTrue(any(edge['suspicious'] for edge in self.get('graph/EMP_042')['edges']))
        self.assertEqual(len(self.get('users/EMP_042/risk-history')), 5)

    def test_lifecycle(self):
        case = self.trigger('exfiltration')['incident_id']
        self.assertEqual(case, self.trigger('exfiltration')['incident_id'])
        path = f'incidents/{case}'
        self.post(path + '/notes', text='Synthetic review')
        response = self.client.patch('/api/' + path, json={'status':'Resolved'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.get(path)['notes'][0]['text'], 'Synthetic review')
        self.assertNotEqual(case, self.trigger('exfiltration')['incident_id'])
        self.assertTrue(self.post('scenario/start?speed=4')['running'])
        self.assertFalse(self.post('scenario/pause')['running'])
        self.post('scenario/reset')
        self.assertEqual(self.get('dashboard')['incidents'], [])

    def test_simulations(self):
        case = self.trigger('exfiltration')['incident_id']
        run = self.post('simulate', incident_id=case, rate=100, minutes=10, delay=2, security=100)
        outcomes = run['data']['outcomes']
        self.assertEqual(len(outcomes), 4)
        self.assertTrue(all(row['timeline'][:3] == [0,100,200] for row in outcomes))
        self.assertEqual(outcomes[0]['exposure'], 1000)
        self.assertEqual(outcomes[3]['exposure'], 200)
        alternative = self.post('simulate', incident_id=case, security=0, remaining_mb=50)
        self.assertNotEqual(alternative['data']['recommendation'], run['data']['recommendation'])
        self.assertEqual(alternative['data']['outcomes'][0]['exposure'], 50)
        path = f"simulations/{run['id']}"
        self.post(path + '/select', index=2)
        self.assertEqual(self.get(path)['selected'], outcomes[2]['name'])
        self.assertEqual(self.get(f'incidents/{case}')['decision'], outcomes[2]['name'])
        self.assertEqual(self.client.post('/api/' + path + '/select', json={'index':0}).status_code, 409)

    def test_validation_and_ingestion(self):
        data = ml_adapter.scenario('EMP_042', 'normal').model_dump(mode='json')
        result = self.post('analyze', **data)
        self.assertEqual(self.get('users/EMP_042/risk-history'), [])
        self.assertEqual(self.post('activities', **data)['risk_score'], result['risk_score'])
        self.assertEqual(self.client.post('/api/activities', json=data).status_code, 409)
        for change in [{'department':'Wrong'}, {'login_hour':24}, {'sensitive_files':10000}, {'timestamp':'2026-12-30'}]:
            self.assertEqual(self.client.post('/api/analyze', json=data | change).status_code, 422)
        self.assertEqual(self.client.get('/api/users/missing').status_code, 404)
