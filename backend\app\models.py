from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, model_validator


class StrategyConfig(BaseModel):
    """Configuration matching the Pine Script v6 strategy inputs."""

    fast_ema: int = Field(default=9, ge=1, le=500, description="Fast EMA length on close")
    slow_ema: int = Field(default=15, ge=2, le=1000, description="Slow EMA length on close")
    risk_pct: float = Field(default=1.0, gt=0.0, le=100.0, description="Risk per trade (%)")
    rr: float = Field(default=2.0, gt=0.0, le=50.0, description="Risk-Reward ratio")
    qty_step: float = Field(default=0.01, gt=0.0, description="Minimum quantity step")
    initial_capital: float = Field(default=1000.0, gt=0.0, description="Initial capital in USD")
    min_tick: float = Field(default=0.01, gt=0.0, description="Instrument minimum tick size")

    @model_validator(mode="after")
    def validate_ema_lengths(self) -> "StrategyConfig":
        if self.fast_ema >= self.slow_ema:
            raise ValueError("fast_ema must be strictly less than slow_ema")
        return self


class ConfigUpdateRequest(BaseModel):
    """Partial or full config update payload."""

    symbol: str | None = None
    fast_ema: int | None = Field(default=None, ge=1, le=500)
    slow_ema: int | None = Field(default=None, ge=2, le=1000)
    risk_pct: float | None = Field(default=None, gt=0.0, le=100.0)
    rr: float | None = Field(default=None, gt=0.0, le=50.0)
    qty_step: float | None = Field(default=None, gt=0.0)
    initial_capital: float | None = Field(default=None, gt=0.0)
    min_tick: float | None = Field(default=None, gt=0.0)


class PairSummary(BaseModel):
    """Summary card for each trading pair in the watchlist."""

    symbol: str
    display_name: str
    category: str
    timeframe: str
    price_decimals: int
    feed_mode: Literal["live", "simulated"] = "simulated"
    market_source: str = "Simulated"
    last_price: float | None
    change_pct: float
    algo_running: bool
    equity: float
    realized_pnl: float
    win_rate: float
    total_trades: int
    open_position_side: Literal["LONG", "SHORT"] | None = None
    wait_buy: bool
    wait_sell: bool


class CandleInput(BaseModel):
    """Raw OHLCV candle input."""

    timestamp: int = Field(description="Unix timestamp in seconds")
    open: float = Field(gt=0.0)
    high: float = Field(gt=0.0)
    low: float = Field(gt=0.0)
    close: float = Field(gt=0.0)
    volume: float = Field(default=0.0, ge=0.0)

    @model_validator(mode="after")
    def validate_ohlc(self) -> "CandleInput":
        if self.high < max(self.open, self.close):
            raise ValueError("high must be >= max(open, close)")
        if self.low > min(self.open, self.close):
            raise ValueError("low must be <= min(open, close)")
        return self


class ProcessedCandle(BaseModel):
    """Candle enriched with EMA values, pattern detection, and crossover markers."""

    bar_index: int
    timestamp: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    ema_fast: float | None = None
    ema_slow: float | None = None
    pattern: Literal["Hammer", "Inverted Hammer", "Marubozu"] | None = None
    crossover: Literal["BULLISH", "BEARISH"] | None = None
    signal: Literal["BUY", "SELL"] | None = None


class SignalEvent(BaseModel):
    """Buy/Sell or crossover signal marker for chart and event log."""

    bar_index: int
    timestamp: int
    type: Literal["BUY", "SELL"]
    price: float
    pattern: Literal["Hammer", "Inverted Hammer", "Marubozu"]
    executed: bool
    reason: str | None = None


class Position(BaseModel):
    """Currently open LONG or SHORT position (Pyramiding = 0 -> max 1)."""

    id: int
    side: Literal["LONG", "SHORT"]
    entry_price: float
    stop_loss: float
    target: float
    qty: float
    entry_bar: int
    entry_timestamp: int
    pattern: Literal["Hammer", "Inverted Hammer", "Marubozu"]
    unrealized_pnl: float = 0.0
    unrealized_pnl_pct: float = 0.0


class TradeRecord(BaseModel):
    """Completed trade record."""

    id: int
    side: Literal["LONG", "SHORT"]
    entry_price: float
    exit_price: float
    stop_loss: float
    target: float
    qty: float
    entry_bar: int
    exit_bar: int
    entry_timestamp: int
    exit_timestamp: int
    exit_reason: Literal["TP", "SL"]
    pattern: Literal["Hammer", "Inverted Hammer", "Marubozu"]
    pnl: float
    pnl_pct: float
    equity_after: float


class MarketTicker(BaseModel):
    """Real-time market quote & 24h statistics."""

    symbol: str
    last_price: float
    bid_price: float | None = None
    ask_price: float | None = None
    high_24h: float | None = None
    low_24h: float | None = None
    change_24h_pct: float | None = None
    volume_24h: float | None = None
    updated_at: int


class DashboardResponse(BaseModel):
    """Complete snapshot returned by GET /api/dashboard."""

    symbol: str
    display_name: str
    category: str
    timeframe: str
    price_decimals: int
    feed_mode: Literal["live", "simulated"] = "simulated"
    market_source: str = "Simulated"
    last_updated_ts: int | None = None
    forming_candle: CandleInput | None = None
    ticker: MarketTicker | None = None
    change_pct: float
    algo_running: bool
    stream_interval_ms: int
    config: StrategyConfig
    equity: float
    total_equity: float
    realized_pnl: float
    unrealized_pnl: float
    win_rate: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    wait_buy: bool
    wait_sell: bool
    last_price: float | None
    candles_processed: int
    open_position: Position | None
    candles: list[ProcessedCandle]
    signals: list[SignalEvent]
    trades: list[TradeRecord]
    available_pairs: list[PairSummary] = Field(default_factory=list)


class FeedModeRequest(BaseModel):
    """Switch between real-time market feed and simulated data."""

    feed_mode: Literal["live", "simulated"]
    symbol: str | None = None


class TradesResponse(BaseModel):
    """Response returned by GET /api/trades."""

    symbol: str
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    realized_pnl: float
    equity: float
    trades: list[TradeRecord]


class PairSelectRequest(BaseModel):
    """Select active symbol and/or timeframe."""

    symbol: str
    timeframe: Literal["1m", "5m", "15m", "1h", "4h"] | None = None


class AlgoStartRequest(BaseModel):
    """Optional parameters for POST /api/algo/start."""

    symbol: str | None = None
    stream_interval_ms: int = Field(default=1500, ge=250, le=30000)


class AlgoStopRequest(BaseModel):
    """Optional parameters for POST /api/algo/stop."""

    symbol: str | None = None


class ProcessCandleRequest(BaseModel):
    """Flexible payload for POST /api/candle/process."""

    symbol: str | None = None
    mode: Literal["next", "backtest", "reset", "candle", "candles"] | None = None
    count: int = Field(default=1, ge=1, le=500)
    candle: CandleInput | None = None
    candles: list[CandleInput] | None = None
