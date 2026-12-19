# SentinelAI and Distributed In-Memory Cache

SentinelAI monitors C++17 cache workers, investigates failed probes and proposes recovery actions. The lab requires operator approval before it changes a worker. The optional live adapter is read-only.

## Run the demo

Use Python 3.10+ and g++ with C++17 support. On Windows, put MSYS2 UCRT64 on PATH. From the repository root, run these commands in a virtual environment.

```sh
cd sentinel
python -m pip install -r requirements.txt
python build.py
python -m unittest -v
python app.py
```

Open [the local dashboard](http://127.0.0.1:8080). Stop the primary, inspect the probe evidence, then approve recovery. Verify the new primary and download the incident history. Keep the dashboard on loopback.

See the [operator guide](sentinel/GUIDE.md) for Docker Compose, Grafana, optional LangGraph and Ollama tools, and monitoring an existing cache.

## Architecture

| Component | Responsibility |
| --- | --- |
| [Cache engine](src/cache/cacheEngine.cpp) | Key-value operations, capacity, eviction, TTL and statistics |
| [Protocol](src/protocol/CommandHandler.cpp) | Translates commands into cache operations |
| [Worker](sentinel/worker.cpp) | Runs the cache engine in a disposable child process |
| [Monitor](sentinel/app.py) | Scans nodes, checks approval freshness and verifies recovery |
| [Recovery](sentinel/replication.py) | Checks surviving replicas and repairs a versioned checkpoint |
| [Telemetry](sentinel/telemetry.py) | Writes incident evidence to SQLite and exports Prometheus metrics |

The lab replicates a single checkpoint key. Restarting a worker loses other keys. The live adapter sends only PING and STATS. The full TCP server uses Windows Winsock. On Windows with CMake and MinGW, build the standalone server separately from the repository root.

```sh
cmake -S . -B build -G "MinGW Makefiles"
cmake --build build
./build/bin/DistributedCache.exe
```

## Verification

From the sentinel directory, install graph-requirements.txt to include the optional graph test. Run `python benchmark.py --rounds 3` to exercise 12 lab scenarios. This checks recovery correctness and measures synchronous detection and repair times. Operator response time and model inference are excluded.
