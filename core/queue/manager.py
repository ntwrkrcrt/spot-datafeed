import asyncio
from typing import Dict
from loguru import logger

from config import settings
from models import TradeMessage, SymbolMetrics


class QueueManager:
    def __init__(self):
        self.queues: Dict[str, asyncio.Queue] = {}
        self.symbol_metrics: Dict[str, SymbolMetrics] = {}
        self.writer_task: asyncio.Task = None
        self.running = False

    @staticmethod
    def _normalize_symbol(symbol: str) -> str:
        return symbol.lower()

    def initialize_symbol(self, symbol: str) -> None:
        normalized = self._normalize_symbol(symbol)
        if normalized not in self.queues:
            self.queues[normalized] = asyncio.Queue(maxsize=settings.queue_max_size)
            self.symbol_metrics[normalized] = SymbolMetrics(symbol=normalized.upper())
            logger.info(f"[{normalized.upper()}] Queue initialized")

    async def put_message(self, symbol: str, data: dict) -> None:
        normalized = self._normalize_symbol(symbol)
        if normalized not in self.queues:
            self.initialize_symbol(normalized)

        queue = self.queues[normalized]

        try:
            await asyncio.wait_for(queue.put(data), timeout=1.0)
            logger.debug(
                f"[{normalized.upper()}] Message queued (queue size: {queue.qsize()})"
            )

        except asyncio.TimeoutError:
            logger.warning(
                f"[{normalized.upper()}] Queue is full ({queue.qsize()}/{settings.queue_max_size}), "
                "message dropped"
            )
            self.symbol_metrics[normalized].errors_total += 1

        except Exception as e:
            logger.error(f"[{normalized.upper()}] Failed to queue message: {e}")
            self.symbol_metrics[normalized].errors_total += 1

    async def _process_message(self, symbol: str, data: dict) -> None:
        try:
            trade = TradeMessage(**data)

            metrics = self.symbol_metrics[symbol]
            metrics.messages_total += 1
            metrics.update_lag(trade.event_time)
            metrics.update_last_message_time()

            logger.debug(
                f"[{symbol.upper()}] Processed trade: "
                f"price={trade.price}, qty={trade.quantity}, "
                f"lag={metrics.lag_seconds:.3f}s"
            )

        except Exception as e:
            if self.symbol_metrics[symbol].errors_total == 0:
                logger.error(
                    f"[{symbol.upper()}] Failed to process message: {e}\n"
                    f"Message data keys: {list(data.keys())}\n"
                    f"Sample message: {data}"
                )
            else:
                logger.error(f"[{symbol.upper()}] Failed to process message: {e}")
            self.symbol_metrics[symbol].errors_total += 1

    async def _writer_loop(self) -> None:
        logger.info("Writer task started")

        while self.running:
            try:
                queue_tasks = []

                for symbol, queue in self.queues.items():
                    if not queue.empty():
                        task = asyncio.create_task(queue.get())
                        queue_tasks.append((symbol, task))

                if not queue_tasks:
                    await asyncio.sleep(0.01)
                    continue

                done, pending = await asyncio.wait(
                    [task for _, task in queue_tasks],
                    return_when=asyncio.FIRST_COMPLETED,
                )

                for task in pending:
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass

                for task in done:
                    try:
                        data = await task

                        symbol = None
                        for s, t in queue_tasks:
                            if t == task:
                                symbol = s
                                break

                        if symbol:
                            await self._process_message(symbol, data)

                    except Exception as e:
                        logger.error(f"Error processing message: {e}")

            except Exception as e:
                logger.error(f"Error in writer loop: {e}")
                await asyncio.sleep(0.1)

        logger.info("Writer task stopped")

    async def start_writer(self) -> None:
        if self.writer_task and not self.writer_task.done():
            logger.warning("Writer task already running")
            return

        self.running = True
        self.writer_task = asyncio.create_task(self._writer_loop())
        logger.info("Writer task started")

    async def stop_writer(self) -> None:
        logger.info("Stopping writer task")
        self.running = False

        if self.writer_task and not self.writer_task.done():
            self.writer_task.cancel()
            try:
                await self.writer_task
            except asyncio.CancelledError:
                pass

        logger.info("Writer task stopped")

    def get_metrics(self, symbol: str) -> SymbolMetrics:
        normalized = self._normalize_symbol(symbol)
        return self.symbol_metrics.get(normalized)

    def get_all_metrics(self) -> Dict[str, SymbolMetrics]:
        return self.symbol_metrics

    def update_reconnect_count(self, symbol: str) -> None:
        normalized = self._normalize_symbol(symbol)
        if normalized in self.symbol_metrics:
            self.symbol_metrics[normalized].reconnects_total += 1

    def update_error_count(self, symbol: str) -> None:
        normalized = self._normalize_symbol(symbol)
        if normalized in self.symbol_metrics:
            self.symbol_metrics[normalized].errors_total += 1
