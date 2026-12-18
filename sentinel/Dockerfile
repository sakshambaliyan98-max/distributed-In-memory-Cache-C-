FROM gcc:14 AS build
WORKDIR /build
COPY include include
COPY src/cache src/cache
COPY src/protocol src/protocol
COPY sentinel/worker.cpp worker.cpp
RUN g++ -Iinclude -pthread -O2 -std=c++17 worker.cpp src/cache/*.cpp src/cache/storage/*.cpp src/protocol/*.cpp -o worker

FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 && rm -rf /var/lib/apt/lists/*
WORKDIR /app/sentinel
COPY sentinel/requirements.txt sentinel/graph-requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r graph-requirements.txt
COPY --from=build /build/worker ./worker
COPY sentinel/*.py sentinel/index.html ./
RUN mkdir /data && chown 10001:10001 /data
USER 10001:10001
RUN python -m unittest -v
CMD ["uvicorn","container_app:api","--host","0.0.0.0","--port","8080"]
