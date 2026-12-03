import React from 'react';
import { History } from 'lucide-react';

export default function TradeHistoryTable({ trades = [], priceDecimals = 2, symbol = '' }) {
  return (
    <div className="rounded-xl border border-slate-800/90 bg-[#101726] p-4 shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-800 pb-3">
        <div className="flex items-center gap-2">
          <History className="h-4 w-4 text-cyan-400" />
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-200">
            Trade History {symbol ? `· ${symbol}` : ''}
          </h2>
        </div>
        <span className="font-mono text-xs text-slate-400 tabular-nums">
          {trades.length} closed {trades.length === 1 ? 'trade' : 'trades'}
        </span>
      </div>

      {trades.length === 0 ? (
        <div className="py-10 text-center text-sm text-slate-500">
          No closed trades yet. Run a backtest or simulate candles to trigger exits.
        </div>
      ) : (
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800/80 text-[11px] uppercase tracking-wider text-slate-400">
                <th className="px-3 py-2.5 font-medium">#</th>
                <th className="px-3 py-2.5 font-medium">Side</th>
                <th className="px-3 py-2.5 font-medium">Pattern</th>
                <th className="px-3 py-2.5 text-right font-medium">Qty</th>
                <th className="px-3 py-2.5 text-right font-medium">Entry</th>
                <th className="px-3 py-2.5 text-right font-medium">Exit</th>
                <th className="px-3 py-2.5 text-right font-medium">SL / TP</th>
                <th className="px-3 py-2.5 text-center font-medium">Result</th>
                <th className="px-3 py-2.5 text-right font-medium">Realized PnL</th>
                <th className="px-3 py-2.5 text-right font-medium">Equity After</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 font-mono tabular-nums">
              {trades.map((trade) => {
                const win = trade.pnl > 0;
                return (
                  <tr
                    key={trade.id}
                    className="transition-colors hover:bg-slate-800/30"
                  >
                    <td className="px-3 py-2.5 text-slate-400">#{trade.id}</td>
                    <td className="px-3 py-2.5">
                      <span
                        className={`inline-block rounded px-2 py-0.5 text-[11px] font-bold ${
                          trade.side === 'LONG'
                            ? 'bg-emerald-500/15 text-emerald-400'
                            : 'bg-rose-500/15 text-rose-400'
                        }`}
                      >
                        {trade.side}
                      </span>
                    </td>
                    <td className="px-3 py-2.5 font-sans text-slate-200">
                      {trade.pattern}
                    </td>
                    <td className="px-3 py-2.5 text-right text-slate-200">
                      {trade.qty}
                    </td>
                    <td className="px-3 py-2.5 text-right text-slate-200">
                      {trade.entry_price.toFixed(priceDecimals)}
                    </td>
                    <td className="px-3 py-2.5 text-right text-slate-200">
                      {trade.exit_price.toFixed(priceDecimals)}
                    </td>
                    <td className="px-3 py-2.5 text-right text-slate-400">
                      {trade.stop_loss.toFixed(priceDecimals)} / {trade.target.toFixed(priceDecimals)}
                    </td>
                    <td className="px-3 py-2.5 text-center">
                      <span
                        className={`inline-block rounded px-2 py-0.5 text-[11px] font-semibold ${
                          trade.exit_reason === 'TP'
                            ? 'border border-emerald-500/30 bg-emerald-500/15 text-emerald-400'
                            : 'border border-rose-500/30 bg-rose-500/15 text-rose-400'
                        }`}
                      >
                        {trade.exit_reason}
                      </span>
                    </td>
                    <td
                      className={`px-3 py-2.5 text-right font-semibold ${
                        win ? 'text-emerald-400' : 'text-rose-400'
                      }`}
                    >
                      {win ? '+' : '-'}${Math.abs(trade.pnl).toFixed(2)}
                    </td>
                    <td className="px-3 py-2.5 text-right text-slate-300">
                      ${trade.equity_after.toLocaleString('en-US', {
                        minimumFractionDigits: 2,
                        maximumFractionDigits: 2,
                      })}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
