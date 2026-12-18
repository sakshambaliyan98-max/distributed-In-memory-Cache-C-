# SentinelAI

Run from the sentinel directory. Use Python 3.10+ and a C++17 g++ on PATH (MSYS2 UCRT64 on Windows). Use python3 on Linux if necessary.

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python build.py
    python -m unittest -v
    python app.py

On Linux activate with source .venv/bin/activate instead. Open http://127.0.0.1:8080 exactly. Use Ctrl+C to shut down. Keep this local development app on loopback.

## Exercise

Choose cache-02 and Stop worker. This terminates only a child owned by the lab. Compare the repeat probe and peer checks. Approve recovery and verify the new worker answers PING and STATS. Try the delay experiment to inject 180 ms of simulated latency at the command boundary.

Each worker is an independent process with the project's C++ CacheEngine and CommandHandler on standard input/output. A restart loses its contents and seeds the sentinel test key. A synthetic GET per healthy scan feeds the counters. Neither replication nor data recovery is implied.

## Monitor an existing cache

Run python app.py --live 6380 with the Windows cache running separately. Additional local cache ports can follow 6380. The bridge build is unnecessary in this mode. The TCP adapter sends only PING and STATS on fresh connections. All mutation routes reject live mode. Use an isolated environment for the original Winsock server, which listens on all interfaces.

## Investigation and limits

The monitor scans three seconds after the previous scan. A failed probe or PING of at least 100 ms triggers a repeat check. One incident is investigated at a time. With a local Ollama server and a model already installed, use python app.py --model YOUR_INSTALLED_TAG. The model receives probe evidence, selects diagnostic tools and summarizes observations. Each tool can run once in a bounded three-step loop. A repeat is mandatory. Invalid output or unavailable models fall back to deterministic rules. Model output never executes commands. Requests serialize behind monitoring, so slow local inference can delay updates. Only use the lab with the bundled worker, as pipe reads assume a responsive process.

Changes are confined to this directory. No changes to the original cache build or network protocol are required.

## Inspect a run

Open /reports to see the latest 100 SQLite events for the current mode (lab or live), including Unix timestamps, evidence and tool traces. Reports survive restarts. Approvals and injected faults are session-only. Treat events.sqlite3 as local diagnostic data and remove it when the app is stopped to clear history. There is no automatic retention limit.

Scrape /metrics from a local Prometheus process. Each series carries a node label. A failed probe sets sentinel_healthy to zero and unavailable readings are omitted. Counter resets are expected after restarts.

    scrape_configs:
      - job_name: sentinel
        static_configs:
          - targets: ['127.0.0.1:8080']
