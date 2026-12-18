import json
import re
import socket
import subprocess
import time
from urllib.request import Request, urlopen

from build import output


class Lab:
    live = False
    names = ['cache-01', 'cache-02', 'cache-03']

    def __init__(self):
        self.workers = [None] * len(self.names)
        self.faults = [''] * len(self.names)
        try:
            for i in range(len(self.names)):
                self.start(i)
        except Exception:
            self.close()
            raise

    def start(self, i):
        self.workers[i] = subprocess.Popen(
            [str(output)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            text=True, encoding='utf-8')
        if self.command(i, 'SET sentinel ready') != 'OK':
            raise ConnectionError('Could not seed lab cache')

    def stop(self, i):
        worker = self.workers[i]
        if worker is not None:
            if worker.poll() is None:
                worker.kill()
            worker.wait()
            worker.stdin.close()
            worker.stdout.close()
            self.workers[i] = None

    def close(self):
        for i in range(len(self.names)):
            self.stop(i)

    def inject(self, i, fault):
        if fault == 'outage':
            self.stop(i)
        self.faults[i] = fault

    def recover(self, i):
        if self.workers[i] is None or self.workers[i].poll() is not None:
            self.stop(i)
            self.start(i)
        self.faults[i] = ''

    def command(self, i, cmd):
        worker = self.workers[i]
        if worker is None or worker.poll() is not None:
            raise ConnectionError('Lab worker stopped')
        if self.faults[i] == 'delay':
            time.sleep(.18)
        worker.stdin.write(cmd + '\n')
        worker.stdin.flush()
        return worker.stdout.readline().strip()

    def workload(self):
        for i, fault in enumerate(self.faults):
            if not fault:
                try:
                    self.command(i, 'GET sentinel')
                except OSError:
                    pass  # The following probe records the failure.


class Live:
    live = True
    def __init__(self,ports):
        self.ports = ports
        self.names = [f'localhost:{p}' for p in ports]

    def command(self,i,cmd):
        if cmd not in ('PING','STATS'):
            raise ValueError('Read only')
        with socket.create_connection(('127.0.0.1',self.ports[i]),timeout=.6) as s:
            s.sendall((cmd+'\r\n').encode())
            with s.makefile('rb') as reader:
                return reader.readline(512).decode('ascii').strip()

def probe(cluster,i):
    data = dict(name=cluster.names[i],ms=None,stats=None)
    try:
        start = time.perf_counter()
        if cluster.command(i,'PING')!='PONG':
            raise ValueError('Invalid PONG')
        data['ms'] = round((time.perf_counter()-start)*1000,3)
        stats = re.fullmatch(r'hits=(\d+) misses=(\d+) size=(\d+)', cluster.command(i,'STATS'))
        if not stats:
            raise ValueError('Invalid STATS')
        data['stats'] = list(map(int,stats.groups()))
        data['status'] = 'Slow' if data['ms']>=100 else 'Healthy'
    except (ValueError,OSError) as e:
        data.update(status='Probe failed',error=str(e))
    if hasattr(cluster, "check"):
        return cluster.check(i, data)
    return data

def choose(model,evidence,options):
    prompt = ('Investigate a cache incident. Choose the next tool from options. '
              'repeat rechecks the target, peers compares nodes, finish gives a diagnosis. '
              'Respond in JSON with tool and a brief evidence-based summary. '
              'Do not infer an unobserved root cause. '+json.dumps(dict(options=options,evidence=evidence)))
    payload = dict(model=model,prompt=prompt,stream=False,format='json')
    req = Request('http://127.0.0.1:11434/api/generate',json.dumps(payload).encode(),
                  {'Content-Type':'application/json'})
    with urlopen(req,timeout=12) as response:
        answer = json.loads(json.load(response)['response'])
    if answer['tool'] not in options or not isinstance(answer['summary'],str):
        raise ValueError('Invalid tool response')
    return answer['tool'],answer['summary'][:450]

def investigate(cluster,i,rows,model=''):
    evidence = {'alert':rows[i]}
    trace = []
    tools = {'repeat':lambda:probe(cluster,i),
             'peers':lambda:[probe(cluster,j) for j in range(len(rows)) if j!=i]}
    summary = ''
    for _ in range(3):
        options = list(tools)
        if 'repeat' in evidence:
            options.append('finish')
        action = options[0]
        if model:
            try:
                action,note = choose(model,evidence,options)
                trace.append(f'{model} → {action}')
                if action=='finish':
                    summary = note
            except (OSError,ValueError,KeyError,TypeError,AttributeError):
                model = ''
                trace.append('Model unavailable or invalid output. Using rules.')
        if action=='finish':
            break
        result = tools.pop(action)()
        evidence[action] = result
        trace.append('Repeat probe → '+result['status'] if action=='repeat' else
                     'Peer check → '+(', '.join(r['status'] for r in result) or 'No peers'))
    status = evidence['repeat']['status']
    if not summary:
        summary = f"{rows[i]['name']} reported {rows[i]['status'].lower()}. Repeat probe returned {status.lower()}."
    return dict(summary=summary,trace=trace,evidence=evidence)
