import React from 'react';
import { Crosshair, ShieldAlert, Target, Zap } from 'lucide-react';

export default function OpenPositionCard({
  position,
  lastPrice,
  formingCandle = null,
  equity = 1000,
  config = {},
  waitBuy,
  waitSell,
  signals = [],
  priceDecimals = 2,
}) {
  const recentSignals = [...signals].reverse().slice(0, 6);

  // Compute progress % from Stop Loss (0%) to Take Profit (100%)
  let progressPct = 50;
  if (position && lastPrice != null) {
    const span = Math.abs(position.target - position.stop_loss);
    if (span > 0) {
      const moved =
        position.side === 'LONG'
          ? lastPrice - position.stop_loss
          : position.stop_loss - lastPrice;
      progressPct = Math.min(100, Math.max(0, (moved / span) * 100));
    }
  }

  return (
    <div className="flex flex-col gap-4">
      {/* Open Position Card */}
      <div className="rounded-xl border border-slate-800/90 bg-[#101726] p-4 shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center gap-2">
            <Crosshair className="h-4 w-4 text-cyan-400" />
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-200">
              Open Position
            </h2>
          </div>
          {position ? (
            <span
              className={`rounded-md px-2 py-0.5 font-mono text-xs font-bold ${
                position.side === 'LONG'
                  ? 'border border-emerald-500/30 bg-emerald-500/15 text-emerald-400'
                  : 'border border-rose-500/30 bg-rose-500/15 text-rose-400'
              }`}
            >
              {position.side} #{position.id}
            </span>
          ) : (
            <span className="rounded-md bg-slate-800 px-2 py-0.5 font-mono text-xs font-medium text-slate-400">
              FLAT
            </span>
          )}
        </div>

        {position ? (
          <div className="mt-3.5 space-y-3.5">
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-lg bg-[#090d16] p-2.5">
                <div className="text-[11px] uppercase tracking-wider text-slate-400">
                  Entry Price
                </div>
                <div className="mt-0.5 font-mono text-base font-semibold text-white tabular-nums">
                  {position.entry_price.toFixed(priceDecimals)}
                </div>
              </div>
              <div className="rounded-lg bg-[#090d16] p-2.5">
                <div className="text-[11px] uppercase tracking-wider text-slate-400">
                  Unrealized PnL
                </div>
                <div
                  className={`mt-0.5 font-mono text-base font-bold tabular-nums ${
                    position.unrealized_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'
                  }`}
                >
                  {position.unrealized_pnl >= 0 ? '+' : '-'}$
                  {Math.abs(position.unrealized_pnl).toFixed(2)}
                  <span className="ml-1 text-xs font-normal opacity-80">
                    ({position.unrealized_pnl_pct >= 0 ? '+' : ''}
                    {position.unrealized_pnl_pct.toFixed(2)}%)
                  </span>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-lg border border-rose-500/20 bg-rose-500/5 p-2.5">
                <div className="flex items-center gap-1 text-[11px] uppercase tracking-wider text-rose-300">
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Stop Loss
                </div>
                <div className="mt-0.5 font-mono text-sm font-semibold text-rose-400 tabular-nums">
                  {position.stop_loss.toFixed(priceDecimals)}
                </div>
              </div>
              <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-2.5">
                <div className="flex items-center gap-1 text-[11px] uppercase tracking-wider text-emerald-300">
                  <Target className="h-3.5 w-3.5" />
                  Take Profit
                </div>
                <div className="mt-0.5 font-mono text-sm font-semibold text-emerald-400 tabular-nums">
                  {position.target.toFixed(priceDecimals)}
                </div>
              </div>
            </div>

            {/* SL -> TP Progress */}
            <div>
              <div className="mb-1 flex items-center justify-between text-[11px] text-slate-400 tabular-nums">
                <span>SL: {position.stop_loss.toFixed(priceDecimals)}</span>
                <span>Mark: {lastPrice != null ? lastPrice.toFixed(priceDecimals) : '-'}</span>
                <span>TP: {position.target.toFixed(priceDecimals)}</span>
              </div>
              <div className="relative h-2 w-full overflow-hidden rounded-full bg-slate-800">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-rose-500 via-cyan-400 to-emerald-400 transition-all duration-300"
                  style={{ width: `${progressPct}%` }}
                />
              </div>
            </div>

            <div className="flex items-center justify-between border-t border-slate-800/80 pt-2.5 text-xs text-slate-400 tabular-nums">
              <span>
                Qty: <strong className="font-mono text-slate-200">{position.qty}</strong>
              </span>
              <span>
                Live: <strong className="font-mono text-white">{lastPrice != null ? lastPrice.toFixed(priceDecimals) : '-'}</strong>
              </span>
              <span>
                <strong className="text-cyan-300">{position.pattern}</strong>
              </span>
            </div>
          </div>
        ) : (
          <div className="mt-4 space-y-3">
            <div className="rounded-lg border border-dashed border-slate-800 bg-[#090d16]/60 p-3.5 text-center">
              <p className="text-sm font-medium text-slate-300">No Active Position</p>
              <p className="mt-1 text-xs text-slate-400">
                {waitBuy
                  ? 'Bullish crossover armed (waitBuy = true). Watching for green Hammer, Inverted Hammer, or Marubozu.'
                  : waitSell
                    ? 'Bearish crossover armed (waitSell = true). Watching for red Hammer, Inverted Hammer, or Marubozu.'
                    : 'Scanning confirmed candles for Fast/Slow EMA crossover.'}
              </p>
            </div>

            {lastPrice != null && formingCandle && (
              <div className="rounded-lg border border-[#2a2e39] bg-[#090d16] p-3 text-xs">
                <div className="mb-2 flex items-center justify-between text-[11px] uppercase tracking-wider text-slate-400">
                  <span>Live Bar Preview</span>
                  <span className="font-mono text-white tabular-nums">
                    Mark {lastPrice.toFixed(priceDecimals)}
                  </span>
                </div>
                {(() => {
                  const side = waitSell ? 'SHORT' : 'LONG';
                  const stop = side === 'LONG' ? formingCandle.low : formingCandle.high;
                  const riskUnit = Math.abs(lastPrice - stop);
                  const rr = config.rr ?? 2.0;
                  const step = config.qty_step ?? 0.01;
                  const riskAmt = (equity * (config.risk_pct ?? 1.0)) / 100;
                  const qty =
                    riskUnit > (config.min_tick ?? 0.01)
                      ? Math.floor(riskAmt / riskUnit / step) * step
                      : 0;
                  const tp =
                    side === 'LONG' ? lastPrice + riskUnit * rr : lastPrice - riskUnit * rr;
                  return (
                    <div className="grid grid-cols-2 gap-2 font-mono tabular-nums">
                      <div>
                        <span className="text-slate-400">Proj. {side}:</span>{' '}
                        <span className="text-white">{lastPrice.toFixed(priceDecimals)}</span>
                      </div>
                      <div>
                        <span className="text-slate-400">Est. Qty:</span>{' '}
                        <span className="text-cyan-300">{qty.toFixed(2)}</span>
                      </div>
                      <div>
                        <span className="text-slate-400">Bar SL:</span>{' '}
                        <span className="text-rose-400">{stop.toFixed(priceDecimals)}</span>
                      </div>
                      <div>
                        <span className="text-slate-400">Est. TP:</span>{' '}
                        <span className="text-emerald-400">{tp.toFixed(priceDecimals)}</span>
                      </div>
                    </div>
                  );
                })()}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Recent Signal Feed */}
      <div className="rounded-xl border border-slate-800/90 bg-[#101726] p-4 shadow-sm">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center gap-2">
            <Zap className="h-4 w-4 text-amber-400" />
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-200">
              Signal Feed
            </h2>
          </div>
          <span className="font-mono text-xs text-slate-400">{signals.length} total</span>
        </div>

        <div className="mt-3 space-y-2">
          {recentSignals.length === 0 ? (
            <p className="py-4 text-center text-xs text-slate-500">
              No pattern signals triggered yet.
            </p>
          ) : (
            recentSignals.map((sig, idx) => (
              <div
                key={`${sig.bar_index}-${sig.type}-${idx}`}
                className="flex items-center justify-between rounded-lg border border-slate-800/70 bg-[#090d16] px-3 py-2 text-xs"
              >
                <div className="flex items-center gap-2">
                  <span
                    className={`rounded px-1.5 py-0.5 font-mono text-[11px] font-bold ${
                      sig.type === 'BUY'
                        ? 'bg-emerald-500/15 text-emerald-400'
                        : 'bg-rose-500/15 text-rose-400'
                    }`}
                  >
                    {sig.type}
                  </span>
                  <span className="font-medium text-slate-200">{sig.pattern}</span>
                </div>
                <div className="flex items-center gap-2 font-mono tabular-nums">
                  <span className="text-slate-300">{sig.price.toFixed(priceDecimals)}</span>
                  <span
                    className={`text-[10px] ${
                      sig.executed ? 'text-cyan-400' : 'text-amber-400'
                    }`}
                    title={sig.reason || 'Order filled'}
                  >
                    {sig.executed ? 'FILLED' : 'SKIPPED'}
                  </span>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
