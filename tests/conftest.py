import asyncio
from typing import AsyncGenerator, Dict
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from config import Settings
from core.queue.manager import QueueManager
from models import SymbolMetrics, TradeMessage


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        ws_url="wss://test.example.com/ws",
        symbols="btcusdt,ethusdt",
        reconnect_base_delay=0.1,
        reconnect_max_delay=1.0,
        reconnect_jitter=0.1,
        queue_max_size=100,
        health_check_timeout=5,
        log_level="INFO",
    )


@pytest.fixture
def queue_manager() -> QueueManager:
    return QueueManager()


@pytest.fixture
async def initialized_queue_manager() -> AsyncGenerator[QueueManager, None]:
    qm = QueueManager()
    qm.initialize_symbol("btcusdt")
    qm.initialize_symbol("ethusdt")

    await qm.start_writer()

    yield qm

    await qm.stop_writer()


@pytest.fixture
def sample_trade_data() -> Dict:
    return {
        "e": "trade",
        "E": 1672531200000,
        "s": "BTCUSDT",
        "t": 12345,
        "p": "16500.00",
        "q": "0.5",
        "b": 88,
        "a": 50,
        "T": 1672531200000,
        "m": True,
        "M": True,
    }


@pytest.fixture
def sample_trade_message(sample_trade_data) -> TradeMessage:
    return TradeMessage(**sample_trade_data)


@pytest.fixture
def sample_symbol_metrics() -> SymbolMetrics:
    return SymbolMetrics(
        symbol="BTCUSDT",
        messages_total=100,
        reconnects_total=2,
        errors_total=0,
        last_message_time=1672531200.0,
        lag_seconds=0.5,
    )


@pytest.fixture
def mock_queue_manager() -> MagicMock:
    mock_qm = MagicMock(spec=QueueManager)

    mock_qm.get_metrics.return_value = SymbolMetrics(
        symbol="BTCUSDT",
        messages_total=100,
        reconnects_total=2,
        errors_total=0,
        last_message_time=1672531200.0,
        lag_seconds=0.5,
    )

    mock_qm.get_all_metrics.return_value = {
        "btcusdt": SymbolMetrics(
            symbol="BTCUSDT",
            messages_total=100,
            reconnects_total=2,
            errors_total=0,
            last_message_time=1672531200.0,
            lag_seconds=0.5,
        ),
        "ethusdt": SymbolMetrics(
            symbol="ETHUSDT",
            messages_total=200,
            reconnects_total=1,
            errors_total=1,
            last_message_time=1672531250.0,
            lag_seconds=0.3,
        ),
    }

    return mock_qm


@pytest.fixture
def test_client():
    from main import create_app

    app = create_app()
    with TestClient(app) as client:
        yield client


@pytest.fixture
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()
