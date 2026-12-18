"""Single-controller replication for the lab's versioned test key only."""
from agent import Lab, probe


class ReplicatedLab(Lab):
    def __init__(self):
        self.primary = 0
        self.version = 0
        super().__init__()
        try:
            self.sync_all()
        except Exception:
            self.close()
            raise

    def sync_all(self):
        for i in range(len(self.names)):
            self.write(i, self.version)

    def write(self, i, version):
        if self.command(i, f'SET checkpoint v{version}') != 'OK':
            raise ConnectionError('Checkpoint write failed')

    def current(self, i):
        try:
            return self.command(i, 'GET checkpoint') == f'v{self.version}'
        except OSError:
            return False

    def workload(self):
        # Freeze the workload on a fault. Never overwrite unexplained drift.
        if any(self.faults) or not all(self.current(i) for i in range(3)):
            return
        try:
            next_version = self.version + 1
            self.write(self.primary, next_version)
            for i in range(3):
                if i != self.primary:
                    self.write(i, next_version)
            self.version = next_version
        except OSError:
            # A partial write will surface as drift or an unavailable worker.
            return

    def inject(self, i, fault):
        if fault == 'drift':
            if i == self.primary:
                raise ValueError('Choose a replica for this experiment')
            self.write(i, self.version - 1)
        super().inject(i, fault)

    def check(self, i, row):
        row['role'] = 'Primary' if self.primary == i else 'Replica'
        if row['status'] == 'Healthy' and not self.current(i):
            row['status'] = 'Drift'
        return row

    def plan(self, i, status):
        if status == 'Slow' and self.faults[i] == 'delay':
            return 'clear delay', None
        peers = [j for j in range(3) if j != i]
        if not all(probe(self, j)['status'] == 'Healthy' for j in peers):
            return 'blocked', None
        if status == 'Drift' and i != self.primary:
            return 'resync replica', self.primary
        worker = self.workers[i]
        if status != 'Probe failed' or (worker is not None and worker.poll() is None):
            return 'blocked', None
        if i == self.primary:
            return 'promote replica and rebuild', peers[0]
        return 'restart replica', self.primary

    def execute(self, i, plan):
        action, source = plan
        if action == 'blocked':
            raise ValueError('Recovery requires manual investigation')
        if action == 'clear delay':
            self.faults[i] = ''
            return
        checkpoint = self.command(source, 'GET checkpoint')
        if checkpoint != f'v{self.version}':
            raise ValueError('Source checkpoint changed')
        if action == 'promote replica and rebuild':
            self.primary = source
        if action != 'resync replica':
            self.stop(i)
            self.start(i)
        if self.command(i, 'SET checkpoint ' + checkpoint) != 'OK' or not self.current(i):
            raise ConnectionError('Replica verification failed')
        self.faults[i] = ''
