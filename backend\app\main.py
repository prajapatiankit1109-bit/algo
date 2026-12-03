from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from .engine_manager import TradingManager
from .models import (
    AlgoStartRequest,
    AlgoStopRequest,
    ConfigUpdateRequest,
    DashboardResponse,
    FeedModeRequest,
    PairSelectRequest,
    PairSummary,
    ProcessCandleRequest,
    TradesResponse,
)

manager = TradingManager()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await manager.sync_all_live_pairs()
    yield
    await manager.stop_all()


app = FastAPI(
    title="EMA Crossover & Candlestick Pattern Algo Trading API",
    version="2.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/pairs", response_model=list[PairSummary])
def list_pairs() -> list[PairSummary]:
    return manager.list_pairs()


@app.post("/api/pairs/select", response_model=DashboardResponse)
async def select_pair(payload: PairSelectRequest) -> DashboardResponse:
    try:
        return await manager.select_pair(payload.symbol, payload.timeframe)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Market data sync failed: {exc}") from exc


@app.post("/api/market/sync", response_model=DashboardResponse)
async def sync_market(
    symbol: str | None = Query(default=None),
    replay: bool = Query(default=False),
) -> DashboardResponse:
    try:
        return await manager.sync_pair(symbol=symbol, force_replay=replay)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Live market fetch failed: {exc}") from exc


@app.get("/api/market/tick", response_model=DashboardResponse)
async def tick_market(symbol: str | None = Query(default=None)) -> DashboardResponse:
    try:
        return await manager.tick_pair(symbol=symbol)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Live tick fetch failed: {exc}") from exc


@app.post("/api/market/mode", response_model=DashboardResponse)
async def set_market_mode(payload: FeedModeRequest) -> DashboardResponse:
    try:
        return await manager.set_feed_mode(payload.feed_mode, symbol=payload.symbol)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Failed to switch market mode: {exc}") from exc


@app.get("/api/dashboard", response_model=DashboardResponse)
def get_dashboard(symbol: str | None = Query(default=None)) -> DashboardResponse:
    try:
        return manager.get_dashboard(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/algo/start")
async def start_algo(payload: AlgoStartRequest | None = None) -> dict[str, object]:
    symbol = payload.symbol if payload else None
    interval_ms = payload.stream_interval_ms if payload else 2000
    try:
        await manager.start_algo(stream_interval_ms=interval_ms, symbol=symbol)
        session = manager.get_session(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "symbol": session.profile.symbol,
        "algo_running": session.algo_running,
        "stream_interval_ms": session.stream_interval_ms,
        "dashboard": manager.get_dashboard(symbol),
    }


@app.post("/api/algo/stop")
async def stop_algo(payload: AlgoStopRequest | None = None) -> dict[str, object]:
    symbol = payload.symbol if payload else None
    try:
        await manager.stop_algo(symbol=symbol)
        session = manager.get_session(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "symbol": session.profile.symbol,
        "algo_running": session.algo_running,
        "dashboard": manager.get_dashboard(symbol),
    }


@app.post("/api/algo/config")
def update_config(payload: ConfigUpdateRequest) -> dict[str, object]:
    try:
        updated = manager.update_config(payload)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "config": updated,
        "dashboard": manager.get_dashboard(payload.symbol),
    }


@app.post("/api/candle/process")
async def process_candle(payload: ProcessCandleRequest | None = None) -> dict[str, object]:
    req = payload or ProcessCandleRequest(mode="next", count=1)
    symbol = req.symbol

    try:
        session = manager.get_session(symbol)
        if req.candle is not None:
            processed = manager.process_custom_candles([req.candle], symbol=symbol)
        elif req.candles is not None:
            if not req.candles:
                raise HTTPException(status_code=422, detail="candles list cannot be empty")
            processed = manager.process_custom_candles(req.candles, symbol=symbol)
        elif req.mode == "backtest":
            await manager.stop_algo(symbol=symbol)
            if session.feed_mode == "live":
                processed = await session.sync_live_market(force_replay=True)
            else:
                processed = manager.run_backtest(symbol=symbol)
        elif req.mode == "reset":
            await manager.stop_algo(symbol=symbol)
            if session.feed_mode == "live":
                processed = await session.sync_live_market(force_replay=True)
            else:
                manager.reset_to_warmup(symbol=symbol or manager.active_symbol)
                processed = []
        else:
            if session.feed_mode == "live":
                processed = await session.sync_live_market(force_replay=False)
            else:
                processed = manager.process_next(count=req.count, symbol=symbol)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Live market sync error: {exc}") from exc

    return {
        "processed_count": len(processed),
        "processed": processed,
        "dashboard": manager.get_dashboard(symbol),
    }


@app.get("/api/trades", response_model=TradesResponse)
def get_trades(symbol: str | None = Query(default=None)) -> TradesResponse:
    try:
        return manager.get_trades(symbol)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
