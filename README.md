# Distributed In-Memory Cache

A C++17 key-value cache with a TCP server, a worker pool, LRU eviction and per-key expiration. The current implementation runs on **one server**. Consistent hashing, replication and failover are planned extensions.

## Request flow

1. [TcpServer](src/network/TcpServer.cpp) accepts client connections and reads newline-delimited commands. A [thread pool](src/concurrency/ThreadPool.cpp) handles connections.
2. The [parser](src/protocol/CommandParser.cpp) separates the command name from its arguments. The [handler](src/protocol/CommandHandler.cpp) validates the arguments and calls the cache.
3. [CacheEngine](src/cache/cacheEngine.cpp) coordinates hash-map storage, expiration, statistics and the [LRU policy](src/cache/LRUEvictionPolicy.cpp).

## Build the Windows server

Use Windows with a MinGW-w64 GCC toolchain, CMake 3.16 or newer and Ninja on your PATH. The TCP server uses Winsock, and several headers use GCC’s `bits/stdc++.h`. Build in a fresh directory to avoid reusing the checked-in CMake cache.

```powershell
git clone https://github.com/sakshambaliyan98-max/distributed-In-memory-Cache-C-.git cache-demo
cd cache-demo
cmake -S . -B out -G Ninja -DCMAKE_CXX_COMPILER=g++
cmake --build out --target DistributedCache
.\out\bin\DistributedCache.exe 6380
```

The default port is `6380`. Use a local development environment. Data lives in memory and is lost when the process exits.

## Try the protocol

Connect with a TCP client such as `ncat 127.0.0.1 6380` in another terminal. Send one command per line.

```text
PING
SET user Saksham EX 60
GET user
EXISTS user
DELETE user
GET user
STATS
QUIT
```

Expect `PONG` for the first command. The first read returns `Saksham` if sent within 60 seconds. The read after deletion returns `(nil)`. To test expiration, set a key with `EX 2`, wait three seconds and read it again.

## Stress test on Linux

The [stress test](tests/stressTest.cpp) exercises the cache and command handler directly, so it can run without Winsock. From the repository root with GCC and POSIX threads installed, run

```bash
g++ -std=c++17 -pthread -Iinclude \
  $(find src/cache src/protocol src/concurrency -name '*.cpp') \
  tests/stressTest.cpp -o stress
./stress
```

The test runs 5,000 operations on each of 16 threads. Look for 80,000 completed operations. Hit and miss counts vary with scheduling. This command does not enable ThreadSanitizer or exercise the network layer.

## Roadmap

- Add a portable socket implementation and automated build checks.
- Add persistence and recovery after restarts.
- Distribute keys across nodes with consistent hashing, then add replication and failure detection.
