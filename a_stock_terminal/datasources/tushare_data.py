"""TuShare implementation of the BaseDataSource contract."""

from __future__ import annotations

import os

import pandas as pd

from a_stock_terminal.datasources.base import BaseDataSource


class TushareDataSource(BaseDataSource):
    """Fetch A-share candles from TuShare Pro using a token from env or constructor."""

    name = "tushare"

    def __init__(self, token: str | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self.token = token or os.getenv("TUSHARE_TOKEN")
        if not self.token:
            raise ValueError("TUSHARE_TOKEN is required for TushareDataSource.")

    def fetch_ohlcv(self, symbol: str, start: str, end: str, interval: str) -> pd.DataFrame:
        cache_file = self.cache_path(symbol, start, end, interval)
        if cache_file.exists():
            return self.normalize_ohlcv(pd.read_csv(cache_file))

        if interval != "1d":
            raise ValueError("This sample TushareDataSource currently supports only daily candles (interval='1d').")

        try:
            import tushare as ts
        except ImportError as exc:  # pragma: no cover - dependency is optional at runtime
            raise ImportError("TuShare is required for TushareDataSource. Install it via `pip install tushare`.") from exc

        ts.set_token(self.token)
        pro = ts.pro_api()
        raw = pro.daily(
            ts_code=self._normalize_symbol(symbol),
            start_date=start.replace("-", ""),
            end_date=end.replace("-", ""),
        )
        frame = pd.DataFrame(
            {
                "datetime": pd.to_datetime(raw["trade_date"], format="%Y%m%d"),
                "open": raw["open"],
                "high": raw["high"],
                "low": raw["low"],
                "close": raw["close"],
                "volume": raw["vol"],
            }
        )

        normalized = self.normalize_ohlcv(frame)
        normalized.to_csv(cache_file, index=False)
        return normalized

    @staticmethod
    def _normalize_symbol(symbol: str) -> str:
        if symbol.endswith((".SZ", ".SH", ".BJ")):
            return symbol
        raise ValueError("TuShare symbols must include exchange suffix, e.g. '000001.SZ'.")
