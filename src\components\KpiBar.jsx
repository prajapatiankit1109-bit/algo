import React from 'react';
import {
  Activity,
  Award,
  DollarSign,
  Layers,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';

function fmtUsd(value) {
  const num = Number(value || 0);
  const abs = Math.abs(num).toLocaleString('en-US', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  return num < 0 ? `-$${abs}` : `$${abs}`;
}

export default function KpiBar({ data }) {
  const {
    equity = 1000,
    total_equity = 1000,
    realized_pnl = 0,
    unrealized_pnl = 0,
    win_rate = 0,
    total_trades = 0,
    winning_trades = 0,
    losing_trades = 0,
    open_position = null,
    algo_running = false,
    wait_buy = false,
    wait_sell = false,
    price_decimals = 2,
    config = {},
  } = data || {};

  const initialCap = config.initial_capital ?? 1000;
  const pnlPct = initialCap > 0 ? (realized_pnl / initialCap) * 100 : 0;
  const pnlPositive = realized_pnl >= 0;

  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
      {/* Current Equity */}
      <div className="rounded-xl border border-slate-800/90 bg-[#101726] p-4 shadow-sm">
        <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
          <span>Current Equity</span>
          <DollarSign className="h-4 w-4 text-cyan-400" />
        </div>
        <div className="mt-2 flex items-baseline gap-2">
          <span className="font-mono text-2xl font-bold text-white tabular-nums">
            {fmtUsd(total_equity)}
          </span>
        </div>
        <div className="mt-1.5 flex items-center justify-between text-xs text-slate-400 tabular-nums">
          <span>Closed: {fmtUsd(equity)}</span>
          <span className={unrealized_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
            uPnL: {unrealized_pnl >= 0 ? '+' : ''}
            {fmtUsd(unrealized_pnl)}
          </span>
        </div>
      </div>

      {/* Realized PnL */}
      <div className="rounded-xl border border-slate-800/90 bg-[#101726] p-4 shadow-sm">
        <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
          <span>Realized PnL</span>
          {pnlPositive ? (
            <TrendingUp className="h-4 w-4 text-emerald-400" />
          ) : (
            <TrendingDown className="h-4 w-4 text-rose-400" />
          )}
        </div>
        <div className="mt-2 flex items-baseline gap-2">
          <span
            className={`font-mono text-2xl font-bold tabular-nums ${
              pnlPositive ? 'text-emerald-400' : 'text-rose-400'
            }`}
          >
            {pnlPositive ? '+' : ''}
            {fmtUsd(realized_pnl)}
          </span>
          <span
            className={`rounded px-1.5 py-0.5 font-mono text-xs font-semibold tabular-nums ${
              pnlPositive
                ? 'bg-emerald-500/10 text-emerald-400'
                : 'bg-rose-500/10 text-rose-400'
            }`}
          >
            {pnlPositive ? '+' : ''}
            {pnlPct.toFixed(2)}%
          </span>
        </div>
        <div className="mt-1.5 text-xs text-slate-400 tabular-nums">
          Initial Capital: {fmtUsd(initialCap)}
        </div>
      </div>

      {/* Win Rate % */}
      <div className="rounded-xl border border-slate-800/90 bg-[#101726] p-4 shadow-sm">
        <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
          <span>Win Rate</span>
          <Award className="h-4 w-4 text-amber-400" />
        </div>
        <div className="mt-2 flex items-baseline gap-2">
          <span className="font-mono text-2xl font-bold text-white tabular-nums">
            {win_rate.toFixed(1)}%
          </span>
          <span className="text-xs text-slate-400 tabular-nums">
            ({winning_trades}W / {losing_trades}L)
          </span>
        </div>
        <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
          <div
            className="h-full rounded-full bg-gradient-to-r from-emerald-500 to-cyan-400 transition-all duration-300"
            style={{ width: `${Math.min(100, Math.max(0, total_trades > 0 ? win_rate : 0))}%` }}
          />
        </div>
      </div>

      {/* Active Position Status */}
      <div className="rounded-xl border border-slate-800/90 bg-[#101726] p-4 shadow-sm">
        <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
          <span>Active Position</span>
          <Layers className="h-4 w-4 text-indigo-400" />
        </div>
        <div className="mt-2 flex items-center gap-2">
          {open_position ? (
            <>
              <span
                className={`inline-flex items-center rounded-md px-2.5 py-0.5 font-mono text-sm font-bold ${
                  open_position.side === 'LONG'
                    ? 'border border-emerald-500/30 bg-emerald-500/15 text-emerald-400'
                    : 'border border-rose-500/30 bg-rose-500/15 text-rose-400'
                }`}
              >
                {open_position.side}
              </span>
              <span className="font-mono text-lg font-bold text-white tabular-nums">
                {open_position.qty}
              </span>
            </>
          ) : (
            <span className="inline-flex items-center rounded-md border border-slate-700 bg-slate-800/70 px-2.5 py-0.5 font-mono text-sm font-semibold text-slate-300">
              FLAT
            </span>
          )}
        </div>
        <div className="mt-1.5 text-xs text-slate-400 tabular-nums">
          {open_position
            ? `Entry $${open_position.entry_price.toFixed(price_decimals)} · ${open_position.pattern}`
            : 'No open position (Pyramiding: 0)'}
        </div>
      </div>

      {/* Algo Running / Stopped Badge */}
      <div className="rounded-xl border border-slate-800/90 bg-[#101726] p-4 shadow-sm">
        <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
          <span>Engine Status</span>
          <Activity
            className={`h-4 w-4 ${algo_running ? 'text-emerald-400' : 'text-slate-500'}`}
          />
        </div>
        <div className="mt-2 flex items-center gap-2.5">
          <span
            className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-bold tracking-wide ${
              algo_running
                ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                : 'border-amber-500/30 bg-amber-500/10 text-amber-300'
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                algo_running ? 'animate-pulse bg-emerald-400' : 'bg-amber-400'
              }`}
            />
            {algo_running ? 'RUNNING' : 'STOPPED'}
          </span>
        </div>
        <div className="mt-2 flex items-center gap-2 text-xs">
          <span className="text-slate-400">State:</span>
          {wait_buy ? (
            <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[11px] font-medium text-emerald-300">
              waitBuy = true
            </span>
          ) : wait_sell ? (
            <span className="rounded bg-rose-500/15 px-1.5 py-0.5 font-mono text-[11px] font-medium text-rose-300">
              waitSell = true
            </span>
          ) : (
            <span className="font-mono text-[11px] text-slate-400">Awaiting Crossover</span>
          )}
        </div>
      </div>
    </div>
  );
}
