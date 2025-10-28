from core.utils.formater import (
    _escape_label_value,
    _format_metric_line,
    format_metrics_prometheus,
)
from models import SymbolMetrics


class TestEscapeLabelValue:
    def test_escape_backslash(self):
        result = _escape_label_value("path\\to\\file")
        assert result == "path\\\\to\\\\file"

    def test_escape_newline(self):
        result = _escape_label_value("line1\nline2")
        assert result == "line1\\nline2"

    def test_escape_quote(self):
        result = _escape_label_value('value with "quotes"')
        assert result == 'value with \\"quotes\\"'

    def test_escape_all_special_chars(self):
        result = _escape_label_value('path\\file\nwith "quotes"')
        assert result == 'path\\\\file\\nwith \\"quotes\\"'

    def test_no_special_chars(self):
        result = _escape_label_value("normal_value")
        assert result == "normal_value"


class TestFormatMetricLine:
    def test_format_metric_without_labels(self):
        result = _format_metric_line("test_metric", 42.0)
        assert result == "test_metric 42.000000"

    def test_format_metric_with_labels(self):
        labels = {"symbol": "BTCUSDT", "type": "trade"}
        result = _format_metric_line("test_metric", 42.0, labels)
        assert result == 'test_metric{symbol="BTCUSDT",type="trade"} 42.000000'

    def test_format_metric_with_none_value(self):
        result = _format_metric_line("test_metric", None)
        assert result == "test_metric NaN"

    def test_format_metric_with_int_value(self):
        result = _format_metric_line("test_metric", 100)
        assert result == "test_metric 100"

    def test_format_metric_with_zero(self):
        result = _format_metric_line("test_metric", 0.0)
        assert result == "test_metric 0.000000"

    def test_format_metric_with_negative(self):
        result = _format_metric_line("test_metric", -5.5)
        assert result == "test_metric -5.500000"

    def test_format_metric_label_escaping(self):
        labels = {"message": 'error with "quotes"'}
        result = _format_metric_line("test_metric", 1.0, labels)
        assert 'message="error with \\"quotes\\""' in result


class TestFormatMetricsPrometheus:
    def test_format_empty_metrics(self):
        result = format_metrics_prometheus({})

        assert "# HELP data_messages_total" in result
        assert "# TYPE data_messages_total counter" in result
        assert "# HELP data_lag_seconds" in result
        assert "# TYPE data_lag_seconds gauge" in result
        assert "# HELP reconnects_total" in result
        assert "# TYPE reconnects_total counter" in result
        assert "# HELP errors_total" in result
        assert "# TYPE errors_total counter" in result
        assert "reconnects_total 0" in result
        assert "errors_total 0" in result

    def test_format_single_symbol_metrics(self):
        metrics = {
            "btcusdt": SymbolMetrics(
                symbol="BTCUSDT",
                messages_total=100,
                reconnects_total=2,
                errors_total=1,
                last_message_time=1672531200.0,
                lag_seconds=0.5,
            )
        }

        result = format_metrics_prometheus(metrics)

        assert 'data_messages_total{symbol="BTCUSDT"} 100' in result
        assert 'data_lag_seconds{symbol="BTCUSDT"} 0.500000' in result
        assert "reconnects_total 2" in result
        assert "errors_total 1" in result

    def test_format_multiple_symbols_metrics(self):
        metrics = {
            "btcusdt": SymbolMetrics(
                symbol="BTCUSDT",
                messages_total=100,
                reconnects_total=2,
                errors_total=1,
                last_message_time=1672531200.0,
                lag_seconds=0.5,
            ),
            "ethusdt": SymbolMetrics(
                symbol="ETHUSDT",
                messages_total=200,
                reconnects_total=1,
                errors_total=0,
                last_message_time=1672531250.0,
                lag_seconds=0.3,
            ),
        }

        result = format_metrics_prometheus(metrics)

        assert 'data_messages_total{symbol="BTCUSDT"} 100' in result
        assert 'data_messages_total{symbol="ETHUSDT"} 200' in result
        assert 'data_lag_seconds{symbol="BTCUSDT"} 0.500000' in result
        assert 'data_lag_seconds{symbol="ETHUSDT"} 0.300000' in result
        assert "reconnects_total 3" in result  # 2 + 1
        assert "errors_total 1" in result  # 1 + 0

    def test_format_metrics_with_null_lag(self):
        metrics = {
            "btcusdt": SymbolMetrics(
                symbol="BTCUSDT",
                messages_total=100,
                reconnects_total=0,
                errors_total=0,
                last_message_time=None,
                lag_seconds=None,
            )
        }

        result = format_metrics_prometheus(metrics)

        assert 'data_messages_total{symbol="BTCUSDT"} 100' in result
        assert 'data_lag_seconds{symbol="BTCUSDT"} NaN' in result

    def test_format_metrics_sorted_by_symbol(self):
        metrics = {
            "ethusdt": SymbolMetrics(symbol="ETHUSDT", messages_total=200),
            "btcusdt": SymbolMetrics(symbol="BTCUSDT", messages_total=100),
            "bnbusdt": SymbolMetrics(symbol="BNBUSDT", messages_total=50),
        }

        result = format_metrics_prometheus(metrics)

        btc_pos = result.find('symbol="BTCUSDT"')
        bnb_pos = result.find('symbol="BNBUSDT"')
        eth_pos = result.find('symbol="ETHUSDT"')

        assert bnb_pos < btc_pos < eth_pos

    def test_format_metrics_ends_with_newline(self):
        result = format_metrics_prometheus({})
        assert result.endswith("\n")

    def test_format_metrics_structure(self):
        metrics = {
            "btcusdt": SymbolMetrics(
                symbol="BTCUSDT",
                messages_total=100,
                reconnects_total=2,
                errors_total=1,
                lag_seconds=0.5,
            )
        }

        result = format_metrics_prometheus(metrics)
        lines = result.strip().split("\n")

        help_lines = [l for l in lines if l.startswith("# HELP")]
        type_lines = [l for l in lines if l.startswith("# TYPE")]
        metric_lines = [l for l in lines if not l.startswith("#")]

        assert len(help_lines) == 4
        assert len(type_lines) == 4
        assert len(metric_lines) > 0

    def test_format_metrics_aggregates_totals_correctly(self):
        metrics = {
            "btcusdt": SymbolMetrics(
                symbol="BTCUSDT",
                reconnects_total=5,
                errors_total=3,
            ),
            "ethusdt": SymbolMetrics(
                symbol="ETHUSDT",
                reconnects_total=7,
                errors_total=2,
            ),
            "bnbusdt": SymbolMetrics(
                symbol="BNBUSDT",
                reconnects_total=1,
                errors_total=0,
            ),
        }

        result = format_metrics_prometheus(metrics)

        assert "reconnects_total 13" in result  # 5 + 7 + 1
        assert "errors_total 5" in result  # 3 + 2 + 0
