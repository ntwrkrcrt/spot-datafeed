# Market Datafeed Service

FastAPI backend that subscribes to Binance Spot trade stream, processes each symbol, and exposes health and Prometheus metrics over HTTP

## Features
- **Symbols subscribe**: subscribes to Binance websocket stream
- **Async processing**: each symbol runs in its own asyncio task with a dedicated WebSocket client and message queue
- **Reliability tooling**: exponential backoff with jitter, heartbeat (ping/pong), structured error logging, and reconnect/error counters
- **Buffered metrics writer**: per-symbol `asyncio.Queue` and a writer task that updates message totals, lag, and timestamps
- **Observability endpoints**:
  - `GET /health` — reports freshness per symbol and overall status
  - `GET /metrics` — Prometheus metrics: `data_messages_total{symbol}`, `data_lag_seconds{symbol}`, `reconnects_total`, `errors_total`


## Local development
```bash
cp .env.example .env

uvicorn main:app --host 0.0.0.0 --port 8000
```

Endpoints:
- `http://localhost:8000/health`
- `http://localhost:8000/metrics`

## Run with Docker

Run with Docker Compose:
```bash
docker compose up --build -d
```

## Running Tests

```bash
pytest tests/
```
