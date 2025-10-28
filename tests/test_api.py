import time
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from api.health import router as health_router
from api.health import set_queue_manager as set_health_qm
from api.metrics import router as metrics_router
from api.metrics import set_queue_manager as set_metrics_qm
from models import SymbolMetrics


@pytest.fixture
def app_with_mocked_qm(mock_queue_manager):
    from fastapi import FastAPI

    app = FastAPI()
    app.include_router(health_router)
    app.include_router(metrics_router)

    set_health_qm(mock_queue_manager)
    set_metrics_qm(mock_queue_manager)

    return app


@pytest.fixture
def client_with_mock(app_with_mocked_qm):
    return TestClient(app_with_mocked_qm)


class TestHealthEndpoint:
    def test_health_endpoint_not_initialized(self):
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(health_router)

        set_health_qm(None)

        client = TestClient(app)
        response = client.get("/health")

        assert response.status_code == 503
        assert "Service not initialized" in response.json()["detail"]

    def test_health_endpoint_all_healthy(self, client_with_mock, mock_queue_manager):
        current_time = time.time()

        mock_queue_manager.get_metrics.return_value = SymbolMetrics(
            symbol="BTCUSDT",
            messages_total=100,
            reconnects_total=0,
            errors_total=0,
            last_message_time=current_time - 5,
            lag_seconds=0.5,
        )

        with patch("api.health.settings") as mock_settings:
            mock_settings.get_symbols_list.return_value = ["btcusdt"]
            mock_settings.health_check_timeout = 30
            response = client_with_mock.get("/health")

        assert response.status_code == 200
        data = response.json()

        assert data["status"] == "healthy"
        assert len(data["healthy_symbols"]) == 1
        assert len(data["unhealthy_symbols"]) == 0
        assert data["healthy_symbols"][0]["symbol"] == "BTCUSDT"

    def test_health_endpoint_no_metrics(self, client_with_mock, mock_queue_manager):
        mock_queue_manager.get_metrics.return_value = None

        with patch("api.health.settings") as mock_settings:
            mock_settings.get_symbols_list.return_value = ["btcusdt"]
            response = client_with_mock.get("/health")

        assert response.status_code == 200
        data = response.json()

        assert data["status"] == "unhealthy"
        assert len(data["healthy_symbols"]) == 0
        assert len(data["unhealthy_symbols"]) == 1
        assert data["unhealthy_symbols"][0]["symbol"] == "BTCUSDT"
        assert "No metrics available" in data["unhealthy_symbols"][0]["reason"]

    def test_health_endpoint_no_messages_received(
        self, client_with_mock, mock_queue_manager
    ):
        mock_queue_manager.get_metrics.return_value = SymbolMetrics(
            symbol="BTCUSDT",
            messages_total=0,
            reconnects_total=0,
            errors_total=0,
            last_message_time=None,
            lag_seconds=None,
        )

        with patch("api.health.settings") as mock_settings:
            mock_settings.get_symbols_list.return_value = ["btcusdt"]
            response = client_with_mock.get("/health")

        assert response.status_code == 200
        data = response.json()

        assert data["status"] == "unhealthy"
        assert len(data["unhealthy_symbols"]) == 1
        assert "No messages received yet" in data["unhealthy_symbols"][0]["reason"]

    def test_health_endpoint_timeout_exceeded(
        self, client_with_mock, mock_queue_manager
    ):
        current_time = time.time()

        mock_queue_manager.get_metrics.return_value = SymbolMetrics(
            symbol="BTCUSDT",
            messages_total=100,
            reconnects_total=0,
            errors_total=0,
            last_message_time=current_time - 60,
            lag_seconds=0.5,
        )

        with patch("api.health.settings") as mock_settings:
            mock_settings.get_symbols_list.return_value = ["btcusdt"]
            mock_settings.health_check_timeout = 30
            response = client_with_mock.get("/health")

        assert response.status_code == 200
        data = response.json()

        assert data["status"] == "unhealthy"
        assert len(data["unhealthy_symbols"]) == 1
        assert "Last message" in data["unhealthy_symbols"][0]["reason"]
        assert "timeout" in data["unhealthy_symbols"][0]["reason"]

    def test_health_endpoint_multiple_symbols_mixed(self, client_with_mock):
        current_time = time.time()

        def mock_get_metrics(symbol):
            if symbol == "btcusdt":
                return SymbolMetrics(
                    symbol="BTCUSDT",
                    messages_total=100,
                    last_message_time=current_time - 5,
                    lag_seconds=0.5,
                )
            elif symbol == "ethusdt":
                return SymbolMetrics(
                    symbol="ETHUSDT",
                    messages_total=0,
                    last_message_time=None,
                    lag_seconds=None,
                )

        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(health_router)

        mock_qm = MagicMock()
        mock_qm.get_metrics.side_effect = mock_get_metrics
        set_health_qm(mock_qm)

        client = TestClient(app)

        with patch("api.health.settings") as mock_settings:
            mock_settings.get_symbols_list.return_value = ["btcusdt", "ethusdt"]
            mock_settings.health_check_timeout = 30
            response = client.get("/health")

        assert response.status_code == 200
        data = response.json()

        assert data["status"] == "unhealthy"
        assert len(data["healthy_symbols"]) == 1
        assert len(data["unhealthy_symbols"]) == 1
        assert data["healthy_symbols"][0]["symbol"] == "BTCUSDT"
        assert data["unhealthy_symbols"][0]["symbol"] == "ETHUSDT"

    def test_health_endpoint_response_structure(
        self, client_with_mock, mock_queue_manager
    ):
        current_time = time.time()

        mock_queue_manager.get_metrics.return_value = SymbolMetrics(
            symbol="BTCUSDT",
            messages_total=100,
            reconnects_total=2,
            errors_total=0,
            last_message_time=current_time - 5,
            lag_seconds=0.5,
        )

        with patch("api.health.settings") as mock_settings:
            mock_settings.get_symbols_list.return_value = ["btcusdt"]
            mock_settings.health_check_timeout = 30
            response = client_with_mock.get("/health")

        assert response.status_code == 200
        data = response.json()

        assert "status" in data
        assert "healthy_symbols" in data
        assert "unhealthy_symbols" in data
        assert "timestamp" in data

        healthy_symbol = data["healthy_symbols"][0]
        assert "symbol" in healthy_symbol
        assert "last_message_age" in healthy_symbol
        assert "messages_total" in healthy_symbol
        assert "lag_seconds" in healthy_symbol


