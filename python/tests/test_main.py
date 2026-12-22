import sys
from datetime import datetime, timezone

import pytest

import main


@pytest.mark.parametrize(
    "arguments",
    [
        ["research", "--product", "../../elsewhere"],
        ["research", "--product", "BTC/USD"],
        ["crypto", "--product", ".."],
        ["research", "--days", "454"],
        ["markets", "--until", "2999-01-01"],
        ["slow", "--until", "2999-01-01"],
    ],
)
def test_bad_arguments_stop_before_anything_is_loaded(monkeypatch, arguments):
    def load(*_, **__):
        raise AssertionError("should not load prices")

    monkeypatch.setattr(main, "load_hourly_prices", load)
    monkeypatch.setattr(main, "load_daily_prices", load)
    monkeypatch.setattr(main, "load_cash_growth", load)
    monkeypatch.setattr(sys, "argv", ["main.py", *arguments])
    with pytest.raises(SystemExit) as stopped:
        main.main()
    assert stopped.value.code == 2


def test_until_includes_the_named_day(monkeypatch, tmp_path):
    ends = []

    def load(product, days, folder, now):
        ends.append(now)
        return [], 0

    monkeypatch.setattr(main, "load_hourly_prices", load)
    main.load_crypto("BTC-USD", 455, tmp_path, main.utc_day("2022-12-21"))
    assert ends == [datetime(2022, 12, 22, tzinfo=timezone.utc)]
