"""Run real local workers. Time includes all probes and synchronous verification."""
import argparse
import json
import statistics
import time
from app import Monitor, ReplicatedLab


def run(rounds):
    samples = []
    for _ in range(rounds):
        lab = ReplicatedLab()
        try:
            monitor = Monitor(lab)
            monitor.scan()
            for fault, node in [('outage', 0), ('outage', 2), ('drift', 0), ('delay', 1)]:
                start = time.perf_counter()
                monitor.change(dict(op=fault, node=node))
                alert = time.perf_counter()
                incident = monitor.incident
                if not incident or incident['node'] != node:
                    raise RuntimeError('Missed or misattributed incident')
                monitor.change(dict(op='approve', node=node, id=incident['id']))
                end = time.perf_counter()
                if monitor.incident or lab.primary != 1 or not all(lab.current(i) for i in range(3)):
                    raise RuntimeError('Verification failed')
                samples.append(dict(action=incident['plan'][0],
                                    detection_ms=round((alert-start)*1000, 2),
                                    recovery_ms=round((end-alert)*1000, 2)))
        finally:
            lab.close()
    return dict(verified=len(samples), samples=samples,
                median_recovery_ms=statistics.median(s['recovery_ms'] for s in samples))


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--rounds', type=int, default=3)
    args = cli.parse_args()
    if args.rounds < 1:
        cli.error('Use at least one round')
    print(json.dumps(run(args.rounds), indent=2))
