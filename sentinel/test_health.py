import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import create_app, Monitor
from telemetry import Journal


class ReliabilityTests(unittest.TestCase):
    def test_failed_scan_retries_and_stale_health_expires(self):
        monitor = Monitor(None)
        with patch.object(monitor, 'scan', side_effect=[OSError('offline'), None]) as scan:
            with self.assertLogs(level='ERROR'):
                monitor.poll()
            monitor.poll()
            self.assertEqual(scan.call_count, 2)
        self.assertFalse(monitor.health()['ready'])
        monitor.last_success = 100
        with patch('app.time.monotonic', return_value=130):
            self.assertFalse(monitor.health()['ready'])

    def test_stale_http_status_and_recovery(self):
        with TemporaryDirectory() as folder, TestClient(create_app(database=Path(folder)/'db')) as client:
            self.assertEqual(client.get('/health').status_code, 200)
            with patch.object(Monitor, 'health', return_value=dict(ready=False, scan_age_seconds=31)):
                self.assertEqual(client.get('/health').status_code, 503)
            self.assertEqual(client.get('/health').status_code, 200)

    def test_export_pages_and_isolates_modes(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/'db'
            journal = Journal(path, 101)
            journal.write('live', 'private', None)
            for i in range(104):
                journal.write('lab', str(i), dict(node=i))
            with TestClient(create_app(database=path)) as client:
                self.assertEqual(len(client.get('/reports').json()), 100)
                response = client.get('/reports/export')
                rows = [json.loads(line) for line in response.text.splitlines()]
                self.assertEqual([r['incident']['node'] for r in rows], list(range(103, 2, -1)))
            self.assertEqual(journal.latest('live')[0]['event'], 'private')
            with self.assertRaises(ValueError):
                Journal(path, 0)
