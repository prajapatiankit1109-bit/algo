import React, { useState } from 'react';
import { Globe, Radio } from 'lucide-react';

const CATEGORIES = ['All', 'Crypto', 'Forex', 'Commodity'];

export default function WatchlistSidebar({ pairs = [], activeSymbol, onSelectPair }) {
  const [filter, setFilter] = useState('All');

  const filteredPairs =
    filter === 'All' ? pairs : pairs.filter((p) => p.category === filter);

  return (
    <div className="rounded-xl border border-[#2a2e39] bg-[#131722] p-3.5 shadow-sm">
      <div className="flex items-center justify-between border-b border-[#2a2e39] pb-2.5">
        <div className="flex items-center gap-2">
          <Globe className="h-4 w-4 text-[#2962ff]" />
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            Watchlist
          </h2>
        </div>
        <span className="font-mono text-[11px] text-slate-400">
          {pairs.length} pairs
        </span>
      </div>

      {/* Category Filter Pills */}
      <div className="mt-2.5 flex flex-wrap gap-1">
        {CATEGORIES.map((cat) => (
          <button
            key={cat}
            type="button"
            onClick={() => setFilter(cat)}
            className={`rounded px-2 py-0.5 text-[11px] font-medium transition ${
              filter === cat
                ? 'bg-[#2962ff] text-white'
                : 'bg-[#1e222d] text-slate-400 hover:text-slate-200'
            }`}
          >
            {cat}
          </button>
        ))}
      </div>

      {/* Pair List */}
      <div className="mt-2.5 space-y-1.5">
        {filteredPairs.map((pair) => {
          const isActive = pair.symbol === activeSymbol;
          const dec = pair.price_decimals ?? 2;
          const up = pair.change_pct >= 0;
          const pnlPositive = pair.realized_pnl >= 0;

          return (
            <button
              key={pair.symbol}
              type="button"
              onClick={() => onSelectPair(pair.symbol)}
              className={`w-full rounded-lg border px-2.5 py-2 text-left transition ${
                isActive
                  ? 'border-[#2962ff]/70 bg-[#1e2638]'
                  : 'border-transparent bg-[#181c27]/70 hover:border-[#2a2e39] hover:bg-[#1e222d]'
              }`}
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5">
                  {pair.algo_running && (
                    <Radio className="h-3 w-3 animate-pulse text-[#089981]" />
                  )}
                  <span className="font-mono text-xs font-bold text-white">
                    {pair.symbol}
                  </span>
                  <span className="rounded bg-[#2a2e39]/80 px-1 py-0.5 font-mono text-[10px] text-slate-300">
                    {pair.timeframe}
                  </span>
                </div>
                <span className="font-mono text-xs font-semibold text-slate-100 tabular-nums">
                  {pair.last_price != null ? pair.last_price.toFixed(dec) : '-'}
                </span>
              </div>

              <div className="mt-1 flex items-center justify-between text-[11px]">
                <div className="flex items-center gap-1.5">
                  <span className="text-slate-400">{pair.category}</span>
                  {pair.open_position_side && (
                    <span
                      className={`rounded px-1 py-0.2 font-mono text-[10px] font-bold ${
                        pair.open_position_side === 'LONG'
                          ? 'bg-[#089981]/20 text-[#26a69a]'
                          : 'bg-[#f23645]/20 text-[#ef5350]'
                      }`}
                    >
                      {pair.open_position_side}
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-2 font-mono tabular-nums">
                  <span className={up ? 'text-[#26a69a]' : 'text-[#ef5350]'}>
                    {up ? '+' : ''}
                    {pair.change_pct.toFixed(2)}%
                  </span>
                  <span
                    className={`text-[10px] ${
                      pnlPositive ? 'text-emerald-400/90' : 'text-rose-400/90'
                    }`}
                    title="Realized PnL"
                  >
                    {pnlPositive ? '+' : '-'}${Math.abs(pair.realized_pnl).toFixed(0)}
                  </span>
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
