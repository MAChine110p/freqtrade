"""AKShare implementation of the BaseDataSource contract."""

from __future__ import annotations

import pandas as pd

from a_stock_terminal.datasources.base import BaseDataSource


class AkshareDataSource(BaseDataSource):
    """Fetch daily or intraday A-share candles through AKShare."""

    name = "akshare"

    def fetch_ohlcv(self, symbol: str, start: str, end: str, interval: str) -> pd.DataFrame:
        cache_file = self.cache_path(symbol, start, end, interval)
        if cache_file.exists():
            return self.normalize_ohlcv(pd.read_csv(cache_file))

        try:
            import akshare as ak
        except ImportError as exc:  # pragma: no cover - dependency is optional at runtime
            raise ImportError("AKShare is required for AkshareDataSource. Install it via `pip install akshare`.") from exc

        period_map = {
            "1d": "daily",
            "1w": "weekly",
            "1m": "monthly",
        }
        adjust = "qfq"

        if interval in period_map:
            raw = ak.stock_zh_a_hist(
                symbol=self._normalize_symbol(symbol),
                period=period_map[interval],
                start_date=start.replace("-", ""),
                end_date=end.replace("-", ""),
                adjust=adjust,
            )
            frame = pd.DataFrame(
                {
                    "datetime": pd.to_datetime(raw["日期"]),
                    "open": raw["开盘"],
                    "high": raw["最高"],
                    "low": raw["最低"],
                    "close": raw["收盘"],
                    "volume": raw["成交量"],
                }
            )
        else:
            raw = ak.stock_zh_a_hist_min_em(
                symbol=self._normalize_symbol(symbol),
                period=self._normalize_interval(interval),
                start_date=f"{start} 09:30:00",
                end_date=f"{end} 15:00:00",
                adjust=adjust,
            )
            frame = pd.DataFrame(
                {
                    "datetime": pd.to_datetime(raw["时间"]),
                    "open": raw["开盘"],
                    "high": raw["最高"],
                    "low": raw["最低"],
                    "close": raw["收盘"],
                    "volume": raw["成交量"],
                }
            )

        normalized = self.normalize_ohlcv(frame)
        normalized.to_csv(cache_file, index=False)
        return normalized

    @staticmethod
    def _normalize_symbol(symbol: str) -> str:
        return symbol.split(".")[0]

    @staticmethod
    def _normalize_interval(interval: str) -> str:
        mapping = {"1m": "1", "5m": "5", "15m": "15", "30m": "30", "60m": "60"}
        if interval not in mapping:
            raise ValueError(f"AKShare does not support interval: {interval}")
        return mapping[interval]
