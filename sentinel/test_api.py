import unittest
from fastapi.testclient import TestClient
from app import create_app


class DashboardTests(unittest.TestCase):
    def test_actions(self):
        with TestClient(create_app()) as client:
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
