"""Base abstractions for pluggable A-share market data sources."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import pandas as pd


class BaseDataSource(ABC):
    """Abstract market data source interface used by the custom exchange layer."""

    name: str = "base"

    def __init__(self, cache_dir: str | Path = "a_stock_terminal/data/historical") -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    @abstractmethod
    def fetch_ohlcv(
        self,
        symbol: str,
        start: str,
        end: str,
        interval: str,
    ) -> pd.DataFrame:
        """
        Fetch OHLCV candles.

        Implementations must return a DataFrame with columns:
        `datetime`, `open`, `high`, `low`, `close`, `volume`.
        """

    def cache_path(self, symbol: str, start: str, end: str, interval: str) -> Path:
        """Return a deterministic on-disk cache path for a data request."""
        safe_symbol = symbol.replace("/", "_").replace(":", "_")
        filename = f"{self.name}_{safe_symbol}_{interval}_{start}_{end}.csv"
        return self.cache_dir / filename

    @staticmethod
    def normalize_ohlcv(frame: pd.DataFrame) -> pd.DataFrame:
        """Normalize and validate the canonical OHLCV output schema."""
        required = ["datetime", "open", "high", "low", "close", "volume"]
        missing = [column for column in required if column not in frame.columns]
        if missing:
            raise ValueError(f"OHLCV data missing columns: {missing}")

        normalized = frame.loc[:, required].copy()
        normalized["datetime"] = pd.to_datetime(normalized["datetime"])
        for column in ["open", "high", "low", "close", "volume"]:
            normalized[column] = pd.to_numeric(normalized[column], errors="coerce")

        normalized = normalized.dropna().sort_values("datetime").reset_index(drop=True)
        return normalized
