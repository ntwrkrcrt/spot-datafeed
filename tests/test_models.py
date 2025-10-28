import time
from datetime import datetime

import pytest
from pydantic import ValidationError

from models import GlobalMetrics, SymbolMetrics, TradeMessage


class TestTradeMessage:
    def test_trade_message_valid(self, sample_trade_data):
        trade = TradeMessage(**sample_trade_data)

        assert trade.event_type == "trade"
        assert trade.event_time == 1672531200000
        assert trade.symbol == "BTCUSDT"
        assert trade.trade_id == 12345
        assert trade.price == "16500.00"
        assert trade.quantity == "0.5"
        assert trade.buyer_order_id == 88
        assert trade.seller_order_id == 50
        assert trade.trade_time == 1672531200000
        assert trade.is_buyer_maker is True
        assert trade.is_best_match is True

    def test_trade_message_with_aliases(self):
        data = {
            "e": "trade",
            "E": 1672531200000,
            "s": "ETHUSDT",
            "t": "67890",
            "p": "1200.50",
            "q": "2.0",
            "b": 100,
            "a": 200,
            "T": 1672531200000,
            "m": False,
            "M": False,
        }

        trade = TradeMessage(**data)

        assert trade.event_type == "trade"
        assert trade.symbol == "ETHUSDT"
        assert trade.trade_id == "67890"
        assert trade.is_buyer_maker is False

    def test_trade_message_optional_fields(self):
        data = {
            "e": "trade",
            "E": 1672531200000,
            "s": "BTCUSDT",
            "t": 12345,
            "p": "16500.00",
            "q": "0.5",
            "T": 1672531200000,
            "m": True,
        }

        trade = TradeMessage(**data)

        assert trade.buyer_order_id is None
        assert trade.seller_order_id is None
        assert trade.is_best_match is None

    def test_trade_message_extra_fields_ignored(self):
        data = {
            "e": "trade",
            "E": 1672531200000,
            "s": "BTCUSDT",
            "t": 12345,
            "p": "16500.00",
            "q": "0.5",
            "T": 1672531200000,
            "m": True,
            "extra_field": "should be ignored",
            "another_extra": 123,
        }

        trade = TradeMessage(**data)

        assert trade.event_type == "trade"
        assert not hasattr(trade, "extra_field")

    def test_trade_message_missing_required_field(self):
        data = {
            "e": "trade",
            "E": 1672531200000,
            # missing symbol
            "t": 12345,
            "p": "16500.00",
            "q": "0.5",
            "T": 1672531200000,
            "m": True,
        }

        with pytest.raises(ValidationError) as exc_info:
            TradeMessage(**data)

        assert "symbol" in str(exc_info.value) or "s" in str(exc_info.value)

    def test_trade_message_populate_by_name(self):
        data = {
            "event_type": "trade",
            "event_time": 1672531200000,
            "symbol": "BTCUSDT",
            "trade_id": 12345,
            "price": "16500.00",
            "quantity": "0.5",
            "trade_time": 1672531200000,
            "is_buyer_maker": True,
        }

        trade = TradeMessage(**data)

        assert trade.event_type == "trade"
        assert trade.symbol == "BTCUSDT"


class TestSymbolMetrics:
    def test_symbol_metrics_initialization(self):
        metrics = SymbolMetrics(symbol="BTCUSDT")

        assert metrics.symbol == "BTCUSDT"
        assert metrics.messages_total == 0
        assert metrics.reconnects_total == 0
        assert metrics.errors_total == 0
        assert metrics.last_message_time is None
        assert metrics.lag_seconds is None

    def test_symbol_metrics_with_values(self):
        metrics = SymbolMetrics(
            symbol="ETHUSDT",
            messages_total=100,
            reconnects_total=2,
            errors_total=5,
            last_message_time=1672531200.0,
            lag_seconds=0.5,
        )

        assert metrics.symbol == "ETHUSDT"
        assert metrics.messages_total == 100
        assert metrics.reconnects_total == 2
        assert metrics.errors_total == 5
        assert metrics.last_message_time == 1672531200.0
        assert metrics.lag_seconds == 0.5

    def test_update_lag(self):
        metrics = SymbolMetrics(symbol="BTCUSDT")
        current_time_ms = int(datetime.now().timestamp() * 1000)

        metrics.update_lag(current_time_ms)
        assert metrics.lag_seconds is not None
        assert 0 <= metrics.lag_seconds < 1.0

    def test_update_lag_with_old_timestamp(self):
        metrics = SymbolMetrics(symbol="BTCUSDT")

        old_time_ms = int((datetime.now().timestamp() - 10) * 1000)
        metrics.update_lag(old_time_ms)

        assert metrics.lag_seconds is not None
        assert 9.5 <= metrics.lag_seconds <= 10.5

    def test_update_last_message_time(self):
        metrics = SymbolMetrics(symbol="BTCUSDT")

        before_time = time.time()
        metrics.update_last_message_time()
        after_time = time.time()

        assert metrics.last_message_time is not None
        assert before_time <= metrics.last_message_time <= after_time

    def test_multiple_updates(self):
        metrics = SymbolMetrics(symbol="BTCUSDT")

        current_time_ms = int(datetime.now().timestamp() * 1000)
        metrics.update_lag(current_time_ms)
        metrics.update_last_message_time()

        first_lag = metrics.lag_seconds
        first_time = metrics.last_message_time

        time.sleep(0.01)

        metrics.update_lag(current_time_ms)
        metrics.update_last_message_time()

        second_lag = metrics.lag_seconds
        second_time = metrics.last_message_time

        assert second_lag > first_lag
        assert second_time > first_time


class TestGlobalMetrics:
    def test_global_metrics_initialization(self):
        metrics = GlobalMetrics()

        assert metrics.reconnects_total == 0
        assert metrics.errors_total == 0

    def test_global_metrics_with_values(self):
        metrics = GlobalMetrics(
            reconnects_total=5,
            errors_total=10,
        )

        assert metrics.reconnects_total == 5
        assert metrics.errors_total == 10

    def test_global_metrics_increments(self):
        metrics = GlobalMetrics()

        metrics.reconnects_total += 1
        metrics.errors_total += 2

        assert metrics.reconnects_total == 1
        assert metrics.errors_total == 2
