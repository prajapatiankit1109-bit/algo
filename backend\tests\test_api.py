from fastapi.testclient import TestClient

from app.main import app, manager


client = TestClient(app)


def setup_function():
    manager.reset_to_warmup()


def test_dashboard_and_trades_endpoints():
    res = client.get("/api/dashboard")
    assert res.status_code == 200
    data = res.json()
    assert data["symbol"] == "ETH/USDT"
    assert data["algo_running"] is False
    assert data["config"]["fast_ema"] == 9
    assert data["config"]["slow_ema"] == 15
    assert data["candles_processed"] == 72
    assert len(data["candles"]) == 72
    assert len(data["available_pairs"]) == 6
    assert data["total_trades"] >= 1

    trades_res = client.get("/api/trades")
    assert trades_res.status_code == 200
    trades_data = trades_res.json()
    assert trades_data["total_trades"] == data["total_trades"]


def test_pairs_selection_and_isolated_state():
    pairs_res = client.get("/api/pairs")
    assert pairs_res.status_code == 200
    pairs = {p["symbol"]: p for p in pairs_res.json()}
    assert {"ETH/USDT", "BTC/USDT", "SOL/USDT", "BNB/USDT", "EUR/USD", "XAU/USD"}.issubset(pairs)
    assert pairs["EUR/USD"]["price_decimals"] == 4

    # Switch to BTC/USDT on 1h timeframe and run backtest
    sel = client.post("/api/pairs/select", json={"symbol": "BTC/USDT", "timeframe": "1h"})
    assert sel.status_code == 200
    btc = sel.json()
    assert btc["symbol"] == "BTC/USDT"
    assert btc["timeframe"] == "1h"

    bt = client.post("/api/candle/process", json={"symbol": "BTC/USDT", "mode": "backtest"})
    assert bt.status_code == 200
    assert bt.json()["dashboard"]["candles_processed"] == 160
    assert bt.json()["dashboard"]["total_trades"] >= 3

    # Verify ETH/USDT remained isolated at 72 warmup bars
    eth = client.get("/api/dashboard?symbol=ETH/USDT").json()
    assert eth["candles_processed"] == 72


def test_config_update_and_validation():
    res = client.post(
        "/api/algo/config",
        json={"fast_ema": 7, "slow_ema": 21, "risk_pct": 1.5, "rr": 2.5, "qty_step": 0.05},
    )
    assert res.status_code == 200
    cfg = res.json()["config"]
    assert cfg["fast_ema"] == 7
    assert cfg["slow_ema"] == 21
    assert cfg["risk_pct"] == 1.5
    assert cfg["rr"] == 2.5
    assert cfg["qty_step"] == 0.05

    bad_res = client.post("/api/algo/config", json={"fast_ema": 25, "slow_ema": 15})
    assert bad_res.status_code == 422


def test_process_next_and_backtest_and_start_stop():
    next_res = client.post("/api/candle/process", json={"mode": "next", "count": 3})
    assert next_res.status_code == 200
    assert next_res.json()["processed_count"] == 3
    assert next_res.json()["dashboard"]["candles_processed"] == 75

    bt_res = client.post("/api/candle/process", json={"mode": "backtest"})
    assert bt_res.status_code == 200
    assert bt_res.json()["processed_count"] == 160
    assert bt_res.json()["dashboard"]["candles_processed"] == 160

    start_res = client.post("/api/algo/start", json={"stream_interval_ms": 1000})
    assert start_res.status_code == 200
    assert start_res.json()["algo_running"] is True

    stop_res = client.post("/api/algo/stop")
    assert stop_res.status_code == 200
    assert stop_res.json()["algo_running"] is False
