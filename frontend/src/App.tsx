import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  CalendarClock,
  CheckCircle2,
  Coins,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { supabase } from './lib/supabase';

type ForecastRow = {
  id?: number | string;
  as_of_date: string;
  target_date: string;
  current_mcx_price: number | string | null;
  current_mcx_date: string | null;
  mcx_reference_staleness_days?: number | string | null;
  base_forecast: number | string | null;
  bear_forecast: number | string | null;
  bull_forecast: number | string | null;
  expected_change_pct: number | string | null;
  regime?: string | null;
  xauusd_current?: number | string | null;
  xauusd_forecast?: number | string | null;
  usdinr_current?: number | string | null;
  usdinr_forecast?: number | string | null;
  duty_applied_pct?: number | string | null;
  basis_applied_pct?: number | string | null;
  generated_at?: string | null;
  horizon_days?: number | string | null;
};

type SnapshotRow = {
  date: string;
  xauusd: number | string | null;
  usdinr: number | string | null;
  mcx_gold_10g: number | string | null;
};

type ChartMetric = 'mcx_gold_10g' | 'xauusd' | 'usdinr';

const toNumber = (value: unknown): number | null => {
  if (value === null || value === undefined || value === '') return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
};

const formatINR = (value: unknown, digits = 0) => {
  const n = toNumber(value);
  if (n === null) return '—';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency', currency: 'INR', minimumFractionDigits: digits, maximumFractionDigits: digits,
  }).format(n);
};

const formatUSD = (value: unknown, digits = 2) => {
  const n = toNumber(value);
  if (n === null) return '—';
  return new Intl.NumberFormat('en-US', {
    style: 'currency', currency: 'USD', minimumFractionDigits: digits, maximumFractionDigits: digits,
  }).format(n);
};

