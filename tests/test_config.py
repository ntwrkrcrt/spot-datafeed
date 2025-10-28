from config import Settings


class TestSettings:
    def test_get_symbols_list_single(self, monkeypatch):
        monkeypatch.setenv("SYMBOLS", "btcusdt")
        settings = Settings()

        symbols = settings.get_symbols_list()

        assert symbols == ["btcusdt"]

    def test_get_symbols_list_multiple(self, monkeypatch):
        monkeypatch.setenv("SYMBOLS", "btcusdt,ethusdt,bnbusdt")
        settings = Settings()

        symbols = settings.get_symbols_list()

        assert symbols == ["btcusdt", "ethusdt", "bnbusdt"]

    def test_get_symbols_list_with_spaces(self, monkeypatch):
        monkeypatch.setenv("SYMBOLS", "btcusdt, ethusdt , bnbusdt")
        settings = Settings()

        symbols = settings.get_symbols_list()

        assert symbols == ["btcusdt", "ethusdt", "bnbusdt"]

    def test_get_symbols_list_empty_values(self, monkeypatch):
        monkeypatch.setenv("SYMBOLS", "btcusdt,,ethusdt,")
        settings = Settings()

        symbols = settings.get_symbols_list()

        assert symbols == ["btcusdt", "ethusdt"]

    def test_get_symbols_list_only_commas(self, monkeypatch):
        monkeypatch.setenv("SYMBOLS", ",,,")
        settings = Settings()

        symbols = settings.get_symbols_list()

        assert symbols == []

    def test_settings_case_insensitive(self, monkeypatch):
        monkeypatch.setenv("symbols", "btcusdt")
        monkeypatch.setenv("log_level", "debug")

        settings = Settings()

        assert settings.symbols == "btcusdt"
        assert settings.log_level == "debug"
