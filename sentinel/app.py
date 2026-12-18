import argparse, time, threading, uuid
from telemetry import Journal, metrics
from fastapi.responses import PlainTextResponse
from pathlib import Path
from agent import Lab, Live, probe
from replication import ReplicatedLab
from workflow import investigate_and_plan, plan_for

class Monitor:
    def __init__(self,cluster,model='',log=None,graph=False):
        self.graph = graph
        self.cluster,self.model,self.log = cluster,model,log
        self.incident = None
        self.history = []
        self.rows = []
        self.lock = threading.Lock()

    def record(self,event):
        entry = dict(at=time.strftime('%H:%M:%S'),event=event)
        self.history = [entry]+self.history[:19]
        if self.log:
            self.log.write(self.mode, event, self.incident)

    @property
    def mode(self):
        return 'live' if self.cluster.live else 'lab'

    def scan(self):
        c = self.cluster
        if not c.live:
            c.workload()
        self.rows = [probe(c,i) for i in range(len(c.names))]
        if self.incident:
            i = self.incident['node']
            if self.rows[i]['status']=='Healthy':
                self.record(c.names[i]+' recovered · probe passed')
                self.incident = None
            elif (self.incident['status']!=self.rows[i]['status'] or
                  self.incident['plan'] != plan_for(c, i, self.rows[i]['status'])):
                self.record('Symptoms changed · previous proposal expired')
                self.incident = None
        if not self.incident:
            for i,r in enumerate(self.rows):
                if r['status']=='Healthy':
                    continue
                report = investigate_and_plan(c,i,self.rows,self.model,self.graph)
                if report['evidence']['repeat']['status']!=r['status']:
                    self.record(r['name']+' · inconsistent probes, retrying next scan')
                    continue
                self.incident = dict(id=uuid.uuid4().hex,node=i,status=r['status'],**report)
                self.record(r['name']+' · '+r['status'])
                break

    def change(self,payload):
        c = self.cluster
        if c.live:
            raise ValueError('Live monitoring is read only')
        op = payload.get('op')
        i = payload.get('node')
        if type(i)!=int or not 0<=i<len(c.names):
            raise ValueError('Invalid node')
        if op in ('delay','outage','drift') and not self.incident and not any(c.faults):
            c.inject(i,op)
            self.record(c.names[i]+' · injected '+op)
        elif op=='approve' and self.incident and i==self.incident['node'] and payload.get('id')==self.incident['id']:
            if probe(c,i)['status']!=self.incident['status']:
                raise ValueError('Symptoms changed. Refresh the dashboard.')
            plan = plan_for(c, i, self.incident['status'])
            if plan != self.incident['plan'] or plan[0] == 'blocked':
                self.incident = None
                self.scan()
                raise ValueError('Plan expired. Review the latest evidence.')
            self.record(c.names[i]+' · approved '+plan[0])
            try:
                if hasattr(c, 'execute'):
                    c.execute(i, plan)
                else:
                    c.recover(i)
            except OSError as exc:
                self.record('Recovery failed: '+str(exc))
                self.incident = None
                self.scan()
                raise ValueError('Recovery failed. Inspect the new probes.') from exc
        else:
            raise ValueError('Invalid or expired action')
        self.scan()
        if op=='approve' and self.rows[i]['status']!='Healthy':
            if self.incident:
                self.incident['id'] = uuid.uuid4().hex
            self.record('Verification failed · manual investigation required')

    def state(self):
        return dict(rows=self.rows,incident=self.incident,history=self.history,
                    live=self.cluster.live,model=self.model or 'Rules')

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse
import uvicorn


def create_app(ports=None, model='', database=None, graph=False):
    @asynccontextmanager
    async def lifespan(api):
        nonlocal monitor
        journal = Journal(database or Path(__file__).with_name("events.sqlite3"))
        cluster = Live(ports) if ports else ReplicatedLab()
        monitor = Monitor(cluster, model, journal, graph)
        done = threading.Event()

        def watch():
            while not done.wait(3):
                with monitor.lock:
                    monitor.scan()

        watcher = threading.Thread(target=watch, daemon=True)
        try:
            monitor.scan()
            watcher.start()
            yield
        finally:
            done.set()
            if watcher.is_alive():
                watcher.join()
            if not cluster.live:
                cluster.close()

    monitor = None
    api = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)

    @api.get('/')
    def dashboard():
        return FileResponse(Path(__file__).with_name('index.html'),
                            headers={'X-Frame-Options':'DENY'})

    @api.get('/reports')
    def reports():
        return monitor.log.latest(monitor.mode)

    @api.get('/metrics')
    def export_metrics():
        with monitor.lock:
            return PlainTextResponse(metrics(monitor.rows), media_type='text/plain; version=0.0.4')

    @api.get('/state')
    def state():
        with monitor.lock:
            return monitor.state()

    @api.post('/action')
    def action(request: Request, payload: dict):
        if request.headers.get('origin') != 'http://127.0.0.1:8080':
            raise HTTPException(403, 'Open the local dashboard')
        with monitor.lock:
            try:
                monitor.change(payload)
            except ValueError as exc:
                raise HTTPException(409, str(exc)) from exc
            return monitor.state()

    return api


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--live',type=int,nargs='+',metavar='PORT')
    parser.add_argument('--model',default='')
    parser.add_argument('--graph', action='store_true')
    args = parser.parse_args()
    if args.graph:
        from langgraph.graph import StateGraph
    if args.live and any(p<1 or p>65535 or p==8080 for p in args.live):
        parser.error('Choose valid cache ports other than 8080')
    uvicorn.run(create_app(args.live,args.model,graph=args.graph), host='127.0.0.1', port=8080)