class TestMetricsEndpoint:
    def test_metrics_endpoint_not_initialized(self):
        from fastapi import FastAPI

        app = FastAPI()
        app.include_router(metrics_router)

        set_metrics_qm(None)

        client = TestClient(app)
        response = client.get("/metrics/")

        assert response.status_code == 503
        assert "Service not initialized" in response.json()["detail"]

    def test_metrics_endpoint_empty(self, client_with_mock, mock_queue_manager):
        mock_queue_manager.get_all_metrics.return_value = {}

        response = client_with_mock.get("/metrics/")

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/plain")
        body = response.text

        assert "# HELP data_messages_total" in body
        assert "# TYPE data_messages_total counter" in body

    def test_metrics_endpoint_single_symbol(self, client_with_mock, mock_queue_manager):
        mock_queue_manager.get_all_metrics.return_value = {
            "btcusdt": SymbolMetrics(
                symbol="BTCUSDT",
                messages_total=100,
                reconnects_total=2,
                errors_total=1,
                lag_seconds=0.5,
            )
        }

        response = client_with_mock.get("/metrics/")

        assert response.status_code == 200
        body = response.text

        assert 'data_messages_total{symbol="BTCUSDT"} 100' in body
        assert 'data_lag_seconds{symbol="BTCUSDT"}' in body
        assert "reconnects_total 2" in body
        assert "errors_total 1" in body

    def test_metrics_endpoint_multiple_symbols(
        self, client_with_mock, mock_queue_manager
    ):
        mock_queue_manager.get_all_metrics.return_value = {
            "btcusdt": SymbolMetrics(
                symbol="BTCUSDT",
                messages_total=100,
                reconnects_total=2,
                errors_total=1,
                lag_seconds=0.5,
            ),
            "ethusdt": SymbolMetrics(
                symbol="ETHUSDT",
                messages_total=200,
                reconnects_total=1,
                errors_total=0,
                lag_seconds=0.3,
            ),
        }

        response = client_with_mock.get("/metrics/")

        assert response.status_code == 200
        body = response.text

        assert 'data_messages_total{symbol="BTCUSDT"} 100' in body
        assert 'data_messages_total{symbol="ETHUSDT"} 200' in body

        assert "reconnects_total 3" in body  # 2 + 1
        assert "errors_total 1" in body  # 1 + 0

    def test_metrics_endpoint_content_type(self, client_with_mock, mock_queue_manager):
        mock_queue_manager.get_all_metrics.return_value = {}

        response = client_with_mock.get("/metrics/")

        assert response.status_code == 200
        assert "text/plain" in response.headers["content-type"]

    def test_metrics_endpoint_prometheus_format(
        self, client_with_mock, mock_queue_manager
    ):
        mock_queue_manager.get_all_metrics.return_value = {
            "btcusdt": SymbolMetrics(
                symbol="BTCUSDT",
                messages_total=100,
                reconnects_total=2,
                errors_total=1,
                lag_seconds=0.5,
            )
        }

        response = client_with_mock.get("/metrics/")

        assert response.status_code == 200
        body = response.text
        lines = body.strip().split("\n")

        help_lines = [l for l in lines if l.startswith("# HELP")]
        type_lines = [l for l in lines if l.startswith("# TYPE")]

        assert len(help_lines) > 0
        assert len(type_lines) > 0

        for i, line in enumerate(lines):
            if line.startswith("# HELP"):
                assert lines[i + 1].startswith("# TYPE")
