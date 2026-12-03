# AlgoPulse v6 — Multi-Pair Algorithmic Trading Bot & Live TradingView Terminal

Full-stack algorithmic trading system implementing the exact Pine Script v6 **EMA Crossover + Candlestick Pattern (Hammer / Inverted Hammer / Marubozu)** strategy with a Python FastAPI backend, **live market feeds** (Binance Spot & Yahoo Finance), and a React + Tailwind CSS **TradingView-style** dark-mode terminal.

## Strategy Specification

- **Indicators**: Fast EMA (default `9`) and Slow EMA (default `15`) on close prices (SMA-seeded `ta.ema` behavior).
- **Risk & Sizing**:
  - Risk per trade: `1.0%` of equity
  - Risk-Reward Ratio: `2.0`
  - Quantity step: `0.01` (floored to step)
  - Initial Capital: `$1,000` USD (live editable)
  - Pyramiding: `0` (max 1 open position at a time)
- **Crossover State Machine**:
  - Bullish crossover (`EMA(fast)` crosses above `EMA(slow)`): `waitBuy = true`, `waitSell = false`.
  - Bearish crossover (`EMA(fast)` crosses below `EMA(slow)`): `waitSell = true`, `waitBuy = false`.
- **Confirmed Candle Patterns** (excluding the exact crossover bar):
  - **Hammer**: `lowerWick >= safeBody * 2` and `upperWick <= safeBody * 0.5`
  - **Inverted Hammer**: `upperWick >= safeBody * 2` and `lowerWick <= safeBody * 0.5`
  - **Marubozu**: `body / candleRange >= 0.85`, `upperWick / candleRange <= 0.08`, `lowerWick / candleRange <= 0.08`
- **Entries & Exits**:
  - **Buy Signal**: `waitBuy` is true, green candle (`close > open`), matches any of the 3 patterns, and no crossover on this bar. Resets `waitBuy = false`. If flat and `(close - low) > minTick`, enters **LONG** with `stopLoss = low`, `target = entry + (entry - stopLoss) * rr`.
  - **Sell Signal**: `waitSell` is true, red candle (`close < open`), matches any of the 3 patterns, and no crossover on this bar. Resets `waitSell = false`. If flat and `(high - close) > minTick`, enters **SHORT** with `stopLoss = high`, `target = entry - (stopLoss - entry) * rr`.
  - **Auto SL/TP Monitoring**: Evaluates Stop Loss and Take Profit hits on subsequent bars and live market ticks, updating equity, realized PnL, win rate, and trade logs.

## Supported Markets & Timeframes

- **Crypto (Binance Spot)**: `ETH/USDT`, `BTC/USDT`, `SOL/USDT`, `BNB/USDT`
- **Forex & Commodities (Yahoo Finance)**: `EUR/USD`, `XAU/USD`
- **Timeframes**: `1m`, `5m`, `15m`, `1h`, `4h`
- **Modes**: Live Market feed (with 1.5s live Bid/Ask & forming candle ticks) or Simulated offline replay/backtest mode.

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app & REST endpoints + CORS
│   │   ├── strategy.py        # Exact Pine Script v6 strategy engine
│   │   ├── engine_manager.py  # Multi-pair session manager & live streamer
│   │   ├── live_feed.py       # Binance Spot & Yahoo Finance live market feed
│   │   ├── market_data.py     # Multi-pair profiles & simulated OHLCV generator
│   │   └── models.py          # Pydantic schemas
│   ├── tests/
│   │   ├── test_strategy.py   # Strategy rule, sizing & live tick unit tests
│   │   └── test_api.py        # FastAPI multi-pair REST endpoint tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── LiveTickerStrip.jsx
│   │   │   ├── KpiBar.jsx
│   │   │   ├── ControlsPanel.jsx
│   │   │   ├── WatchlistSidebar.jsx
│   │   │   ├── TradingChart.jsx
│   │   │   ├── OpenPositionCard.jsx
│   │   │   └── TradeHistoryTable.jsx
│   │   ├── App.jsx
│   │   ├── api.js
│   │   └── index.css
│   ├── package.json
│   └── vite.config.js
├── .gitignore
└── README.md
```

---

## Setup & Run Instructions

### 1. Start the Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Run backend tests:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### 2. Start the Frontend (React + Vite + Tailwind CSS)

In a second terminal:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

*(If your backend runs on another port, set `VITE_API_TARGET=http://127.0.0.1:<port>` before `npm.cmd run dev`.)*

Open **http://localhost:5173** in your browser.

---

## REST API Endpoints

- `GET /api/pairs` — Summary list of all 6 trading pairs
- `POST /api/pairs/select` — Switch active symbol and/or timeframe (`1m`, `5m`, `15m`, `1h`, `4h`)
- `GET /api/dashboard` — Full dashboard snapshot (ticker, KPIs, config, candles + EMAs, forming candle, signals, open position, trades)
- `POST /api/market/sync` — Sync live closed OHLCV bars & current market price
- `GET /api/market/tick` — Fast live quote refresh (Last, Bid, Ask, 24h High/Low, forming candle, live SL/TP)
- `POST /api/market/mode` — Switch between `live` and `simulated` feed modes
- `POST /api/algo/start` — Start automated algo streaming
- `POST /api/algo/stop` — Stop automated algo streaming
- `POST /api/algo/config` — Update `initial_capital`, `fast_ema`, `slow_ema`, `risk_pct`, `rr`, `qty_step`
- `POST /api/candle/process` — Process custom `{ candle }` / `{ candles }`, or run `{ mode: "next" | "backtest" | "reset" }`
- `GET /api/trades` — Trade history log and performance summary
