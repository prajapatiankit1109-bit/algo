import React, { useEffect, useState } from 'react';
import {
  FastForward,
  Play,
  Radio,
  RefreshCw,
  RotateCcw,
  SlidersHorizontal,
  Square,
  StepForward,
} from 'lucide-react';

export default function ControlsPanel({
  config,
  algoRunning,
  feedMode = 'live',
  marketSource = 'Binance Spot',
  busyAction,
  onToggleAlgo,
  onSimulateNext,
  onRunBacktest,
  onReset,
  onApplyConfig,
  onChangeFeedMode,
  onSyncLive,
}) {
  const [form, setForm] = useState({
    initial_capital: config?.initial_capital ?? 1000,
    fast_ema: config?.fast_ema ?? 9,
    slow_ema: config?.slow_ema ?? 15,
    risk_pct: config?.risk_pct ?? 1.0,
    rr: config?.rr ?? 2.0,
    qty_step: config?.qty_step ?? 0.01,
  });
  const [formError, setFormError] = useState('');

  useEffect(() => {
    if (config) {
      setForm({
        initial_capital: config.initial_capital,
        fast_ema: config.fast_ema,
        slow_ema: config.slow_ema,
        risk_pct: config.risk_pct,
        rr: config.rr,
        qty_step: config.qty_step,
      });
    }
  }, [config]);

  const handleChange = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setFormError('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const capital = Number(form.initial_capital);
    const fast = Number(form.fast_ema);
    const slow = Number(form.slow_ema);
    const risk = Number(form.risk_pct);
    const rr = Number(form.rr);
    const step = Number(form.qty_step);

    if (!(capital > 0)) {
      setFormError('Capital must be greater than 0.');
      return;
    }
    if (!Number.isInteger(fast) || fast < 1) {
      setFormError('Fast EMA must be a positive integer.');
      return;
    }
    if (!Number.isInteger(slow) || slow <= fast) {
      setFormError('Slow EMA must be an integer greater than Fast EMA.');
      return;
    }
    if (!(risk > 0 && risk <= 100)) {
      setFormError('Risk % must be between 0 and 100.');
      return;
    }
    if (!(rr > 0)) {
      setFormError('Risk-Reward must be greater than 0.');
      return;
    }
    if (!(step > 0)) {
      setFormError('Qty Step must be greater than 0.');
      return;
    }

    await onApplyConfig({
      initial_capital: capital,
      fast_ema: fast,
      slow_ema: slow,
      risk_pct: risk,
      rr,
      qty_step: step,
    });
  };

  return (
    <div className="rounded-xl border border-slate-800/90 bg-[#101726] p-4 shadow-sm">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        {/* Execution & Feed Controls */}
        <div className="flex flex-wrap items-center gap-2.5">
          {/* Live Market vs Simulated Switcher */}
          <div className="flex items-center rounded-lg border border-slate-700 bg-[#090d16] p-0.5">
            <button
              type="button"
              disabled={Boolean(busyAction)}
              onClick={() => onChangeFeedMode?.('live')}
              className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-semibold transition ${
                feedMode === 'live'
                  ? 'bg-[#089981] text-slate-950'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Radio className="h-3.5 w-3.5" />
              Live Market
            </button>
            <button
              type="button"
              disabled={Boolean(busyAction)}
              onClick={() => onChangeFeedMode?.('simulated')}
              className={`rounded-md px-2.5 py-1.5 text-xs font-semibold transition ${
                feedMode === 'simulated'
                  ? 'bg-[#2962ff] text-white'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Simulated
            </button>
          </div>

          <button
            type="button"
            disabled={busyAction === 'toggle'}
            onClick={onToggleAlgo}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition-all disabled:opacity-50 ${
              algoRunning
                ? 'border border-rose-500/40 bg-rose-500/15 text-rose-300 hover:bg-rose-500/25'
                : 'bg-emerald-500 text-slate-950 shadow-lg shadow-emerald-500/20 hover:bg-emerald-400'
            }`}
          >
            {algoRunning ? (
              <>
                <Square className="h-4 w-4 fill-current" />
                Stop Algo
              </>
            ) : (
              <>
                <Play className="h-4 w-4 fill-current" />
                Start Algo
              </>
            )}
          </button>

          {feedMode === 'live' ? (
            <button
              type="button"
              disabled={Boolean(busyAction)}
              onClick={onSyncLive}
              title={`Fetch latest ${marketSource} bars & live price`}
              className="inline-flex items-center gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2 text-sm font-medium text-emerald-300 transition hover:bg-emerald-500/20 disabled:opacity-50"
            >
              <RefreshCw className={`h-4 w-4 ${busyAction === 'sync' ? 'animate-spin' : ''}`} />
              Sync Live Price
            </button>
          ) : (
            <button
              type="button"
              disabled={Boolean(busyAction)}
              onClick={onSimulateNext}
              className="inline-flex items-center gap-2 rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-3.5 py-2 text-sm font-medium text-cyan-300 transition hover:bg-cyan-500/20 disabled:opacity-50"
            >
              <StepForward className="h-4 w-4" />
              Simulate Next Candle
            </button>
          )}

          <button
            type="button"
            disabled={Boolean(busyAction)}
            onClick={onRunBacktest}
            className="inline-flex items-center gap-2 rounded-lg border border-indigo-500/30 bg-indigo-500/10 px-3.5 py-2 text-sm font-medium text-indigo-300 transition hover:bg-indigo-500/20 disabled:opacity-50"
          >
            <FastForward className="h-4 w-4" />
            {feedMode === 'live' ? 'Replay Live 160 Bars' : 'Run Backtest (160 Bars)'}
          </button>

          <button
            type="button"
            disabled={Boolean(busyAction)}
            onClick={onReset}
            title="Reset session"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/70 px-3 py-2 text-sm font-medium text-slate-300 transition hover:bg-slate-700/70 disabled:opacity-50"
          >
            <RotateCcw className="h-4 w-4" />
            Reset
          </button>
        </div>

        {/* Live Strategy Inputs */}
        <form onSubmit={handleSubmit} className="flex flex-wrap items-end gap-2.5">
          <label className="flex flex-col gap-1">
            <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              Capital ($)
            </span>
            <input
              type="number"
              min="1"
              step="100"
              value={form.initial_capital}
              onChange={(e) => handleChange('initial_capital', e.target.value)}
              className="w-24 rounded-lg border border-slate-700 bg-[#090d16] px-2.5 py-1.5 font-mono text-sm text-white outline-none transition focus:border-cyan-400"
            />
          </label>

          <label className="flex flex-col gap-1">
            <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              Fast EMA
            </span>
            <input
              type="number"
              min="1"
              step="1"
              value={form.fast_ema}
              onChange={(e) => handleChange('fast_ema', e.target.value)}
              className="w-20 rounded-lg border border-slate-700 bg-[#090d16] px-2.5 py-1.5 font-mono text-sm text-white outline-none transition focus:border-cyan-400"
            />
          </label>

          <label className="flex flex-col gap-1">
            <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              Slow EMA
            </span>
            <input
              type="number"
              min="2"
              step="1"
              value={form.slow_ema}
              onChange={(e) => handleChange('slow_ema', e.target.value)}
              className="w-20 rounded-lg border border-slate-700 bg-[#090d16] px-2.5 py-1.5 font-mono text-sm text-white outline-none transition focus:border-cyan-400"
            />
          </label>

          <label className="flex flex-col gap-1">
            <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              Risk %
            </span>
            <input
              type="number"
              min="0.1"
              max="100"
              step="0.1"
              value={form.risk_pct}
              onChange={(e) => handleChange('risk_pct', e.target.value)}
              className="w-20 rounded-lg border border-slate-700 bg-[#090d16] px-2.5 py-1.5 font-mono text-sm text-white outline-none transition focus:border-cyan-400"
            />
          </label>

          <label className="flex flex-col gap-1">
            <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              R:R Ratio
            </span>
            <input
              type="number"
              min="0.1"
              step="0.1"
              value={form.rr}
              onChange={(e) => handleChange('rr', e.target.value)}
              className="w-20 rounded-lg border border-slate-700 bg-[#090d16] px-2.5 py-1.5 font-mono text-sm text-white outline-none transition focus:border-cyan-400"
            />
          </label>

          <label className="flex flex-col gap-1">
            <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              Qty Step
            </span>
            <input
              type="number"
              min="0.0001"
              step="0.01"
              value={form.qty_step}
              onChange={(e) => handleChange('qty_step', e.target.value)}
              className="w-24 rounded-lg border border-slate-700 bg-[#090d16] px-2.5 py-1.5 font-mono text-sm text-white outline-none transition focus:border-cyan-400"
            />
          </label>

          <button
            type="submit"
            disabled={busyAction === 'config'}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-600 bg-slate-800 px-3.5 py-2 text-sm font-medium text-slate-100 transition hover:border-cyan-500/60 hover:bg-slate-700 disabled:opacity-50"
          >
            <SlidersHorizontal className="h-4 w-4 text-cyan-400" />
            Apply
          </button>
        </form>
      </div>

      {formError && (
        <p className="mt-2.5 text-xs font-medium text-rose-400">{formError}</p>
      )}
    </div>
  );
}
