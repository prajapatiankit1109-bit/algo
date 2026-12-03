const API_BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/+$/, '');

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) {
        detail = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail);
      }
    } catch {
      // Ignore JSON parse failure
    }
    if (res.status === 404 && !API_BASE && window.location.hostname.endsWith('vercel.app')) {
      detail = 'Backend URL not configured. Set VITE_API_BASE in Vercel Environment Variables to your Render backend URL.';
    }
    throw new Error(detail);
  }

  return res.json();
}

export const api = {
  getPairs: () => request('/api/pairs'),
  selectPair: (symbol, timeframe = null) =>
    request('/api/pairs/select', {
      method: 'POST',
      body: JSON.stringify(timeframe ? { symbol, timeframe } : { symbol }),
    }),
  getDashboard: (symbol = null) =>
    request(symbol ? `/api/dashboard?symbol=${encodeURIComponent(symbol)}` : '/api/dashboard'),
  getTrades: (symbol = null) =>
    request(symbol ? `/api/trades?symbol=${encodeURIComponent(symbol)}` : '/api/trades'),
  startAlgo: (streamIntervalMs = 1500, symbol = null) =>
    request('/api/algo/start', {
      method: 'POST',
      body: JSON.stringify({ stream_interval_ms: streamIntervalMs, symbol }),
    }),
  stopAlgo: (symbol = null) =>
    request('/api/algo/stop', {
      method: 'POST',
      body: JSON.stringify({ symbol }),
    }),
  updateConfig: (config) =>
    request('/api/algo/config', {
      method: 'POST',
      body: JSON.stringify(config),
    }),
  processCandle: (payload) =>
    request('/api/candle/process', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  syncMarket: (symbol = null, replay = false) => {
    const params = new URLSearchParams();
    if (symbol) params.set('symbol', symbol);
    if (replay) params.set('replay', 'true');
    const qs = params.toString();
    return request(`/api/market/sync${qs ? `?${qs}` : ''}`, {
      method: 'POST',
    });
  },
  tickMarket: (symbol = null) =>
    request(
      symbol ? `/api/market/tick?symbol=${encodeURIComponent(symbol)}` : '/api/market/tick'
    ),
  setFeedMode: (feedMode, symbol = null) =>
    request('/api/market/mode', {
      method: 'POST',
      body: JSON.stringify({ feed_mode: feedMode, symbol }),
    }),
};
