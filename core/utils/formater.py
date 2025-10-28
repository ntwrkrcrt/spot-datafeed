from typing import Dict, Optional

from models import SymbolMetrics


def _escape_label_value(value: str) -> str:
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


def _format_metric_line(
    name: str, value: Optional[float], labels: Dict[str, str] | None = None
) -> str:
    label_suffix = ""
    if labels:
        formatted_labels = ",".join(
            f'{key}="{_escape_label_value(str(val))}"' for key, val in labels.items()
        )
        label_suffix = f"{{{formatted_labels}}}"

    if value is None:
        value_repr = "NaN"
    elif isinstance(value, float):
        value_repr = f"{value:.6f}"
    else:
        value_repr = str(value)

    return f"{name}{label_suffix} {value_repr}"


def format_metrics_prometheus(symbol_metrics: Dict[str, SymbolMetrics]) -> str:
    lines = []

    lines.append(
        "# HELP data_messages_total Total number of messages received per symbol"
    )
    lines.append("# TYPE data_messages_total counter")
    for symbol, metrics in sorted(symbol_metrics.items()):
        lines.append(
            _format_metric_line(
                "data_messages_total",
                metrics.messages_total,
                {"symbol": symbol.upper()},
            )
        )

    lines.append("# HELP data_lag_seconds Current processing lag in seconds per symbol")
    lines.append("# TYPE data_lag_seconds gauge")
    for symbol, metrics in sorted(symbol_metrics.items()):
        lines.append(
            _format_metric_line(
                "data_lag_seconds",
                metrics.lag_seconds,
                {"symbol": symbol.upper()},
            )
        )

    total_reconnects = sum(
        metrics.reconnects_total for metrics in symbol_metrics.values()
    )
    lines.append("# HELP reconnects_total Total number of WebSocket reconnects")
    lines.append("# TYPE reconnects_total counter")
    lines.append(_format_metric_line("reconnects_total", total_reconnects))

    total_errors = sum(metrics.errors_total for metrics in symbol_metrics.values())
    lines.append("# HELP errors_total Total number of processing errors")
    lines.append("# TYPE errors_total counter")
    lines.append(_format_metric_line("errors_total", total_errors))

    return "\n".join(lines) + "\n"
