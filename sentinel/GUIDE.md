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

1. Stop cache-01, the initial primary. Review the proposed replacement and approve. The controller promotes a replica only if the old process has exited and both surviving workers answer healthy probes with the expected checkpoint. It rechecks the plan immediately before execution.
2. Select a replica, inject Stale replica and approve resynchronisation. The process stays up while the checkpoint is repaired. Primary drift, a second failed node or inconsistent peers block automatic changes. If the lab cannot converge, restart the app to discard lab state.
3. Inject 180 ms delay to exercise degraded performance. Approve removal, then use Load reports to review the captured evidence. Failed and slow probes trigger investigation even without an injected fault.

### What is replicated

Three child processes run the original CacheEngine through private pipes. A single Python controller writes a versioned checkpoint key to the primary and then both replicas during healthy scans. It pauses writes during faults. On restart the worker seeds its test key and restores only the checkpoint from a verified peer. Other keys are lost. This demonstrates controlled failover, not consensus, durable application data replication or recovery for external clients. A controller restart creates a fresh lab. Do not share its local dashboard with untrusted clients.

### Repeatable evaluation

Run python benchmark.py --rounds 3 to exercise primary loss, replica loss, drift and delay in each round. The script authorises only its own disposable lab. It checks the new primary, all checkpoints and incident clearance. Timings use immediate synchronous scans and exclude operator delay, polling intervals and model inference. They are not production MTTR figures.

## Monitor an existing cache

Run python app.py --live 6380 with the Windows cache running separately. Additional local cache ports can follow 6380. The bridge build is unnecessary in this mode. The TCP adapter sends only PING and STATS on fresh connections. All mutation routes reject live mode. Use an isolated environment for the original Winsock server, which listens on all interfaces.

## Investigation and limits

The monitor scans three seconds after the previous scan. A failed probe or PING of at least 100 ms triggers a repeat check. One incident is investigated at a time. With a local Ollama server and a model already installed, use python app.py --model YOUR_INSTALLED_TAG. The model receives probe evidence, selects diagnostic tools and summarizes observations. Each tool can run once in a bounded three-step loop. A repeat is mandatory. Invalid output or unavailable models fall back to deterministic rules. Model output never executes commands. Requests serialize behind monitoring, so slow local inference can delay updates. Only use the lab with the bundled worker, as pipe reads assume a responsive process.

For optional LangGraph orchestration install python -m pip install -r graph-requirements.txt and run python app.py --graph. Combine with --model to use local inference. The diagnosis node collects tool evidence. A deterministic planner selects a permitted action. Human approval and execution stay outside the graph. The default runner uses the same two functions without the dependency.

Changes are confined to this directory. No changes to the original cache build or network protocol are required.

## Inspect a run

Open /reports to see the latest 100 SQLite events for the current mode (lab or live), including Unix timestamps, evidence and tool traces. Reports survive restarts. Approvals and injected faults are session-only. Treat events.sqlite3 as local diagnostic data and remove it when the app is stopped to clear history. Retention is unlimited by default. To limit storage, run `python app.py --keep-events 1000`. Each write prunes older events in its own mode, including historical rows. Export first if you need them. The Export NDJSON link at `/reports/export` downloads retained events for the current mode, newest first, in pages of 100. Concurrent retention can remove events during a download.

Scrape /metrics from a local Prometheus process. Each series carries a node label. A failed probe sets sentinel_healthy to zero and unavailable readings are omitted. Counter resets are expected after restarts.

    scrape_configs:
      - job_name: sentinel
        static_configs:
          - targets: ['127.0.0.1:8080']

## Docker Compose alternative

Run from sentinel in PowerShell with Docker Desktop in Linux container mode. Choose a private local Grafana password. Keep the same password available when running Compose commands.

    $env:GRAFANA_PASSWORD = Read-Host 'Local Grafana password'
    docker compose up --build -d
    docker compose ps

Use http://127.0.0.1:8080 for SentinelAI, http://127.0.0.1:9090 for Prometheus and http://127.0.0.1:3000 for Grafana (admin plus your chosen password). Open the SentinelAI cache lab dashboard. Leave a fault active for at least two 5-second scrapes. The six panels track worker health, latency, keys, hits, primary role and checkpoint drift. An unavailable measurement is omitted. The primary flag records assigned role even when the worker is down.

The image builds the C++ worker, runs the test suite and starts LangGraph with deterministic diagnostics. The lab workers are separate processes inside the SentinelAI container. Optional model inference is available through the native setup above. Use docker compose down to stop services. The history volume preserves SQLite reports. Prometheus and Grafana state are ephemeral.

## Monitor health

GET /health returns HTTP 200 after a successful scan and HTTP 503 when no scan has completed in the last 30 seconds. The endpoint reads a monotonic clock without waiting for the worker lock. A failed cache can still have a healthy monitor. Use /metrics to check individual workers. Background exceptions are logged and retried on the next poll. If a worker blocks indefinitely, restart the lab after reviewing logs. Compose uses this endpoint to flag unhealthy containers.
