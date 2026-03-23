"""Example EMA crossover strategy for A-share datasets."""

from __future__ import annotations

from typing import Any

import pandas as pd
from pandas import DataFrame

from a_stock_terminal.utils.notify import FeishuNotifier
from freqtrade.strategy import IStrategy


class MyStrategy(IStrategy):
    """Simple EMA20 / EMA50 crossover strategy compatible with Freqtrade strategy loading."""

    INTERFACE_VERSION = 3
    timeframe = "1d"
    can_short = False
    startup_candle_count = 50
    minimal_roi = {"0": 0.05}
    stoploss = -0.08
    trailing_stop = False
    process_only_new_candles = True

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.notifier = FeishuNotifier()

    @staticmethod
    def build_indicators(dataframe: DataFrame) -> DataFrame:
        """Compute EMA indicators and boolean crossover signals for standalone runner usage."""
        frame = dataframe.copy()
        frame["ema20"] = frame["close"].ewm(span=20, adjust=False).mean()
        frame["ema50"] = frame["close"].ewm(span=50, adjust=False).mean()
        frame["buy_signal"] = (frame["ema20"] > frame["ema50"]) & (
            frame["ema20"].shift(1) <= frame["ema50"].shift(1)
        )
        frame["sell_signal"] = (frame["ema20"] < frame["ema50"]) & (
            frame["ema20"].shift(1) >= frame["ema50"].shift(1)
        )
        return frame

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return self.build_indicators(dataframe)

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[:, "enter_long"] = 0
        dataframe.loc[:, "enter_tag"] = None
        dataframe.loc[dataframe["buy_signal"], ["enter_long", "enter_tag"]] = (1, "ema20_cross_up_ema50")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[:, "exit_long"] = 0
        dataframe.loc[:, "exit_tag"] = None
        dataframe.loc[dataframe["sell_signal"], ["exit_long", "exit_tag"]] = (1, "ema20_cross_down_ema50")
        return dataframe

    def notify_signal(self, signal_type: str, symbol: str, candle: pd.Series) -> None:
        """Send a Feishu alert for buy/sell signal generation."""
        text = (
            f"A股策略信号\n"
            f"标的: {symbol}\n"
            f"信号: {signal_type}\n"
            f"时间: {pd.to_datetime(candle['datetime'])}\n"
            f"价格: {candle['close']:.2f}"
        )
        self.notifier.send_text(text)
