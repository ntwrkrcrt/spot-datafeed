from typing import Optional

from pydantic import BaseModel, Field


class SymbolHealth(BaseModel):
    symbol: str = Field(..., description="Trading pair symbol")
    last_message_age: float = Field(..., description="Age of last message in seconds")
    messages_total: int = Field(..., description="Total messages received")
    lag_seconds: Optional[float] = Field(None, description="Current lag in seconds")


class UnhealthySymbol(BaseModel):
    symbol: str = Field(..., description="Trading pair symbol")
    reason: str = Field(..., description="Reason why symbol is unhealthy")


class HealthResponse(BaseModel):
    status: str = Field(..., description="Health status")
    healthy_symbols: list[SymbolHealth] = Field(
        default_factory=list, description="List of healthy symbols"
    )
    unhealthy_symbols: list[UnhealthySymbol] = Field(
        default_factory=list, description="List of unhealthy symbols"
    )
    timestamp: float = Field(..., description="Unix timestamp of the check")
