import time

from fastapi import APIRouter, HTTPException

from config import settings
from core.queue.manager import QueueManager
from schemas.health import HealthResponse, SymbolHealth, UnhealthySymbol

router = APIRouter(tags=["health"])

queue_manager: QueueManager = None


def set_queue_manager(qm) -> None:
    global queue_manager
    queue_manager = qm


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    if not queue_manager:
        raise HTTPException(status_code=503, detail="Service not initialized")

    current_time = time.time()
    unhealthy_symbols = []
    healthy_symbols = []

    for symbol in settings.get_symbols_list():
        metrics = queue_manager.get_metrics(symbol)

        if not metrics:
            unhealthy_symbols.append(
                UnhealthySymbol(symbol=symbol.upper(), reason="No metrics available")
            )
            continue

        if metrics.last_message_time is None:
            unhealthy_symbols.append(
                UnhealthySymbol(
                    symbol=symbol.upper(), reason="No messages received yet"
                )
            )
            continue

        age = current_time - metrics.last_message_time

        if age > settings.health_check_timeout:
            unhealthy_symbols.append(
                UnhealthySymbol(
                    symbol=symbol.upper(),
                    reason=f"Last message {age:.1f}s ago (timeout: {settings.health_check_timeout}s)",
                )
            )
        else:
            healthy_symbols.append(
                SymbolHealth(
                    symbol=symbol.upper(),
                    last_message_age=age,
                    messages_total=metrics.messages_total,
                    lag_seconds=metrics.lag_seconds,
                )
            )

    if not unhealthy_symbols:
        status = "healthy"
    else:
        status = "unhealthy"

    return HealthResponse(
        status=status,
        healthy_symbols=healthy_symbols,
        unhealthy_symbols=unhealthy_symbols,
        timestamp=current_time,
    )
