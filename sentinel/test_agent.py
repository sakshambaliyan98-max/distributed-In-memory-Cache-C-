import socketserver, threading, unittest
from unittest.mock import patch
from app import Monitor,Lab,Live

class Tests(unittest.TestCase):
    def test_recovery(self):
        m=Monitor(Lab())
        self.addCleanup(m.cluster.close)
        for op in ['delay','outage']:
            m.change(dict(op=op,node=1))
            self.assertEqual(m.incident['node'],1)
            approval=dict(op='approve',node=1,id=m.incident['id'])
            with self.assertRaises(ValueError):
                m.change({**approval,'id':'expired'})
            m.change(approval)
            self.assertIsNone(m.incident)
            self.assertEqual(m.rows[1]['status'],'Healthy')
            with self.assertRaises(ValueError):
                m.change(approval)

    def test_live(self):
        commands=[]
        class Server(socketserver.StreamRequestHandler):
            def handle(self):
                cmd=self.rfile.readline()
                commands.append(cmd)
                self.wfile.write(b'PONG\r\n' if cmd==b'PING\r\n' else b'hits=5 misses=2 size=3\r\n')
        with socketserver.TCPServer(('127.0.0.1',0),Server) as s:
            threading.Thread(target=s.serve_forever,daemon=True).start()
            m=Monitor(Live([s.server_address[1]]))
            m.scan()
            s.shutdown()
            self.assertEqual(m.rows[0]['stats'],[5,2,3])
            self.assertEqual(commands,[b'PING\r\n',b'STATS\r\n'])
            with self.assertRaises(ValueError):
                m.change(dict(op='outage',node=0))

    @patch('agent.urlopen',side_effect=OSError)
    def test_offline(self,_):
        m=Monitor(Lab(),'mock')
        self.addCleanup(m.cluster.close)
        m.change(dict(op='outage',node=2))
        self.assertIn('Using rules',m.incident['trace'][0])

    @patch('agent.choose',side_effect=[('repeat',''),('finish','Probe failed twice')])
    def test_model(self,_):
        m=Monitor(Lab(),'mock')
        self.addCleanup(m.cluster.close)
        m.change(dict(op='outage',node=0))
        self.assertEqual(m.incident['summary'],'Probe failed twice')
        self.assertEqual(m.cluster.faults[0],'outage')
