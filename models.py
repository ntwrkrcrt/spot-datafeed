from datetime import datetime
from typing import Optional, Union

from pydantic import BaseModel, ConfigDict, Field


class TradeMessage(BaseModel):
    event_type: str = Field(alias="e")
    event_time: int = Field(alias="E")
    symbol: str = Field(alias="s")
    trade_id: Union[int, str] = Field(alias="t")
    price: str = Field(alias="p")
    quantity: str = Field(alias="q")
    buyer_order_id: Union[int, str, None] = Field(default=None, alias="b")
    seller_order_id: Union[int, str, None] = Field(default=None, alias="a")
    trade_time: int = Field(alias="T")
    is_buyer_maker: bool = Field(alias="m")
    is_best_match: Optional[bool] = Field(default=None, alias="M")

    model_config = ConfigDict(
        populate_by_name=True,
        extra="ignore",
    )


class SymbolMetrics(BaseModel):
    symbol: str
    messages_total: int = 0
    reconnects_total: int = 0
    errors_total: int = 0
    last_message_time: Optional[float] = None
    lag_seconds: Optional[float] = None

    def update_lag(self, event_time_ms: int) -> None:
        current_time = datetime.now().timestamp()
        event_time_sec = event_time_ms / 1000
        self.lag_seconds = current_time - event_time_sec

    def update_last_message_time(self) -> None:
        self.last_message_time = datetime.now().timestamp()


class GlobalMetrics(BaseModel):
    reconnects_total: int = 0
    errors_total: int = 0
