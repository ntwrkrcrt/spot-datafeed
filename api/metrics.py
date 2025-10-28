from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse

from core.queue.manager import QueueManager
from core.utils.formater import format_metrics_prometheus

router = APIRouter(prefix="/metrics", tags=["metrics"])

queue_manager: QueueManager = None


def set_queue_manager(qm) -> None:
    global queue_manager
    queue_manager = qm


@router.get("/")
async def get_metrics() -> PlainTextResponse:
    if not queue_manager:
        raise HTTPException(status_code=503, detail="Service not initialized")

    symbol_metrics_dict = queue_manager.get_all_metrics()
    metrics_body = format_metrics_prometheus(symbol_metrics_dict)

    return PlainTextResponse(
        metrics_body,
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )
