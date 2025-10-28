import asyncio
import json
import random
import time
from typing import Awaitable, Callable, Optional

import websockets
from loguru import logger
from websockets.exceptions import WebSocketException

from config import settings


class BinanceWebSocketClient:
    def __init__(
        self,
        symbol: str,
        message_callback: Callable[[str, dict], Awaitable[None]],
        on_reconnect: Optional[Callable[[str], Awaitable[None]]] = None,
        on_error: Optional[Callable[[str, Exception], Awaitable[None]]] = None,
    ):
        self.symbol = symbol.lower()
        self.message_callback = message_callback
        self.on_reconnect = on_reconnect
        self.on_error = on_error

        self.websocket: Optional[websockets.WebSocketClientProtocol] = None
        self.running = False

        self.reconnect_attempt = 0
        self.connect_time: Optional[float] = None

    @property
    def ws_url(self) -> str:
        return f"{settings.ws_url}/{self.symbol}@trade"

    async def connect(self) -> None:
        logger.info(f"[{self.symbol.upper()}] Connecting to {self.ws_url}")

        try:
            self.websocket = await websockets.connect(
                self.ws_url,
                ping_interval=20,
                ping_timeout=60,
                close_timeout=10,
            )
            self.connect_time = time.time()
            self.reconnect_attempt = 0

            logger.info(f"[{self.symbol.upper()}] Connected successfully")

        except Exception as e:
            logger.error(f"[{self.symbol.upper()}] Connection failed: {e}")
            raise

    async def disconnect(self) -> None:
        if self.websocket:
            await self.websocket.close()
            self.websocket = None
            logger.info(f"[{self.symbol.upper()}] Disconnected")

    async def _calculate_reconnect_delay(self) -> float:
        delay = min(
            settings.reconnect_base_delay * (2**self.reconnect_attempt),
            settings.reconnect_max_delay,
        )
        jitter = random.uniform(0, settings.reconnect_jitter)
        total_delay = delay + jitter

        logger.info(
            f"[{self.symbol.upper()}] Reconnect attempt {self.reconnect_attempt + 1}, "
            f"waiting {total_delay:.2f}s"
        )

        return total_delay

    async def _reconnect(self) -> None:
        while self.running:
            try:
                delay = await self._calculate_reconnect_delay()
                await asyncio.sleep(delay)

                await self.connect()

                if self.on_reconnect:
                    await self.on_reconnect(self.symbol)

                self.reconnect_attempt += 1
                break

            except Exception as e:
                self.reconnect_attempt += 1
                logger.error(
                    f"[{self.symbol.upper()}] Reconnection attempt failed: {e}"
                )

                if self.on_error:
                    await self.on_error(self.symbol, e)

    async def _check_connection_age(self) -> None:
        while self.running:
            await asyncio.sleep(3600)

            if self.connect_time:
                connection_age = time.time() - self.connect_time
                if connection_age > 23 * 3600:
                    logger.info(
                        f"[{self.symbol.upper()}] Connection age is {connection_age / 3600:.1f}h, "
                        "reconnecting (24h limit)..."
                    )
                    await self.disconnect()
                    await self._reconnect()

    async def _receive_messages(self) -> None:
        try:
            async for message in self.websocket:
                try:
                    data = json.loads(message)
                    await self.message_callback(self.symbol, data)

                except json.JSONDecodeError as e:
                    logger.error(
                        f"[{self.symbol.upper()}] Failed to parse message: {e}"
                    )
                    if self.on_error:
                        await self.on_error(self.symbol, e)

                except Exception as e:
                    logger.error(
                        f"[{self.symbol.upper()}] Error processing message: {e}"
                    )
                    if self.on_error:
                        await self.on_error(self.symbol, e)

        except WebSocketException as e:
            logger.error(f"[{self.symbol.upper()}] WebSocket error: {e}")
            if self.on_error:
                await self.on_error(self.symbol, e)
            raise

        except Exception as e:
            logger.error(f"[{self.symbol.upper()}] Unexpected error: {e}")
            if self.on_error:
                await self.on_error(self.symbol, e)
            raise

    async def run(self) -> None:
        self.running = True
        logger.info(f"[{self.symbol.upper()}] Starting webSocket client")

        age_check_task = asyncio.create_task(self._check_connection_age())

        try:
            while self.running:
                try:
                    if not self.websocket or self.websocket.closed:
                        await self.connect()

                    await self._receive_messages()

                except Exception as e:
                    logger.error(f"[{self.symbol.upper()}] Error in run loop: {e}")
                    await self.disconnect()

                    if self.running:
                        await self._reconnect()

        finally:
            if not age_check_task.done():
                age_check_task.cancel()
                try:
                    await age_check_task
                except asyncio.CancelledError:
                    pass

            logger.info(f"[{self.symbol.upper()}] WebSocket client stopped")

    async def stop(self) -> None:
        logger.info(f"[{self.symbol.upper()}] Stopping webSocket client")
        self.running = False
        await self.disconnect()
