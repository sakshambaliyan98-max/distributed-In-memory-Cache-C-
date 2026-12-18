from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from fastapi.testclient import TestClient
from app import create_app


class DashboardTests(unittest.TestCase):
    def test_actions(self):
        with TemporaryDirectory() as folder, TestClient(create_app(database=Path(folder)/"test.sqlite")) as client:
            self.assertIn('SentinelAI', client.get('/').text)
            for op in ['outage','delay']:
                data = dict(op=op,node=1)
                client.headers['origin'] = 'https://invalid.example'
                self.assertEqual(client.post('/action',json=data).status_code,403)
                client.headers['origin'] = 'http://127.0.0.1:8080'
                inc = client.post('/action',json=data).json()['incident']
                self.assertEqual(inc['status'],'Slow' if op=='delay' else 'Probe failed')
                approval = dict(op='approve',node=1,id=inc['id'])
                self.assertIsNone(client.post('/action',json=approval).json()['incident'])
                self.assertEqual(client.post('/action',json=approval).status_code,409)
                self.assertEqual(client.get('/state').json()['rows'][1]['status'],'Healthy')

    def test_telemetry(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/'events.sqlite'
            with TestClient(create_app(database=path)) as client:
                client.headers['origin'] = 'http://127.0.0.1:8080'
                inc = client.post('/action',json=dict(op='outage',node=0)).json()['incident']
                body = client.get('/metrics').text
                self.assertIn('sentinel_healthy{node="cache-01"} 0', body)
                self.assertNotIn('sentinel_keys{node="cache-01"}', body)
                client.post('/action',json=dict(op='approve',node=0,id=inc['id']))
                self.assertIn('sentinel_healthy{node="cache-01"} 1', client.get('/metrics').text)
            with TestClient(create_app(database=path)) as client:
                reports = client.get('/reports').json()
                self.assertIn('recovered', reports[0]['event'])
                self.assertEqual(reports[0]['incident']['id'],inc['id'])
                self.assertIsNone(client.get('/state').json()['incident'])

    def test_primary_and_drift_metrics(self):
        with TemporaryDirectory() as folder, TestClient(create_app(database=Path(folder)/"test.sqlite")) as client:
            client.headers['origin'] = 'http://127.0.0.1:8080'
            for op, metric in [('outage','primary'), ('drift','drift')]:
                inc = client.post('/action', json=dict(op=op,node=0)).json()['incident']
                active = client.get('/metrics').text
                self.assertIn(f'sentinel_{metric}{{node="cache-01"}} 1', active)
                result = client.post('/action', json=dict(op='approve',node=0,id=inc['id']))
                self.assertIsNone(result.json()['incident'])
                recovered = client.get('/metrics').text
                self.assertIn(f'sentinel_{metric}{{node="cache-01"}} 0', recovered)
                self.assertIn('sentinel_primary{node="cache-02"} 1', recovered)