const formatDate = (date: string | null | undefined) => {
  if (!date) return 'Date unavailable';
  const parsed = new Date(`${date.slice(0, 10)}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return date;
  return parsed.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
};

// const formatTimestamp = (value: string | null | undefined) => {
//   if (!value) return 'Timestamp unavailable';
//   const parsed = new Date(value);
//   if (Number.isNaN(parsed.getTime())) return formatDate(value);
//   return parsed.toLocaleString('en-IN', {
//     day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
//   });
// };

const dayDifference = (from: string | null | undefined, to: string | null | undefined) => {
  if (!from || !to) return null;
  const start = new Date(`${from.slice(0, 10)}T00:00:00Z`).getTime();
  const end = new Date(`${to.slice(0, 10)}T00:00:00Z`).getTime();
  if (!Number.isFinite(start) || !Number.isFinite(end)) return null;
  return Math.max(0, Math.floor((end - start) / 86_400_000));
};

const todayLocalDate = () => {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
};

const isUsableForecast = (row: ForecastRow) =>
  Boolean(row.as_of_date && row.target_date) &&
  toNumber(row.current_mcx_price) !== null &&
  toNumber(row.base_forecast) !== null &&
  toNumber(row.bear_forecast) !== null &&
  toNumber(row.bull_forecast) !== null;

function App() {
  const [forecast, setForecast] = useState<ForecastRow | null>(null);
  const forecastRef = useRef<ForecastRow | null>(null);
  const [snapshots, setSnapshots] = useState<SnapshotRow[]>([]);
  const [chartMetric, setChartMetric] = useState<ChartMetric>('mcx_gold_10g');
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  // const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = useCallback(async (isRefresh = false) => {
    if (!supabase) {
      setError('Supabase is not configured. Add VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY to frontend/.env, then restart Vite.');
      setLoading(false);
      setRefreshing(false);
      return;
    }

    if (isRefresh) setRefreshing(true);
    else setLoading(true);
    setError(null);

    try {
      const lookback = new Date();
      lookback.setDate(lookback.getDate() - 120);
      const fromDate = lookback.toISOString().slice(0, 10);

      // Read several recent rows so an incomplete newest row does not blank the UI.
      // The first complete row is the newest usable stored forecast; no made-up data is used.
      const [forecastResult, snapshotResult] = await Promise.all([
        supabase
          .from('forecasts')
          .select('*')
          .order('as_of_date', { ascending: false })
          .order('generated_at', { ascending: false })
          .limit(30),
        supabase
          .from('price_snapshots')
          .select('date,xauusd,usdinr,mcx_gold_10g')
          .gte('date', fromDate)
          .order('date', { ascending: true }),
      ]);

      if (forecastResult.error) throw new Error(`Forecast query failed: ${forecastResult.error.message}`);
      if (snapshotResult.error) throw new Error(`Price-history query failed: ${snapshotResult.error.message}`);

      const candidates = (forecastResult.data ?? []) as ForecastRow[];
      const usableForecast = candidates.find(isUsableForecast) ?? null;
      if (!usableForecast) {
        // Preserve the last successfully rendered forecast on refresh failures.
        if (!forecastRef.current) {
          throw new Error('No complete forecast is stored in Supabase yet. The dashboard will display the most recent valid forecast as soon as one is available.');
        }
        setError('No newer complete forecast was found. Continuing to show the last successfully loaded forecast.');
      } else {
        forecastRef.current = usableForecast;
        setForecast(usableForecast);
      }

      setSnapshots((snapshotResult.data ?? []) as SnapshotRow[]);
      // setLastChecked(new Date());
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : 'Unexpected error while loading the dashboard.';
      setError(message);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const currentPrice = toNumber(forecast?.current_mcx_price);
  const baseForecast = toNumber(forecast?.base_forecast);
  const bearForecast = toNumber(forecast?.bear_forecast);
  const bullForecast = toNumber(forecast?.bull_forecast);
  const changePct = toNumber(forecast?.expected_change_pct);
  const goldCurrent = toNumber(forecast?.xauusd_current);
  const goldFuture = toNumber(forecast?.xauusd_forecast);
  const fxCurrent = toNumber(forecast?.usdinr_current);
  const fxFuture = toNumber(forecast?.usdinr_forecast);
  const goldChange = goldCurrent && goldFuture ? ((goldFuture / goldCurrent) - 1) * 100 : null;
  const fxChange = fxCurrent && fxFuture ? ((fxFuture / fxCurrent) - 1) * 100 : null;
  const horizon = toNumber(forecast?.horizon_days) ?? 30;
  const staleness = useMemo(() => {
    const stored = toNumber(forecast?.mcx_reference_staleness_days);
    if (stored !== null) return stored;
    return dayDifference(forecast?.current_mcx_date, forecast?.as_of_date);
  }, [forecast]);
  const forecastAge = dayDifference(forecast?.as_of_date, todayLocalDate());
  const isOldForecast = forecastAge !== null && forecastAge > 2;
  const isStale = staleness !== null && staleness > 2;
  const regime = (forecast?.regime || 'unclassified').replace(/_/g, ' ');
  const positive = changePct !== null && changePct >= 0;

  const chartConfig = {
    mcx_gold_10g: { label: 'MCX Gold · ₹ / 10g', color: '#efbd53', format: formatINR },
    xauusd: { label: 'Global gold source · $ / oz', color: '#74d3b0', format: formatUSD },
    usdinr: { label: 'USD / INR', color: '#a6adff', format: (value: unknown) => `₹${(toNumber(value) ?? 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` },
  } as const;
  const selectedMetric = chartConfig[chartMetric];
  const chartData = snapshots
    .filter((point) => toNumber(point[chartMetric]) !== null)
    .map((point) => ({
      date: point.date,
      label: new Date(`${point.date}T00:00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }),
      value: toNumber(point[chartMetric]),
    }));

  return (
    <div className="app-shell" id="top">
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />
      <header className="topbar">
        <a className="brand" href="#top" aria-label="GoldAlpha home">
          <span className="brand-mark"><Coins size={21} strokeWidth={1.8} /></span>
          <span className="brand-copy"><strong>Gold<span>Alpha</span></strong><small>QUANTITATIVE GOLD INTELLIGENCE</small></span>
        </a>
        <div className="topbar-right">
          <div className="model-status"><span className="pulse-dot" /> DAILY MODEL</div>
          <button className="refresh-button" onClick={() => void loadDashboard(true)} disabled={loading || refreshing}>
            <RefreshCw size={14} className={refreshing ? 'spin' : ''} />
            <span>{refreshing ? 'Syncing' : 'Refresh'}</span>
          </button>
        </div>
      </header>

      <main className="main-content">
        <section className="intro-row">
          <div>
            <div className="eyebrow"><Sparkles size={13} /> QUANTITATIVE MARKET TERMINAL</div>
            <h1>Gold, <span className="gold-gradient">positioned by data.</span></h1>
            <p className="subtitle">A model-driven outlook for Indian gold, combining global gold, currency dynamics and a calibrated MCX basis.</p>
          </div>
          {/* <div className="refresh-meta">
            <span><Clock3 size={13} /> DASHBOARD CHECK</span>
            <strong>{lastChecked ? lastChecked.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' }) : '—'}</strong>
            <small>{lastChecked ? lastChecked.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : 'Awaiting connection'}</small>
          </div> */}
        </section>

        {error && (
          <div className="notice notice-error" role="alert">
            <AlertTriangle size={17} />
            <div><strong>{forecast ? 'Showing the last available forecast' : 'Forecast could not be loaded'}</strong><p>{error}</p><small>Check Supabase credentials, table names and SELECT policies.</small></div>
            <button className="icon-button" onClick={() => void loadDashboard(true)} aria-label="Retry loading"><RefreshCw size={15} /></button>
          </div>
        )}

        {loading && !forecast ? (
          <div className="loading-panel"><div className="loader" /><strong>Connecting to GoldAlpha data</strong><span>Loading the most recent complete forecast and price history…</span></div>
        ) : forecast ? (
          <>
            <section className="telemetry-bar" aria-label="Forecast status">
              <div className="telemetry-item"><span className="telemetry-label">REGIME</span><span className="regime-pill"><span className="regime-pip" />{regime.toUpperCase()}</span></div>
              <div className="telemetry-divider" />
              <div className="telemetry-item"><span className="telemetry-label">MCX STALENESS</span><strong className={isStale ? 'text-warn' : 'text-green'}>{staleness === null ? 'N/A' : `${staleness}D`}</strong></div>
              <div className="telemetry-divider" />
              <div className="telemetry-item"><span className="telemetry-label">FORECAST AS OF</span><strong>{formatDate(forecast.as_of_date)}</strong></div>
              <div className="telemetry-divider telemetry-hide-mobile" />
              {/* <div className="telemetry-item telemetry-sync"><span className="telemetry-label">GENERATED AT</span><strong>{formatTimestamp(forecast.generated_at)}</strong></div> */}
            </section>

            {isOldForecast && (
              <div className="notice notice-old">
                <ShieldAlert size={17} />
                <div><strong>Showing last available forecast</strong><p>No newer complete forecast was found. This stored forecast was generated {forecastAge} calendar days ago; it has not been silently replaced with placeholder data.</p></div>
              </div>
            )}
            {isStale && (
              <div className="notice notice-stale">
                <AlertTriangle size={17} />
                <div><strong>MCX reference is not a live quote</strong><p>MCX data is behind the forecast date. The percentage change uses the dated reference shown above, not an intraday quote.</p></div>
              </div>
            )}

            <section className="market-reference-card gold-card" aria-label="Latest available MCX gold reference price">
              <div className="market-reference-copy">
                <div className="section-kicker">LATEST MCX GOLD REFERENCE <span className="kicker-line" /></div>
                <p>Gold futures · INR per 10 grams</p>
              </div>
              <div className="market-reference-value">
                <strong className="mono">{formatINR(currentPrice)}</strong>
                <span>Latest Gold Price · {formatDate(forecast.current_mcx_date)}</span>
              </div>
            </section>

            <section className="section-title-row">
              <div><div className="section-kicker">SCENARIO ENGINE <span className="kicker-line" /></div><h2>{horizon}-day outlook</h2></div>
              <div className="target-date"><CalendarClock size={14} /><span>TARGET</span><strong>{formatDate(forecast.target_date)}</strong></div>
            </section>

            <section className="scenario-grid" aria-label="Forecast scenarios">
              <article className="scenario-card scenario-bear gold-card">
                <div className="scenario-label"><span className="scenario-indicator bear-indicator" />BEAR CASE</div>
                <div className="scenario-price mono">{formatINR(bearForecast)}</div>
                <div className="scenario-sub">Downside scenario</div>
                <div className="scenario-footer"><ArrowDownRight size={14} /><span>Risk case</span></div>
              </article>

              <article className="scenario-card scenario-base gold-card">
                <div className="hero-glow" />
                <div className="base-topline"><div className="scenario-label"><span className="scenario-indicator base-indicator" />BASE FORECAST</div><div className="model-chip"><Activity size={12} /> MODEL OUTPUT</div></div>
                <div className="hero-price mono gold-gradient">{formatINR(baseForecast)}</div>
                <div className="hero-badges">
                  <span className={`change-badge ${positive ? 'change-up' : 'change-down'}`}>{positive ? <ArrowUpRight size={16} /> : <ArrowDownRight size={16} />}{changePct === null ? 'Change unavailable' : `${changePct > 0 ? '+' : ''}${changePct.toFixed(2)}% expected change`}</span>
                </div>
              </article>

              <article className="scenario-card scenario-bull gold-card">
                <div className="scenario-label"><span className="scenario-indicator bull-indicator" />BULL CASE</div>
                <div className="scenario-price mono">{formatINR(bullForecast)}</div>
                <div className="scenario-sub">Upside scenario</div>
                <div className="scenario-footer"><ArrowUpRight size={14} /><span>Upside case</span></div>
              </article>
            </section>

            <section className="supporting-section">
              <div className="section-title-row compact-title"><div><div className="section-kicker">MACRO & STRUCTURAL PARAMETERS <span className="kicker-line" /></div><h2>Key Market Indicators</h2></div><span className="section-aside">MODEL INPUTS & CONVERSION</span></div>
              <div className="parameter-grid">
                <article className="parameter-card gold-card">
                  <div className="parameter-heading"><span className="parameter-icon gold-icon"><TrendingUp size={17} /></span><div><h3>Global Gold (XAU/USD)</h3><p>USD / troy oz</p></div></div>
                  <div className="parameter-values"><div><small>START</small><strong className="mono">{goldCurrent === null ? '—' : formatUSD(goldCurrent)}</strong></div><ArrowRight size={16} /><div><small>FORECAST</small><strong className="mono gold-text">{goldFuture === null ? '—' : formatUSD(goldFuture)}</strong></div></div>
                  <div className={`parameter-change ${goldChange !== null && goldChange >= 0 ? 'positive' : 'negative'}`}>{goldChange === null ? 'Change unavailable' : `${goldChange >= 0 ? '+' : ''}${goldChange.toFixed(2)}% modelled move`}</div>
                </article>
                <article className="parameter-card gold-card">
                  <div className="parameter-heading"><span className="parameter-icon fx-icon">FX</span><div><h3>USD / INR pair</h3><p>Rupees per US dollar</p></div></div>
                  <div className="parameter-values"><div><small>START</small><strong className="mono">{fxCurrent === null ? '—' : `₹${fxCurrent.toFixed(2)}`}</strong></div><ArrowRight size={16} /><div><small>FORECAST</small><strong className="mono gold-text">{fxFuture === null ? '—' : `₹${fxFuture.toFixed(2)}`}</strong></div></div>
                  <div className={`parameter-change ${fxChange !== null && fxChange <= 0 ? 'positive' : 'negative'}`}>{fxChange === null ? 'Change unavailable' : `${fxChange >= 0 ? '+' : ''}${fxChange.toFixed(2)}% modelled move`}</div>
                </article>
                <article className="parameter-card gold-card compact-parameter">
                  <div className="parameter-heading"><span className="parameter-icon duty-icon"><ShieldAlert size={16} /></span><div><h3>Import duty</h3><p>Applied in conversion</p></div></div>
                  <div className="single-parameter mono">{toNumber(forecast.duty_applied_pct) === null ? '—' : `${Number(forecast.duty_applied_pct).toFixed(1)}%`}</div>
                  <div className="parameter-caption">Target-date duty assumption</div>
                </article>
                <article className="parameter-card gold-card compact-parameter">
                  <div className="parameter-heading"><span className="parameter-icon basis-icon"><BarChart3 size={16} /></span><div><h3>Local basis</h3><p>MCX adjustment</p></div></div>
                  <div className="single-parameter mono">{toNumber(forecast.basis_applied_pct) === null ? '—' : `${Number(forecast.basis_applied_pct) > 0 ? '+' : ''}${Number(forecast.basis_applied_pct).toFixed(2)}%`}</div>
                  <div className="parameter-caption">Latest known smoothed basis</div>
                </article>
              </div>
            </section>

            <section className="lower-grid">
              <article className="panel chart-panel gold-card">
                <div className="panel-heading chart-heading"><div><div className="section-kicker">MARKET HISTORY <span className="kicker-line" /></div><h2>Price tape</h2><p>Recent observations synchronized from your automated pipeline.</p></div>
                  <label className="chart-select-wrap"><span className="sr-only">Chart metric</span><select value={chartMetric} onChange={(event) => setChartMetric(event.target.value as ChartMetric)}><option value="mcx_gold_10g">MCX Gold · ₹/10g</option><option value="xauusd">Global gold source · $/oz</option><option value="usdinr">USD / INR</option></select></label>
                </div>
                <div className="chart-summary"><span><i className="legend-dot" style={{ background: selectedMetric.color }} />{selectedMetric.label}</span></div>
                <div className="chart-area">{chartData.length >= 2 ? (
                  <ResponsiveContainer width="100%" height="100%"><LineChart data={chartData} margin={{ top: 12, right: 12, left: 0, bottom: 0 }}>
                    <defs><linearGradient id="goldArea" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={selectedMetric.color} stopOpacity={0.22} /><stop offset="100%" stopColor={selectedMetric.color} stopOpacity={0} /></linearGradient></defs>
                    <CartesianGrid stroke="rgba(255,215,0,.09)" strokeDasharray="3 5" vertical={false} />
                    <XAxis dataKey="label" tick={{ fill: '#89816d', fontSize: 10, fontFamily: 'JetBrains Mono' }} tickLine={false} axisLine={false} minTickGap={28} />
                    <YAxis tick={{ fill: '#89816d', fontSize: 10, fontFamily: 'JetBrains Mono' }} tickLine={false} axisLine={false} width={64} tickFormatter={(value: number) => chartMetric === 'mcx_gold_10g' ? `${Math.round(value / 1000)}k` : chartMetric === 'xauusd' ? `$${Math.round(value)}` : value.toFixed(1)} domain={['auto', 'auto']} />
                    <Tooltip contentStyle={{ background: '#11100d', border: '1px solid rgba(255,215,0,.25)', borderRadius: 10, color: '#f8f1df', fontFamily: 'JetBrains Mono', fontSize: 11 }} labelStyle={{ color: '#d4b45e', marginBottom: 5 }} formatter={(value) => [selectedMetric.format(value), selectedMetric.label]} labelFormatter={(_, payload) => payload?.[0]?.payload?.date ? formatDate(payload[0].payload.date) : ''} />
                    <Line type="monotone" dataKey="value" stroke={selectedMetric.color} strokeWidth={2.3} dot={false} activeDot={{ r: 4, strokeWidth: 0, fill: selectedMetric.color }} connectNulls={false} />
                  </LineChart></ResponsiveContainer>
                ) : <div className="empty-chart"><Activity size={24} /><strong>Waiting for price history</strong><span>At least two valid snapshot rows are required to draw this chart.</span></div>}</div>
                <div className="chart-footer"><span><i className="status-dot-small" /> SUPABASE PRICE SNAPSHOTS</span><span>{chartData.length ? `${chartData.length} observations · ${formatDate(chartData[0].date)} – ${formatDate(chartData[chartData.length - 1].date)}` : 'No observations available'}</span></div>
              </article>

              <article className="panel context-panel gold-card">
                <div className="section-kicker">MODEL CONTEXT <span className="kicker-line" /></div><h2>How the forecast is built</h2><p className="context-intro">Three quantitative layers combine to produce the INR-denominated MCX estimate.</p>
                <div className="architecture-row"><span className="architecture-index mono">01</span><div><strong>Global gold model</strong><p>Forecasts the future move in the global gold price series.</p></div></div>
                <div className="architecture-row"><span className="architecture-index mono">02</span><div><strong>Currency translation</strong><p>Models USD/INR so rupee movement is reflected in the estimate.</p></div></div>
                <div className="architecture-row"><span className="architecture-index mono">03</span><div><strong>MCX calibration</strong><p>Applies the configured import duty and latest basis available at forecast time.</p></div></div>
                <div className="context-note"><CheckCircle2 size={15} /><span>Scenario values are model estimates, not guaranteed prices. MCX is a futures reference, not a live retail jewellery quote.</span></div>
              </article>
            </section>

            <footer className="footer"><span>GOLD<span className="footer-gold">ALPHA</span></span><span>QUANTITATIVE GOLD INTELLIGENCE <i>•</i> MCX REFERENCE IS NOT A LIVE QUOTE <i>•</i> Displaying model-generated gold-price estimates</span><a href="#top">BACK TO TOP <ArrowRight size={12} /></a></footer>
          </>
        ) : (
          <div className="loading-panel"><AlertTriangle size={24} /><strong>No saved forecast is available</strong><span>GoldAlpha does not create a substitute prediction. Once your Python pipeline stores a valid forecast in Supabase, refresh this dashboard.</span><button className="refresh-button retry-button" onClick={() => void loadDashboard(true)}><RefreshCw size={14} /> Try again</button></div>
        )}
      </main>
    </div>
  );
}

export default App;
