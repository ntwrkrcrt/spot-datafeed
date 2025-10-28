import asyncio

import pytest

from models import SymbolMetrics


class TestQueueManagerBasic:
    def test_queue_manager_initialization(self, queue_manager):
        assert queue_manager.queues == {}
        assert queue_manager.symbol_metrics == {}
        assert queue_manager.writer_task is None
        assert queue_manager.running is False

    def test_normalize_symbol(self, queue_manager):
        assert queue_manager._normalize_symbol("BTCUSDT") == "btcusdt"
        assert queue_manager._normalize_symbol("btcusdt") == "btcusdt"
        assert queue_manager._normalize_symbol("BtcUsDt") == "btcusdt"

    def test_initialize_symbol(self, queue_manager):
        queue_manager.initialize_symbol("BTCUSDT")

        assert "btcusdt" in queue_manager.queues
        assert "btcusdt" in queue_manager.symbol_metrics

        queue = queue_manager.queues["btcusdt"]
        metrics = queue_manager.symbol_metrics["btcusdt"]

        assert isinstance(queue, asyncio.Queue)
        assert isinstance(metrics, SymbolMetrics)
        assert metrics.symbol == "BTCUSDT"

    def test_initialize_symbol_multiple_times(self, queue_manager):
        queue_manager.initialize_symbol("BTCUSDT")
        first_queue = queue_manager.queues["btcusdt"]

        queue_manager.initialize_symbol("btcusdt")
        second_queue = queue_manager.queues["btcusdt"]

        assert first_queue is second_queue
        assert len(queue_manager.queues) == 1

    def test_get_metrics_existing_symbol(self, queue_manager):
        queue_manager.initialize_symbol("BTCUSDT")

        metrics = queue_manager.get_metrics("BTCUSDT")

        assert metrics is not None
        assert metrics.symbol == "BTCUSDT"

    def test_get_metrics_nonexistent_symbol(self, queue_manager):
        metrics = queue_manager.get_metrics("NONEXISTENT")
        assert metrics is None

    def test_get_all_metrics_empty(self, queue_manager):
        all_metrics = queue_manager.get_all_metrics()
        assert all_metrics == {}

    def test_get_all_metrics_with_symbols(self, queue_manager):
        queue_manager.initialize_symbol("BTCUSDT")
        queue_manager.initialize_symbol("ETHUSDT")

        all_metrics = queue_manager.get_all_metrics()

        assert len(all_metrics) == 2
        assert "btcusdt" in all_metrics
        assert "ethusdt" in all_metrics


class TestQueueManagerMetrics:
    def test_update_reconnect_count(self, queue_manager):
        queue_manager.initialize_symbol("BTCUSDT")

        initial_count = queue_manager.get_metrics("BTCUSDT").reconnects_total
        queue_manager.update_reconnect_count("BTCUSDT")

        assert (
            queue_manager.get_metrics("BTCUSDT").reconnects_total == initial_count + 1
        )

    def test_update_reconnect_count_multiple_times(self, queue_manager):
        queue_manager.initialize_symbol("BTCUSDT")

        for _ in range(5):
            queue_manager.update_reconnect_count("BTCUSDT")

        assert queue_manager.get_metrics("BTCUSDT").reconnects_total == 5

    def test_update_reconnect_count_nonexistent_symbol(self, queue_manager):
        queue_manager.update_reconnect_count("NONEXISTENT")

    def test_update_error_count(self, queue_manager):
        queue_manager.initialize_symbol("BTCUSDT")

        initial_count = queue_manager.get_metrics("BTCUSDT").errors_total
        queue_manager.update_error_count("BTCUSDT")

        assert queue_manager.get_metrics("BTCUSDT").errors_total == initial_count + 1

    def test_update_error_count_multiple_times(self, queue_manager):
        queue_manager.initialize_symbol("BTCUSDT")

        for i in range(3):
            queue_manager.update_error_count("BTCUSDT")

        assert queue_manager.get_metrics("BTCUSDT").errors_total == 3


