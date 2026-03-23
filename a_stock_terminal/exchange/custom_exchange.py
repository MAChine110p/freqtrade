"""Custom exchange facade bridging Freqtrade-style consumers with pluggable data sources."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from a_stock_terminal.datasources.base import BaseDataSource


@dataclass
class CandleRequest:
    """Simple candle request descriptor."""

    symbol: str
    start: str
    end: str
    interval: str = "1d"


class CustomExchange:
    """Minimal exchange abstraction that delegates OHLCV requests to a data source."""

    def __init__(self, datasource: BaseDataSource) -> None:
        self.datasource = datasource

    def fetch_ohlcv(self, symbol: str, start: str, end: str, interval: str = "1d") -> pd.DataFrame:
        """Return normalized OHLCV candles for a symbol and time range."""
        return self.datasource.fetch_ohlcv(symbol=symbol, start=start, end=end, interval=interval)

    def get_historic_ohlcv(self, request: CandleRequest) -> pd.DataFrame:
        """Freqtrade-like helper for callers that prefer request objects."""
        return self.fetch_ohlcv(
            symbol=request.symbol,
            start=request.start,
            end=request.end,
            interval=request.interval,
        )
