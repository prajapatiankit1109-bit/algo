import React, { useEffect, useRef, useState } from 'react';
import { createChart, CrosshairMode } from 'lightweight-charts';
import { BarChart2, CandlestickChart, Eye, Maximize2, TrendingUp } from 'lucide-react';

const TIMEFRAMES = ['1m', '5m', '15m', '1h', '4h'];

export default function TradingChart({
  candles = [],
  formingCandle = null,
  signals = [],
  openPosition = null,
  config = {},
  symbol = 'ETH/USDT',
  displayName = 'Ethereum / Tether',
  timeframe = '15m',
  priceDecimals = 2,
  changePct = 0,
  feedMode = 'live',
  marketSource = 'Binance Spot',
  onSelectTimeframe,
}) {
  const containerRef = useRef(null);
  const chartRef = useRef(null);
  const candleSeriesRef = useRef(null);
  const volumeSeriesRef = useRef(null);
  const fastSeriesRef = useRef(null);
  const slowSeriesRef = useRef(null);
  const priceLinesRef = useRef([]);
  const candleLookupRef = useRef(new Map());

  const [hovered, setHovered] = useState(null);
  const [showVolume, setShowVolume] = useState(true);
  const [showEmas, setShowEmas] = useState(true);
  const [showSignals, setShowSignals] = useState(true);

  const fastLen = config.fast_ema ?? 9;
  const slowLen = config.slow_ema ?? 15;
  const minMove = Number((10 ** -priceDecimals).toFixed(priceDecimals));

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return undefined;

    const chart = createChart(el, {
      layout: {
        background: { color: '#131722' },
        textColor: '#b2b5be',
        fontFamily: 'JetBrains Mono, ui-monospace, monospace',
        fontSize: 11,
      },
      grid: {
        vertLines: { color: 'rgba(42, 46, 57, 0.55)' },
        horzLines: { color: 'rgba(42, 46, 57, 0.55)' },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: '#758696', width: 1, style: 3, labelBackgroundColor: '#2a2e39' },
        horzLine: { color: '#758696', width: 1, style: 3, labelBackgroundColor: '#2a2e39' },
      },
      rightPriceScale: {
        borderColor: '#2a2e39',
        scaleMargins: {
          top: 0.12,
          bottom: 0.22,
        },
      },
      timeScale: {
        borderColor: '#2a2e39',
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 6,
      },
      width: el.clientWidth,
      height: 470,
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: '#089981',
      downColor: '#f23645',
      borderVisible: false,
      wickUpColor: '#089981',
      wickDownColor: '#f23645',
    });

    const volumeSeries = chart.addHistogramSeries({
      priceFormat: { type: 'volume' },
      priceScaleId: 'volume',
    });

    chart.priceScale('volume').applyOptions({
      scaleMargins: {
        top: 0.82,
        bottom: 0,
      },
    });

    const fastSeries = chart.addLineSeries({
      color: '#2962ff',
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
    });

    const slowSeries = chart.addLineSeries({
      color: '#ff9800',
      lineWidth: 2,
      priceLineVisible: false,
      lastValueVisible: true,
    });

    chart.subscribeCrosshairMove((param) => {
      if (!param || !param.time) {
        setHovered(null);
        return;
      }
      const bar = candleLookupRef.current.get(param.time);
      if (bar) {
        setHovered(bar);
      }
    });

    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        if (entry.contentRect.width > 0) {
          chart.applyOptions({ width: entry.contentRect.width });
        }
      }
    });
    observer.observe(el);

    chartRef.current = chart;
    candleSeriesRef.current = candleSeries;
    volumeSeriesRef.current = volumeSeries;
    fastSeriesRef.current = fastSeries;
    slowSeriesRef.current = slowSeries;

    return () => {
      observer.disconnect();
      chart.remove();
      chartRef.current = null;
      candleSeriesRef.current = null;
      volumeSeriesRef.current = null;
      fastSeriesRef.current = null;
      slowSeriesRef.current = null;
      priceLinesRef.current = [];
    };
  }, []);

  // Update price scale precision whenever pair decimals change
  useEffect(() => {
    const priceFormat = {
      type: 'price',
      precision: priceDecimals,
      minMove,
    };
    candleSeriesRef.current?.applyOptions({ priceFormat });
    fastSeriesRef.current?.applyOptions({ priceFormat });
    slowSeriesRef.current?.applyOptions({ priceFormat });
  }, [priceDecimals, minMove]);

  const prevFitKeyRef = useRef('');

  useEffect(() => {
    const candleSeries = candleSeriesRef.current;
    const volumeSeries = volumeSeriesRef.current;
    const fastSeries = fastSeriesRef.current;
    const slowSeries = slowSeriesRef.current;
    if (!candleSeries || !volumeSeries || !fastSeries || !slowSeries) return;

    const lookup = new Map();
    const ohlcData = [];
    const volData = [];
    const fastData = [];
    const slowData = [];

    for (const c of candles) {
      lookup.set(c.timestamp, c);
      ohlcData.push({
        time: c.timestamp,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      });
      const isUp = c.close >= c.open;
      volData.push({
        time: c.timestamp,
        value: c.volume,
        color: isUp ? 'rgba(8, 153, 129, 0.35)' : 'rgba(242, 54, 69, 0.35)',
      });
      if (c.ema_fast !== null && c.ema_fast !== undefined) {
        fastData.push({ time: c.timestamp, value: c.ema_fast });
      }
      if (c.ema_slow !== null && c.ema_slow !== undefined) {
        slowData.push({ time: c.timestamp, value: c.ema_slow });
      }
    }

    // Append current forming live candle so the chart shows the live ticking bar
    if (
      formingCandle &&
      (candles.length === 0 || formingCandle.timestamp > candles[candles.length - 1].timestamp)
    ) {
      lookup.set(formingCandle.timestamp, {
        ...formingCandle,
        ema_fast: null,
        ema_slow: null,
        pattern: null,
        crossover: null,
      });
      ohlcData.push({
        time: formingCandle.timestamp,
        open: formingCandle.open,
        high: formingCandle.high,
        low: formingCandle.low,
        close: formingCandle.close,
      });
      volData.push({
        time: formingCandle.timestamp,
        value: formingCandle.volume,
        color:
          formingCandle.close >= formingCandle.open
            ? 'rgba(8, 153, 129, 0.5)'
            : 'rgba(242, 54, 69, 0.5)',
      });
    }

    candleLookupRef.current = lookup;
    candleSeries.setData(ohlcData);
    volumeSeries.setData(showVolume ? volData : []);
    fastSeries.setData(showEmas ? fastData : []);
    slowSeries.setData(showEmas ? slowData : []);

    const markers = showSignals
      ? signals
          .slice()
          .sort((a, b) => a.timestamp - b.timestamp)
          .map((sig) => ({
            time: sig.timestamp,
            position: sig.type === 'BUY' ? 'belowBar' : 'aboveBar',
            color: sig.type === 'BUY' ? '#089981' : '#f23645',
            shape: sig.type === 'BUY' ? 'arrowUp' : 'arrowDown',
            text: `${sig.type} · ${sig.pattern}`,
          }))
      : [];

    candleSeries.setMarkers(markers);

    for (const line of priceLinesRef.current) {
      candleSeries.removePriceLine(line);
    }
    priceLinesRef.current = [];

    if (openPosition) {
      priceLinesRef.current.push(
        candleSeries.createPriceLine({
          price: openPosition.entry_price,
          color: '#2962ff',
          lineWidth: 1,
          lineStyle: 2,
          axisLabelVisible: true,
          title: `ENTRY ${openPosition.side}`,
        }),
        candleSeries.createPriceLine({
          price: openPosition.stop_loss,
          color: '#f23645',
          lineWidth: 1,
          lineStyle: 2,
          axisLabelVisible: true,
          title: 'SL',
        }),
        candleSeries.createPriceLine({
          price: openPosition.target,
          color: '#089981',
          lineWidth: 1,
          lineStyle: 2,
          axisLabelVisible: true,
          title: 'TP',
        })
      );
    }

    const fitKey = `${symbol}:${timeframe}:${candles.length}`;
    if (candles.length > 0 && prevFitKeyRef.current !== fitKey) {
      prevFitKeyRef.current = fitKey;
      chartRef.current?.timeScale().fitContent();
    }
  }, [candles, formingCandle, signals, openPosition, showVolume, showEmas, showSignals, symbol, timeframe]);

  const activeBar = hovered || (candles.length > 0 ? candles[candles.length - 1] : null);
  const barUp = activeBar ? activeBar.close >= activeBar.open : true;

  return (
    <div className="rounded-xl border border-[#2a2e39] bg-[#131722] shadow-sm">
      {/* TradingView-style Top Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#2a2e39] px-3.5 py-2.5">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2">
            <CandlestickChart className="h-4 w-4 text-[#2962ff]" />
            <span className="font-mono text-sm font-bold text-white">{symbol}</span>
            <span className="hidden text-xs text-slate-400 sm:inline">
              {displayName}
            </span>
          </div>

          <span
            className={`rounded px-1.5 py-0.5 font-mono text-xs font-semibold tabular-nums ${
              changePct >= 0
                ? 'bg-[#089981]/15 text-[#26a69a]'
                : 'bg-[#f23645]/15 text-[#ef5350]'
            }`}
          >
            {changePct >= 0 ? '+' : ''}
            {changePct.toFixed(2)}%
          </span>

          <span
            className={`rounded px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase ${
              feedMode === 'live'
                ? 'border border-[#089981]/40 bg-[#089981]/15 text-[#26a69a]'
                : 'border border-slate-700 bg-[#181c27] text-slate-400'
            }`}
          >
            {feedMode === 'live' ? `LIVE · ${marketSource}` : 'SIMULATED'}
          </span>

          {/* Timeframe Switcher */}
          <div className="flex items-center rounded-md border border-[#2a2e39] bg-[#181c27] p-0.5">
            {TIMEFRAMES.map((tf) => (
              <button
                key={tf}
                type="button"
                onClick={() => onSelectTimeframe?.(tf)}
                className={`rounded px-2 py-0.5 font-mono text-[11px] font-medium transition ${
                  timeframe === tf
                    ? 'bg-[#2962ff] text-white'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {tf}
              </button>
            ))}
          </div>
        </div>

        {/* Layer Toggles & Fit */}
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setShowEmas((v) => !v)}
            className={`inline-flex items-center gap-1 rounded border px-2 py-1 text-[11px] font-medium transition ${
              showEmas
                ? 'border-[#2962ff]/50 bg-[#2962ff]/15 text-sky-300'
                : 'border-[#2a2e39] bg-[#181c27] text-slate-400'
            }`}
          >
            <TrendingUp className="h-3 w-3" />
            EMAs
          </button>

          <button
            type="button"
            onClick={() => setShowVolume((v) => !v)}
            className={`inline-flex items-center gap-1 rounded border px-2 py-1 text-[11px] font-medium transition ${
              showVolume
                ? 'border-[#089981]/50 bg-[#089981]/15 text-emerald-300'
                : 'border-[#2a2e39] bg-[#181c27] text-slate-400'
            }`}
          >
            <BarChart2 className="h-3 w-3" />
            Vol
          </button>

          <button
            type="button"
            onClick={() => setShowSignals((v) => !v)}
            className={`inline-flex items-center gap-1 rounded border px-2 py-1 text-[11px] font-medium transition ${
              showSignals
                ? 'border-amber-500/50 bg-amber-500/15 text-amber-300'
                : 'border-[#2a2e39] bg-[#181c27] text-slate-400'
            }`}
          >
            <Eye className="h-3 w-3" />
            Signals
          </button>

          <button
            type="button"
            onClick={() => chartRef.current?.timeScale().fitContent()}
            title="Fit Chart to Data"
            className="inline-flex items-center gap-1 rounded border border-[#2a2e39] bg-[#181c27] px-2 py-1 text-[11px] font-medium text-slate-300 transition hover:bg-[#1e222d]"
          >
            <Maximize2 className="h-3 w-3" />
            Fit
          </button>
        </div>
      </div>

      {/* Chart Canvas + TradingView Floating Legend */}
      <div className="relative overflow-hidden rounded-b-xl">
        {activeBar && (
          <div className="pointer-events-none absolute left-3 top-2.5 z-10 flex flex-col gap-1 rounded bg-[#131722]/80 px-2 py-1 backdrop-blur-[2px]">
            <div className="flex flex-wrap items-center gap-2.5 font-mono text-[11px] tabular-nums">
              <span className="font-semibold text-slate-200">
                {symbol} · {timeframe}
              </span>
              <span className="text-slate-400">
                O{' '}
                <span className={barUp ? 'text-[#26a69a]' : 'text-[#ef5350]'}>
                  {activeBar.open.toFixed(priceDecimals)}
                </span>
              </span>
              <span className="text-slate-400">
                H{' '}
                <span className={barUp ? 'text-[#26a69a]' : 'text-[#ef5350]'}>
                  {activeBar.high.toFixed(priceDecimals)}
                </span>
              </span>
              <span className="text-slate-400">
                L{' '}
                <span className={barUp ? 'text-[#26a69a]' : 'text-[#ef5350]'}>
                  {activeBar.low.toFixed(priceDecimals)}
                </span>
              </span>
              <span className="text-slate-400">
                C{' '}
                <span className={barUp ? 'text-[#26a69a]' : 'text-[#ef5350]'}>
                  {activeBar.close.toFixed(priceDecimals)}
                </span>
              </span>
              <span className="text-slate-400">
                Vol <span className="text-slate-200">{activeBar.volume.toFixed(0)}</span>
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] tabular-nums">
              <span className="inline-flex items-center gap-1 text-[#5b8cff]">
                EMA({fastLen}):{' '}
                <strong>
                  {activeBar.ema_fast != null
                    ? activeBar.ema_fast.toFixed(priceDecimals)
                    : 'n/a'}
                </strong>
              </span>
              <span className="inline-flex items-center gap-1 text-[#ff9800]">
                EMA({slowLen}):{' '}
                <strong>
                  {activeBar.ema_slow != null
                    ? activeBar.ema_slow.toFixed(priceDecimals)
                    : 'n/a'}
                </strong>
              </span>
              {activeBar.pattern && (
                <span className="rounded bg-[#2962ff]/20 px-1.5 py-0.2 text-[10px] font-semibold text-sky-300">
                  {activeBar.pattern}
                </span>
              )}
              {activeBar.crossover && (
                <span className="rounded bg-amber-500/20 px-1.5 py-0.2 text-[10px] font-semibold text-amber-300">
                  CROSS {activeBar.crossover}
                </span>
              )}
            </div>
          </div>
        )}

        <div ref={containerRef} className="w-full bg-[#131722]" />
      </div>
    </div>
  );
}