@pytest.mark.asyncio
class TestQueueManagerAsync:
    async def test_put_message_new_symbol(self, queue_manager):
        data = {"e": "trade", "E": 1672531200000, "s": "BTCUSDT"}

        await queue_manager.put_message("BTCUSDT", data)

        assert "btcusdt" in queue_manager.queues
        assert queue_manager.queues["btcusdt"].qsize() == 1

    async def test_put_message_existing_symbol(self, queue_manager):
        queue_manager.initialize_symbol("BTCUSDT")

        data = {"e": "trade", "E": 1672531200000, "s": "BTCUSDT"}
        await queue_manager.put_message("BTCUSDT", data)

        assert queue_manager.queues["btcusdt"].qsize() == 1

    async def test_put_message_multiple(self, queue_manager):
        queue_manager.initialize_symbol("BTCUSDT")

        for i in range(5):
            data = {"e": "trade", "E": 1672531200000 + i, "s": "BTCUSDT"}
            await queue_manager.put_message("BTCUSDT", data)

        assert queue_manager.queues["btcusdt"].qsize() == 5

    async def test_put_message_queue_full(self, queue_manager, monkeypatch):
        from config import settings

        original_size = settings.queue_max_size
        monkeypatch.setattr(settings, "queue_max_size", 2)

        queue_manager.initialize_symbol("BTCUSDT")

        for i in range(2):
            data = {"e": "trade", "E": 1672531200000 + i}
            await queue_manager.put_message("BTCUSDT", data)

        data = {"e": "trade", "E": 1672531200000 + 3}
        await queue_manager.put_message("BTCUSDT", data)

        assert queue_manager.queues["btcusdt"].qsize() == 2
        assert queue_manager.get_metrics("BTCUSDT").errors_total >= 1

        monkeypatch.setattr(settings, "queue_max_size", original_size)

    async def test_process_message_valid(self, queue_manager, sample_trade_data):
        queue_manager.initialize_symbol("BTCUSDT")

        await queue_manager._process_message("btcusdt", sample_trade_data)

        metrics = queue_manager.get_metrics("BTCUSDT")
        assert metrics.messages_total == 1
        assert metrics.last_message_time is not None
        assert metrics.lag_seconds is not None

    async def test_process_message_invalid_data(self, queue_manager):
        queue_manager.initialize_symbol("BTCUSDT")

        invalid_data = {"invalid": "data"}
        await queue_manager._process_message("btcusdt", invalid_data)

        metrics = queue_manager.get_metrics("BTCUSDT")
        assert metrics.errors_total == 1

    async def test_start_writer(self, queue_manager):
        await queue_manager.start_writer()

        assert queue_manager.running is True
        assert queue_manager.writer_task is not None
        assert not queue_manager.writer_task.done()

        await queue_manager.stop_writer()

    async def test_stop_writer(self, queue_manager):
        await queue_manager.start_writer()
        await queue_manager.stop_writer()

        assert queue_manager.running is False

    async def test_start_writer_already_running(self, queue_manager):
        await queue_manager.start_writer()
        first_task = queue_manager.writer_task

        await queue_manager.start_writer()
        second_task = queue_manager.writer_task

        assert first_task is second_task

        await queue_manager.stop_writer()

    async def test_writer_processes_messages(self, queue_manager, sample_trade_data):
        queue_manager.initialize_symbol("BTCUSDT")
        await queue_manager.start_writer()

        await queue_manager.put_message("BTCUSDT", sample_trade_data)

        await asyncio.sleep(0.1)

        metrics = queue_manager.get_metrics("BTCUSDT")
        assert metrics.messages_total >= 1

        await queue_manager.stop_writer()

    async def test_writer_processes_multiple_symbols(
        self, queue_manager, sample_trade_data
    ):
        await queue_manager.start_writer()

        btc_data = sample_trade_data.copy()
        btc_data["s"] = "BTCUSDT"
        await queue_manager.put_message("BTCUSDT", btc_data)

        eth_data = sample_trade_data.copy()
        eth_data["s"] = "ETHUSDT"
        await queue_manager.put_message("ETHUSDT", eth_data)

        await asyncio.sleep(0.2)

        btc_metrics = queue_manager.get_metrics("BTCUSDT")
        eth_metrics = queue_manager.get_metrics("ETHUSDT")

        assert btc_metrics.messages_total >= 1
        assert eth_metrics.messages_total >= 1

        await queue_manager.stop_writer()

    async def test_writer_handles_empty_queues(self, queue_manager):
        queue_manager.initialize_symbol("BTCUSDT")
        await queue_manager.start_writer()

        await asyncio.sleep(0.1)

        assert queue_manager.running is True
        assert not queue_manager.writer_task.done()

        await queue_manager.stop_writer()
