import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Cpu, Link2, Radio, RefreshCw } from 'lucide-react';
import { api, getApiBase, setApiBase } from './api';
import ControlsPanel from './components/ControlsPanel';
import KpiBar from './components/KpiBar';
import LiveTickerStrip from './components/LiveTickerStrip';
import OpenPositionCard from './components/OpenPositionCard';
import TradeHistoryTable from './components/TradeHistoryTable';
import TradingChart from './components/TradingChart';
import WatchlistSidebar from './components/WatchlistSidebar';

export default function App() {
  const [dashboard, setDashboard] = useState(null);
  const [activeSymbol, setActiveSymbol] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState('');
  const [error, setError] = useState('');
  const [backendUrlInput, setBackendUrlInput] = useState(() => getApiBase());

  const handleSaveBackendUrl = async (e) => {
    e.preventDefault();
    setApiBase(backendUrlInput);
    setLoading(true);
    setError('');
    await fetchDashboard(null);
  };

  const fetchDashboard = useCallback(
    async (symbolOverride = null) => {
      try {
        const target = symbolOverride ?? activeSymbol;
        const data = await api.getDashboard(target);
        setDashboard(data);
        if (!activeSymbol && data?.symbol) {
          setActiveSymbol(data.symbol);
        }
        setError('');
      } catch (err) {
        setError(err.message || 'Unable to connect to trading backend.');
      } finally {
        setLoading(false);
      }
    },
    [activeSymbol]
  );

  useEffect(() => {
    fetchDashboard();
  }, [fetchDashboard]);

  const currentSymbol = dashboard?.symbol || activeSymbol;
  const anyPairRunning =
    Boolean(dashboard?.algo_running) ||
    Boolean(dashboard?.available_pairs?.some((p) => p.algo_running));

  // Poll dashboard smoothly while algo streaming is active
  useEffect(() => {
    if (!anyPairRunning) return undefined;
    const interval = setInterval(() => {
      fetchDashboard();
    }, 1500);
    return () => clearInterval(interval);
  }, [anyPairRunning, fetchDashboard]);

  // Fast 1.5s live market tick refresh for current price, bid/ask, forming candle, and live PnL
  useEffect(() => {
    if (dashboard?.feed_mode !== 'live' || dashboard?.algo_running || !currentSymbol) {
      return undefined;
    }
    const interval = setInterval(async () => {
      try {
        const data = await api.tickMarket(currentSymbol);
        setDashboard(data);
      } catch {
        // Ignore transient polling blips
      }
    }, 1500);
    return () => clearInterval(interval);
  }, [dashboard?.feed_mode, dashboard?.algo_running, currentSymbol]);

  const handleSelectPair = async (symbol) => {
    setBusyAction('pair');
    setError('');
    try {
      const data = await api.selectPair(symbol);
      setActiveSymbol(data.symbol);
      setDashboard(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyAction('');
    }
  };

  const handleSelectTimeframe = async (timeframe) => {
    if (!currentSymbol) return;
    setBusyAction('timeframe');
    setError('');
    try {
      const data = await api.selectPair(currentSymbol, timeframe);
      setDashboard(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyAction('');
    }
  };

  const handleToggleAlgo = async () => {
    setBusyAction('toggle');
    setError('');
    try {
      const res = dashboard?.algo_running
        ? await api.stopAlgo(currentSymbol)
        : await api.startAlgo(2000, currentSymbol);
      if (res?.dashboard) {
        setDashboard(res.dashboard);
      } else {
        await fetchDashboard(currentSymbol);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyAction('');
    }
  };

  const handleChangeFeedMode = async (mode) => {
    if (!currentSymbol || mode === dashboard?.feed_mode) return;
    setBusyAction('mode');
    setError('');
    try {
      const data = await api.setFeedMode(mode, currentSymbol);
      setDashboard(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyAction('');
    }
  };

  const handleSyncLive = async () => {
    if (!currentSymbol) return;
    setBusyAction('sync');
    setError('');
    try {
      const data = await api.syncMarket(currentSymbol, false);
      setDashboard(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyAction('');
    }
  };

  const handleSimulateNext = async () => {
    setBusyAction('next');
    setError('');
    try {
      const res = await api.processCandle({
        symbol: currentSymbol,
        mode: 'next',
        count: 1,
      });
      if (res?.dashboard) setDashboard(res.dashboard);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyAction('');
    }
  };

  const handleRunBacktest = async () => {
    setBusyAction('backtest');
    setError('');
    try {
      const res = await api.processCandle({
        symbol: currentSymbol,
        mode: 'backtest',
      });
      if (res?.dashboard) setDashboard(res.dashboard);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyAction('');
    }
  };

  const handleReset = async () => {
    setBusyAction('reset');
    setError('');
    try {
      const res = await api.processCandle({
        symbol: currentSymbol,
        mode: 'reset',
      });
      if (res?.dashboard) setDashboard(res.dashboard);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyAction('');
    }
  };

  const handleApplyConfig = async (cfg) => {
    setBusyAction('config');
    setError('');
    try {
      const res = await api.updateConfig({ ...cfg, symbol: currentSymbol });
      if (res?.dashboard) setDashboard(res.dashboard);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyAction('');
    }
  };

  const dec = dashboard?.price_decimals ?? 2;

  return (
    <div className="min-h-screen bg-[#0b0e17] text-slate-100">
      {/* Top Terminal Header */}
      <header className="border-b border-[#2a2e39] bg-[#131722]/95 backdrop-blur">
        <div className="mx-auto flex max-w-[1680px] flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-[#2962ff]/40 bg-[#2962ff]/15 text-[#5b8cff]">
              <Cpu className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold tracking-tight text-white sm:text-lg">
                  AlgoPulse v6 · Live Trading Terminal
                </h1>
                {dashboard?.feed_mode === 'live' && (
                  <span className="inline-flex items-center gap-1 rounded-full border border-[#089981]/40 bg-[#089981]/15 px-2 py-0.5 text-[10px] font-semibold uppercase text-[#26a69a]">
                    <Radio className="h-2.5 w-2.5 animate-pulse" />
                    {dashboard.market_source}
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-400">
                {dashboard?.symbol ?? 'ETH/USDT'} ({dashboard?.timeframe ?? '15m'}) · EMA(
                {dashboard?.config?.fast_ema ?? 9}/{dashboard?.config?.slow_ema ?? 15}) +
                Hammer / Inverted Hammer / Marubozu
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3 font-mono text-xs text-slate-400 tabular-nums">
            <span>
              Bars:{' '}
              <strong className="text-slate-200">
                {dashboard?.candles_processed ?? 0}
              </strong>
            </span>
            <span>
              Live Price:{' '}
              <strong className="text-white">
                {dashboard?.last_price != null
                  ? dashboard.last_price.toFixed(dec)
                  : '-'}
              </strong>
            </span>
            <button
              type="button"
              onClick={
                dashboard?.feed_mode === 'live'
                  ? handleSyncLive
                  : () => fetchDashboard(currentSymbol)
              }
              title="Refresh Market Data"
              className="rounded-lg border border-[#2a2e39] bg-[#181c27] p-1.5 text-slate-300 transition hover:bg-[#1e222d]"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-[1680px] space-y-4 px-4 py-4 sm:px-6">
        {error && (
          <div className="flex flex-col gap-3 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" />
              <span>{error}</span>
            </div>
            <form onSubmit={handleSaveBackendUrl} className="flex flex-wrap items-center gap-2">
              <input
                type="url"
                placeholder="https://your-backend.onrender.com"
                value={backendUrlInput}
                onChange={(e) => setBackendUrlInput(e.target.value)}
                className="w-64 rounded-lg border border-slate-700 bg-[#0b0e17] px-3 py-1.5 font-mono text-xs text-white outline-none focus:border-[#2962ff]"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#2962ff] px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-blue-500"
              >
                <Link2 className="h-3.5 w-3.5" />
                Connect Backend
              </button>
            </form>
          </div>
        )}

        {loading && !dashboard ? (
          <div className="flex h-64 items-center justify-center rounded-xl border border-[#2a2e39] bg-[#131722]">
            <p className="text-sm text-slate-400">Connecting to live market engine...</p>
          </div>
        ) : (
          <>
            <LiveTickerStrip data={dashboard} />

            <KpiBar data={dashboard} />

            <ControlsPanel
              config={dashboard?.config}
              algoRunning={Boolean(dashboard?.algo_running)}
              feedMode={dashboard?.feed_mode || 'live'}
              marketSource={dashboard?.market_source || 'Simulated'}
              busyAction={busyAction}
              onToggleAlgo={handleToggleAlgo}
              onSimulateNext={handleSimulateNext}
              onRunBacktest={handleRunBacktest}
              onReset={handleReset}
              onApplyConfig={handleApplyConfig}
              onChangeFeedMode={handleChangeFeedMode}
              onSyncLive={handleSyncLive}
            />

            {/* Main TradingView Workspace: Watchlist + Superchart + Position/Signals */}
            <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
              <div className="xl:col-span-2">
                <WatchlistSidebar
                  pairs={dashboard?.available_pairs || []}
                  activeSymbol={currentSymbol}
                  onSelectPair={handleSelectPair}
                />
              </div>

              <div className="xl:col-span-7">
                <TradingChart
                  candles={dashboard?.candles || []}
                  formingCandle={dashboard?.forming_candle || null}
                  signals={dashboard?.signals || []}
                  openPosition={dashboard?.open_position || null}
                  config={dashboard?.config || {}}
                  symbol={dashboard?.symbol}
                  displayName={dashboard?.display_name}
                  timeframe={dashboard?.timeframe}
                  priceDecimals={dec}
                  changePct={dashboard?.change_pct ?? 0}
                  feedMode={dashboard?.feed_mode || 'live'}
                  marketSource={dashboard?.market_source || 'Simulated'}
                  onSelectTimeframe={handleSelectTimeframe}
                />
              </div>

              <div className="xl:col-span-3">
                <OpenPositionCard
                  position={dashboard?.open_position || null}
                  lastPrice={dashboard?.last_price}
                  formingCandle={dashboard?.forming_candle || null}
                  equity={dashboard?.equity ?? 1000}
                  config={dashboard?.config || {}}
                  waitBuy={Boolean(dashboard?.wait_buy)}
                  waitSell={Boolean(dashboard?.wait_sell)}
                  signals={dashboard?.signals || []}
                  priceDecimals={dec}
                />
              </div>
            </div>

            <TradeHistoryTable
              trades={dashboard?.trades || []}
              priceDecimals={dec}
              symbol={dashboard?.symbol}
            />
          </>
        )}
      </main>
    </div>
  );
}
