"""Runner for fetching A-share data, generating EMA crossover signals, and simulating trades."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import pandas as pd
    from a_stock_terminal.datasources.base import BaseDataSource
    from a_stock_terminal.strategies.my_strategy import MyStrategy

LOG_PATH = Path("a_stock_terminal/logs/runtime.log")
CONFIG_PATH = Path("a_stock_terminal/config/config.json")


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.FileHandler(LOG_PATH, encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


class SimpleBacktestEngine:
    """Very small backtest/dry-run engine for signal verification and demonstrations."""

    def __init__(self, initial_cash: float = 100000.0) -> None:
        self.initial_cash = initial_cash

    def run(self, dataframe: "pd.DataFrame") -> dict[str, Any]:
        cash = self.initial_cash
        position = 0.0
        entry_price = 0.0
        trades: list[dict[str, Any]] = []

        for _, candle in dataframe.iterrows():
            close_price = float(candle["close"])
            if candle.get("enter_long", 0) and position == 0.0:
                position = cash / close_price
                entry_price = close_price
                cash = 0.0
                trades.append(
                    {
                        "side": "buy",
                        "datetime": candle["datetime"],
                        "price": close_price,
                        "shares": position,
                    }
                )
            elif candle.get("exit_long", 0) and position > 0.0:
                cash = position * close_price
                trades.append(
                    {
                        "side": "sell",
                        "datetime": candle["datetime"],
                        "price": close_price,
                        "shares": position,
                        "pnl_pct": (close_price - entry_price) / entry_price,
                    }
                )
                position = 0.0
                entry_price = 0.0

        final_equity = cash if position == 0.0 else position * float(dataframe.iloc[-1]["close"])
        return {
            "initial_cash": self.initial_cash,
            "final_equity": final_equity,
            "return_pct": (final_equity - self.initial_cash) / self.initial_cash,
            "trades": trades,
        }


def load_config() -> dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def build_datasource(name: str) -> "BaseDataSource":
    from a_stock_terminal.datasources.akshare_data import AkshareDataSource
    from a_stock_terminal.datasources.tushare_data import TushareDataSource

    if name == "akshare":
        return AkshareDataSource()
    if name == "tushare":
        return TushareDataSource()
    raise ValueError(f"Unsupported data source: {name}")


def build_strategy(config: dict[str, Any], symbol: str) -> "MyStrategy":
    from a_stock_terminal.strategies.my_strategy import MyStrategy

    strategy = MyStrategy(config)
    strategy.dp = None
    strategy.wallets = None
    logger.info("Strategy initialized for symbol %s", symbol)
    return strategy


def print_signals(symbol: str, signals: "pd.DataFrame") -> None:
    for _, candle in signals.iterrows():
        if candle.get("enter_long", 0):
            logger.info("BUY  %s %s close=%.2f", symbol, candle["datetime"], candle["close"])
        if candle.get("exit_long", 0):
            logger.info("SELL %s %s close=%.2f", symbol, candle["datetime"], candle["close"])


def main() -> None:
    parser = argparse.ArgumentParser(description="A-share quant terminal powered by Freqtrade-style strategies.")
    parser.add_argument("--datasource", choices=["akshare", "tushare"], default="akshare")
    parser.add_argument("--symbol", default="000001.SZ")
    parser.add_argument("--start", default="2023-01-01")
    parser.add_argument("--end", default="2024-12-31")
    parser.add_argument("--interval", default="1d")
    parser.add_argument("--mode", choices=["backtest", "dry_run"], default="dry_run")
    args = parser.parse_args()

    try:
        import pandas as pd  # noqa: F401
    except ModuleNotFoundError as exc:
        raise SystemExit("Missing dependency: pandas. Please run `pip install -r a_stock_terminal/requirements.txt`.") from exc

    from a_stock_terminal.exchange.custom_exchange import CustomExchange

    config = load_config()
    datasource = build_datasource(args.datasource)
    exchange = CustomExchange(datasource)
    strategy = build_strategy(config, args.symbol)

    candles = exchange.fetch_ohlcv(
        symbol=args.symbol,
        start=args.start,
        end=args.end,
        interval=args.interval,
    )
    logger.info("Fetched %d candles from %s for %s", len(candles), args.datasource, args.symbol)

    candles = strategy.populate_indicators(candles, metadata={"pair": args.symbol})
    candles = strategy.populate_entry_trend(candles, metadata={"pair": args.symbol})
    candles = strategy.populate_exit_trend(candles, metadata={"pair": args.symbol})

    signal_rows = candles[(candles["enter_long"] == 1) | (candles["exit_long"] == 1)].copy()
    print_signals(args.symbol, signal_rows)

    for _, candle in signal_rows.iterrows():
        if candle["enter_long"] == 1:
            strategy.notify_signal("BUY", args.symbol, candle)
        if candle["exit_long"] == 1:
            strategy.notify_signal("SELL", args.symbol, candle)

    engine = SimpleBacktestEngine(initial_cash=float(config.get("dry_run_wallet", 100000)))
    result = engine.run(candles)

    logger.info("Mode: %s", args.mode)
    logger.info("Initial cash: %.2f", result["initial_cash"])
    logger.info("Final equity: %.2f", result["final_equity"])
    logger.info("Return: %.2f%%", result["return_pct"] * 100)
    logger.info("Trades: %d", len(result["trades"]))

    if result["trades"]:
        logger.info("Trade details:")
        for trade in result["trades"]:
            logger.info("%s", trade)


if __name__ == "__main__":
    main()
