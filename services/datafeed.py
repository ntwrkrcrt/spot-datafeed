import asyncio
from typing import List

from loguru import logger

from config import settings
from core.queue.manager import QueueManager
from core.websocket.client import BinanceWebSocketClient


class MarketDatafeedService:
    def __init__(self):
        self.queue_manager = QueueManager()
        self.ws_clients: List[BinanceWebSocketClient] = []
        self.ws_tasks: List[asyncio.Task] = []
        self.running = False

        logger.info("Market Datafeed Service initialized")

    async def _on_message(self, symbol: str, data: dict) -> None:
        await self.queue_manager.put_message(symbol, data)

    async def _on_reconnect(self, symbol: str) -> None:
        logger.info(f"[{symbol.upper()}] Reconnected successfully")
        self.queue_manager.update_reconnect_count(symbol)

    async def _on_error(self, symbol: str, error: Exception) -> None:
        logger.error(f"[{symbol.upper()}] Error: {error}")
        self.queue_manager.update_error_count(symbol)

    def _create_ws_clients(self) -> None:
        symbols_list = settings.get_symbols_list()
        logger.info(f"Creating WebSocket clients for {len(symbols_list)} symbols")

        for symbol in symbols_list:
            self.queue_manager.initialize_symbol(symbol)

            client = BinanceWebSocketClient(
                symbol=symbol,
                message_callback=self._on_message,
                on_reconnect=self._on_reconnect,
                on_error=self._on_error,
            )

            self.ws_clients.append(client)
            logger.info(f"[{symbol.upper()}] WebSocket client created")

    async def start(self) -> None:
        if self.running:
            logger.warning("Service is already running")
            return

        self.running = True
        logger.info("Starting Market Datafeed Service")

        self._create_ws_clients()

        await self.queue_manager.start_writer()

        logger.info("Starting WebSocket clients")
        for client in self.ws_clients:
            task = asyncio.create_task(client.run())
            self.ws_tasks.append(task)

        logger.info(
            f"Service started successfully with {len(self.ws_clients)} WebSocket clients"
        )

    async def stop(self) -> None:
        if not self.running:
            logger.warning("Service is not running")
            return

        logger.info("Stopping Market Datafeed Service")
        self.running = False

        logger.info("Stopping WebSocket clients")
        for client in self.ws_clients:
            await client.stop()

        if self.ws_tasks:
            logger.info("Waiting for WebSocket tasks to complete")
            await asyncio.gather(*self.ws_tasks, return_exceptions=True)

        await self.queue_manager.stop_writer()

        logger.info("Service stopped successfully")
