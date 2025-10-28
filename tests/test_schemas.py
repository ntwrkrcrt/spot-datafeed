import pytest
from pydantic import ValidationError

from schemas.health import HealthResponse, SymbolHealth, UnhealthySymbol


class TestSymbolHealth:
    def test_symbol_health_valid(self):
        health = SymbolHealth(
            symbol="BTCUSDT",
            last_message_age=5.5,
            messages_total=100,
            lag_seconds=0.5,
        )

        assert health.symbol == "BTCUSDT"
        assert health.last_message_age == 5.5
        assert health.messages_total == 100
        assert health.lag_seconds == 0.5

    def test_symbol_health_without_lag(self):
        health = SymbolHealth(
            symbol="ETHUSDT",
            last_message_age=2.3,
            messages_total=50,
        )

        assert health.symbol == "ETHUSDT"
        assert health.last_message_age == 2.3
        assert health.messages_total == 50
        assert health.lag_seconds is None

    def test_symbol_health_missing_required_field(self):
        with pytest.raises(ValidationError) as exc_info:
            SymbolHealth(
                symbol="BTCUSDT",
                last_message_age=5.5,
            )

        assert "messages_total" in str(exc_info.value)

    def test_symbol_health_invalid_type(self):
        with pytest.raises(ValidationError):
            SymbolHealth(
                symbol="BTCUSDT",
                last_message_age="invalid",  # should be float
                messages_total=100,
            )


class TestUnhealthySymbol:
    def test_unhealthy_symbol_valid(self):
        unhealthy = UnhealthySymbol(
            symbol="BTCUSDT",
            reason="No messages received yet",
        )

        assert unhealthy.symbol == "BTCUSDT"
        assert unhealthy.reason == "No messages received yet"

    def test_unhealthy_symbol_missing_field(self):
        with pytest.raises(ValidationError) as exc_info:
            UnhealthySymbol(symbol="BTCUSDT")

        assert "reason" in str(exc_info.value)


class TestHealthResponse:
    def test_health_response_healthy(self):
        response = HealthResponse(
            status="healthy",
            healthy_symbols=[
                SymbolHealth(
                    symbol="BTCUSDT",
                    last_message_age=5.5,
                    messages_total=100,
                    lag_seconds=0.5,
                )
            ],
            unhealthy_symbols=[],
            timestamp=1672531200.0,
        )

        assert response.status == "healthy"
        assert len(response.healthy_symbols) == 1
        assert len(response.unhealthy_symbols) == 0
        assert response.timestamp == 1672531200.0

    def test_health_response_unhealthy(self):
        response = HealthResponse(
            status="unhealthy",
            healthy_symbols=[
                SymbolHealth(
                    symbol="BTCUSDT",
                    last_message_age=5.5,
                    messages_total=100,
                    lag_seconds=0.5,
                )
            ],
            unhealthy_symbols=[
                UnhealthySymbol(
                    symbol="ETHUSDT",
                    reason="No messages received yet",
                )
            ],
            timestamp=1672531200.0,
        )

        assert response.status == "unhealthy"
        assert len(response.healthy_symbols) == 1
        assert len(response.unhealthy_symbols) == 1
        assert response.unhealthy_symbols[0].symbol == "ETHUSDT"

    def test_health_response_empty_lists(self):
        response = HealthResponse(
            status="healthy",
            timestamp=1672531200.0,
        )

        assert response.status == "healthy"
        assert response.healthy_symbols == []
        assert response.unhealthy_symbols == []
        assert response.timestamp == 1672531200.0

    def test_health_response_missing_status(self):
        with pytest.raises(ValidationError) as exc_info:
            HealthResponse(
                # missing status
                timestamp=1672531200.0,
            )

        assert "status" in str(exc_info.value)

    def test_health_response_json_serialization(self):
        response = HealthResponse(
            status="healthy",
            healthy_symbols=[
                SymbolHealth(
                    symbol="BTCUSDT",
                    last_message_age=5.5,
                    messages_total=100,
                    lag_seconds=0.5,
                )
            ],
            unhealthy_symbols=[],
            timestamp=1672531200.0,
        )

        json_data = response.model_dump()

        assert json_data["status"] == "healthy"
        assert len(json_data["healthy_symbols"]) == 1
        assert json_data["healthy_symbols"][0]["symbol"] == "BTCUSDT"
