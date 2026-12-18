import unittest
from importlib.util import find_spec
from app import Monitor
from replication import ReplicatedLab


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.lab = ReplicatedLab()
        self.addCleanup(self.lab.close)
        self.monitor = Monitor(self.lab)
        self.monitor.scan()

    def inject(self, op, node):
        self.monitor.change(dict(op=op, node=node))
        inc = self.monitor.incident
        return dict(op='approve', node=node, id=inc['id'])

    def test_primary_loss(self):
        approval = self.inject('outage', 0)
        self.assertEqual(self.monitor.incident['plan'], ('promote replica and rebuild', 1))
        self.assertEqual(self.lab.primary, 0)
        self.monitor.change(approval)
        self.assertEqual(self.lab.primary, 1)
        self.assertTrue(all(self.lab.current(i) for i in range(3)))
        self.assertIsNone(self.monitor.incident)

    def test_stale_peer_invalidates_approval(self):
        approval = self.inject('outage', 0)
        self.lab.write(1, 0)
        with self.assertRaises(ValueError):
            self.monitor.change(approval)
        self.assertEqual(self.lab.primary, 0)
        self.assertEqual(self.monitor.incident['plan'][0], 'blocked')
        self.assertIsNone(self.lab.workers[0])

    def test_resync_without_restart(self):
        worker = self.lab.workers[2]
        approval = self.inject('drift', 2)
        self.assertEqual(self.monitor.incident['status'], 'Drift')
        self.monitor.change(approval)
        self.assertIs(self.lab.workers[2], worker)
        self.assertTrue(self.lab.current(2))

    def test_drift_on_primary_rejected(self):
        with self.assertRaises(ValueError):
            self.inject('drift', 0)
        self.assertTrue(self.lab.current(0))

    def test_second_outage_blocks_promotion(self):
        approval = self.inject('outage', 0)
        self.lab.stop(2)
        with self.assertRaises(ValueError):
            self.monitor.change(approval)
        self.assertEqual(self.lab.primary, 0)

    @unittest.skipUnless(find_spec('langgraph'), 'Optional LangGraph unavailable')
    def test_graph(self):
        self.monitor.graph = True
        self.monitor.change(self.inject('outage', 0))
        self.assertEqual(self.lab.primary, 1)
