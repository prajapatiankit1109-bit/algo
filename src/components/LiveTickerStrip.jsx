import React, { useEffect, useRef, useState } from 'react';
import { ArrowDownRight, ArrowUpRight, Radio } from 'lucide-react';

export default function LiveTickerStrip({ data }) {
  const {
    symbol = 'ETH/USDT',
    display_name = '',
    feed_mode = 'live',
    market_source = 'Binance Spot',
    last_price = null,
    price_decimals = 2,
    ticker = null,
    last_updated_ts = null,
  } = data || {};

  const prevPriceRef = useRef(last_price);
  const [flash, setFlash] = useState('');

  useEffect(() => {
    if (last_price == null || prevPriceRef.current == null) {
      prevPriceRef.current = last_price;
      return undefined;
    }
    if (last_price > prevPriceRef.current) {
      setFlash('up');
    } else if (last_price < prevPriceRef.current) {
      setFlash('down');
    }
    prevPriceRef.current = last_price;
    const timer = setTimeout(() => setFlash(''), 500);
    return () => clearTimeout(timer);
  }, [last_price]);

  const dec = price_decimals ?? 2;
  const chg = ticker?.change_24h_pct;
  const chgUp = (chg ?? 0) >= 0;

  const updatedLabel = last_updated_ts
    ? new Date(last_updated_ts * 1000).toLocaleTimeString()
    : '-';

  return (
    <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[#2a2e39] bg-[#131722] px-4 py-3 shadow-sm">
      {/* Symbol + Live Mark Price */}
      <div className="flex flex-wrap items-center gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="font-mono text-base font-bold text-white">{symbol}</span>
            <span className="text-xs text-slate-400">{display_name}</span>
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${
                feed_mode === 'live'
                  ? 'border border-[#089981]/40 bg-[#089981]/15 text-[#26a69a]'
                  : 'border border-slate-700 bg-[#181c27] text-slate-400'
              }`}
            >
              {feed_mode === 'live' && <Radio className="h-2.5 w-2.5 animate-pulse" />}
              {feed_mode === 'live' ? market_source : 'Simulated'}
            </span>
          </div>
          <div className="mt-0.5 text-[11px] text-slate-400">
            Last sync: <span className="font-mono text-slate-300">{updatedLabel}</span>
          </div>
        </div>

        <div className="flex items-baseline gap-2.5">
          <span
            className={`rounded px-1.5 py-0.5 font-mono text-2xl font-bold tabular-nums transition-colors duration-300 ${
              flash === 'up'
                ? 'bg-[#089981]/20 text-[#26a69a]'
                : flash === 'down'
                  ? 'bg-[#f23645]/20 text-[#ef5350]'
                  : 'text-white'
            }`}
          >
            {last_price != null ? last_price.toFixed(dec) : '-'}
          </span>

          {chg != null && (
            <span
              className={`inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 font-mono text-xs font-semibold tabular-nums ${
                chgUp
                  ? 'bg-[#089981]/15 text-[#26a69a]'
                  : 'bg-[#f23645]/15 text-[#ef5350]'
              }`}
            >
              {chgUp ? (
                <ArrowUpRight className="h-3.5 w-3.5" />
              ) : (
                <ArrowDownRight className="h-3.5 w-3.5" />
              )}
              {chgUp ? '+' : ''}
              {chg.toFixed(2)}% (24h)
            </span>
          )}
        </div>
      </div>

      {/* Live Bid / Ask / 24h High / 24h Low / Volume */}
      <div className="flex flex-wrap items-center gap-5 font-mono text-xs tabular-nums">
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-400">Bid</div>
          <div className="font-semibold text-[#26a69a]">
            {ticker?.bid_price != null ? ticker.bid_price.toFixed(dec) : '-'}
          </div>
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-400">Ask</div>
          <div className="font-semibold text-[#ef5350]">
            {ticker?.ask_price != null ? ticker.ask_price.toFixed(dec) : '-'}
          </div>
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-400">24h High</div>
          <div className="font-semibold text-slate-200">
            {ticker?.high_24h != null ? ticker.high_24h.toFixed(dec) : '-'}
          </div>
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-400">24h Low</div>
          <div className="font-semibold text-slate-200">
            {ticker?.low_24h != null ? ticker.low_24h.toFixed(dec) : '-'}
          </div>
        </div>
        <div>
          <div className="text-[10px] uppercase tracking-wider text-slate-400">24h Vol</div>
          <div className="font-semibold text-slate-200">
            {ticker?.volume_24h != null
              ? Number(ticker.volume_24h).toLocaleString('en-US', {
                  maximumFractionDigits: 0,
                })
              : '-'}
          </div>
        </div>
      </div>
    </div>
  );
}
