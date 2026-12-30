import { useCallback, useEffect, useState } from 'react'
import './App.css'

const API_BASE = import.meta.env.VITE_API_BASE_URL || ''
const API_DOCS_URL = API_BASE || 'http://127.0.0.1:8000'

const SAMPLE_RELIABILITY = [
  { corridor: 'corridor_1', planning_time_index: 1.42, buffer_time_index: 0.31, congested_share: 0.38, episodes: 24 },
  { corridor: 'corridor_2', planning_time_index: 1.26, buffer_time_index: 0.22, congested_share: 0.24, episodes: 17 },
  { corridor: 'corridor_3', planning_time_index: 1.58, buffer_time_index: 0.39, congested_share: 0.51, episodes: 31 },
  { corridor: 'corridor_4', planning_time_index: 1.19, buffer_time_index: 0.16, congested_share: 0.15, episodes: 11 },
]

const SAMPLE_PREDICTIONS = [
  { corridor: 'corridor_1', p_congested_in_30_min: 0.42 },
  { corridor: 'corridor_2', p_congested_in_30_min: 0.18 },
  { corridor: 'corridor_3', p_congested_in_30_min: 0.73 },
  { corridor: 'corridor_4', p_congested_in_30_min: 0.24 },
]

async function getJson(path) {
  const response = await fetch(`${API_BASE}${path}`)
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(body.detail || `Request failed (${response.status})`)
  }
  if (!response.headers.get('content-type')?.includes('application/json')) {
    throw new Error('API returned a non-JSON response. Check VITE_API_BASE_URL in Vercel.')
  }
  return body
}

function formatNumber(value, digits = 2) {
  if (value === null || value === undefined || value === '') return '—'
  return Number.isFinite(Number(value)) ? Number(value).toFixed(digits) : '—'
}

function formatPercent(value) {
  if (value === null || value === undefined || value === '') return '—'
  return Number.isFinite(Number(value)) ? `${(Number(value) * 100).toFixed(1)}%` : '—'
}

function StatusDot({ tone = 'green' }) {
  return <span aria-hidden="true" className={`status-dot ${tone}`} />
}

function StatCard({ label, value, note, icon, accent }) {
  return (
    <article className={`stat-card ${accent || ''}`}>
      <div className="stat-topline">
        <span className="stat-icon">{icon}</span>
        <span className="stat-note">{note}</span>
      </div>
      <p className="stat-label">{label}</p>
      <p className="stat-value">{value}</p>
    </article>
  )
}

function CongestionBars({ rows }) {
  if (!rows.length) {
    return <p className="empty-copy">Route congestion metrics will appear here.</p>
  }

  return (
    <div className="bar-list">
      {rows.map((row) => {
        const percentage = Math.max(0, Math.min(100, Number(row.congested_share) * 100 || 0))
        return (
          <div className="bar-row" key={row.corridor}>
            <div className="bar-label">
              <span>{row.corridor}</span>
              <strong>{percentage.toFixed(1)}%</strong>
            </div>
            <div className="bar-track">
              <span style={{ width: `${percentage}%` }} />
            </div>
          </div>
        )
      })}
    </div>
  )
}

function ForecastList({ predictions, error }) {
  if (error) {
    return <p className="inline-error">{error}</p>
  }
  if (!predictions.length) {
    return <p className="empty-copy">Predictions will show once the API has enough recent readings.</p>
  }

  return (
    <div className="forecast-list">
      {predictions.map((item) => {
        const risk = Number(item.p_congested_in_30_min)
        const riskTone = risk >= 0.65 ? 'high' : risk >= 0.35 ? 'medium' : 'low'
        return (
          <article className="forecast-item" key={item.corridor}>
            <span className={`forecast-icon ${riskTone}`} aria-hidden="true">
              {risk >= 0.65 ? '!' : risk >= 0.35 ? '~' : '✓'}
            </span>
            <div className="forecast-copy">
              <strong>{item.corridor}</strong>
              <span>Congestion chance · next 30 min</span>
            </div>
            <strong className={`forecast-value ${riskTone}`}>{formatPercent(risk)}</strong>
          </article>
        )
      })}
    </div>
  )
}

function App() {
  const [reliability, setReliability] = useState([])
  const [predictions, setPredictions] = useState([])
  const [demoMode, setDemoMode] = useState(false)
  const [predictionError, setPredictionError] = useState('')
  const [apiConnected, setApiConnected] = useState(null)
  const [dataMode, setDataMode] = useState('')
  const [freshness, setFreshness] = useState(null)
  const [freshnessError, setFreshnessError] = useState('')
  const [reliabilityError, setReliabilityError] = useState('')
  const [loading, setLoading] = useState(true)
  const [lastUpdated, setLastUpdated] = useState(null)

  const refresh = useCallback(async () => {
    setLoading(true)
    const [healthResult, reliabilityResult, predictionResult, freshnessResult] =
      await Promise.allSettled([
        getJson('/health'),
        getJson('/reliability'),
        getJson('/predict'),
        getJson('/freshness'),
      ])

    const connected = healthResult.status === 'fulfilled'
    const showPreview = !connected && import.meta.env.DEV
    setApiConnected(connected)
    setDataMode(connected ? healthResult.value.data_mode : '')
    setDemoMode(showPreview)
    if (showPreview) {
      setReliability(SAMPLE_RELIABILITY)
      setReliabilityError('')
    } else if (reliabilityResult.status === 'fulfilled') {
      setReliability(Array.isArray(reliabilityResult.value) ? reliabilityResult.value : [])
      setReliabilityError('')
    } else {
      setReliability([])
      setReliabilityError(reliabilityResult.reason.message)
    }

    if (showPreview) {
      setPredictions(SAMPLE_PREDICTIONS)
      setPredictionError('')
    } else if (predictionResult.status === 'fulfilled') {
      setPredictions(Array.isArray(predictionResult.value) ? predictionResult.value : [])
      setPredictionError('')
    } else {
      setPredictions([])
      setPredictionError(predictionResult.reason.message)
    }

    if (showPreview) {
      setFreshness(null)
      setFreshnessError('')
    } else if (freshnessResult.status === 'fulfilled') {
      setFreshness(freshnessResult.value.age_min)
      setFreshnessError('')
    } else {
      setFreshness(null)
      setFreshnessError(freshnessResult.reason.message)
    }
    setLastUpdated(new Date())
    setLoading(false)
  }, [])

  useEffect(() => {
    const initialTimeout = window.setTimeout(refresh, 0)
    const intervalId = window.setInterval(refresh, 60_000)
    return () => {
      window.clearTimeout(initialTimeout)
      window.clearInterval(intervalId)
    }
  }, [refresh])

  const average = (key) => reliability.length
    ? reliability.reduce((total, row) => total + (Number(row[key]) || 0), 0) / reliability.length
    : null
  const episodeTotal = reliability.reduce((total, row) => total + (Number(row.episodes) || 0), 0)
  const statusLabel = apiConnected === null
    ? 'Connecting'
    : apiConnected
      ? 'API connected'
      : 'API offline'
  const sourceLabel = dataMode === 'synthetic'
    ? 'Synthetic readings'
    : dataMode === 'tomtom'
      ? 'TomTom readings'
      : ''
  const freshnessLabel = demoMode
    ? 'Illustrative sample data'
    : freshness !== null
    ? `${sourceLabel ? `${sourceLabel} · ` : ''}Updated ${formatNumber(freshness, 0)} min ago`
    : freshnessError || 'Waiting for readings'

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#" aria-label="Roadwise home">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 32 32" fill="none">
              <path d="M11 4 7 28M21 4l4 24M16 4v5m0 5v5m0 5v4" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
            </svg>
          </span>
          <span>roadwise<span className="brand-period">.</span></span>
        </a>

        <div className="workspace-label">WORKSPACE</div>
        <nav className="side-nav" aria-label="Main navigation">
          <a className="nav-item active" href="#overview"><span>▦</span> Overview</a>
          <a className="nav-item" href="#corridors"><span>⌁</span> Corridors</a>
          <a className="nav-item" href="#forecasts"><span>◷</span> Forecasts</a>
        </nav>

        <div className="sidebar-bottom">
          <div className="help-card">
            <span className="help-spark">✳</span>
            <strong>Know before you go.</strong>
            <p>Live traffic, made easier to understand.</p>
          </div>
          <div className="profile-row">
            <span className="avatar">RR</span>
            <span className="profile-copy"><strong>Road Reliability</strong><small>Demo workspace</small></span>
            <span className="profile-menu" aria-hidden="true">···</span>
          </div>
        </div>
      </aside>

      <main className="main-content" id="overview">
        <header className="topbar">
          <div className="breadcrumb"><span>Workspace</span><b>/</b><strong>Overview</strong></div>
          <div className="topbar-actions">
            <span className={`api-pill ${apiConnected ? 'online' : apiConnected === false ? 'offline' : ''}`}>
              <StatusDot tone={apiConnected ? 'green' : apiConnected === false ? 'red' : 'amber'} />
              {statusLabel}
            </span>
            <button type="button" className="refresh-button" onClick={refresh} disabled={loading}>
              <span className={loading ? 'refresh-symbol spinning' : 'refresh-symbol'} aria-hidden="true">↻</span>
              Refresh
            </button>
          </div>
        </header>

        <div className="page-wrap">
          <section className="welcome-row">
            <div>
              <p className="eyebrow"><span className="eyebrow-line" /> ROAD NETWORK INTELLIGENCE</p>
              <h1>Good afternoon<span className="title-dot">.</span></h1>
              <p className="welcome-copy">A clearer view of how your roads are moving.</p>
            </div>
            <div className="updated-note">
              <span className="updated-icon" aria-hidden="true">◷</span>
              <span><strong>{freshnessLabel}</strong><small>{lastUpdated ? `Checked at ${lastUpdated.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}` : 'Checking data source'}</small></span>
            </div>
          </section>

          <section className="hero-card" aria-label="Traffic network summary">
            <div className="hero-content">
              <span className="hero-kicker"><span className="live-pulse" /> NETWORK SNAPSHOT</span>
              <h2>Every minute on the road<br />tells a bigger story.</h2>
              <p>Track reliability today and get ahead of congestion before it builds.</p>
              <a className="hero-link" href="#corridors">Explore corridor performance <span aria-hidden="true">↗</span></a>
            </div>
            <div className="map-art" aria-hidden="true">
              <svg viewBox="0 0 460 260" preserveAspectRatio="xMidYMid meet">
                <path className="map-road road-muted" d="M280 -20 232 50 259 89 206 130 225 181 180 260" />
                <path className="map-road road-muted" d="M380 -20 341 42 358 83 309 122 329 171 289 260" />
                <path className="map-road road-muted" d="M460 46 389 71 358 83 316 64 259 89 205 72 147 101 93 83" />
                <path className="map-road road-muted" d="M460 174 386 158 329 171 278 151 225 181 169 161 110 190 58 176" />
                <path className="map-road road-highlight" d="M280 -20 232 50 259 89 206 130 225 181 180 260" />
                <path className="map-road road-highlight second" d="M460 46 389 71 358 83 316 64 259 89 205 72" />
                <circle className="map-point" cx="259" cy="89" r="7" />
                <circle className="map-point" cx="225" cy="181" r="5" />
                <circle className="map-point soft" cx="358" cy="83" r="5" />
              </svg>
              <div className="map-tag"><span className="map-tag-dot" /> ROAD NETWORK</div>
            </div>
            <div className="hero-index"><strong>{reliability.length.toString().padStart(2, '0')}</strong><span>corridors<br />in view</span></div>
          </section>

          {reliabilityError && (
            <div className="notice error-notice" role="status">
              <span className="notice-icon">!</span>
              <div><strong>Reliability data unavailable</strong><p>{reliabilityError}. Generate sample readings or start the collector, then refresh.</p></div>
            </div>
          )}
          {demoMode && (
            <div className="notice demo-notice" role="status">
              <span className="notice-icon">i</span>
              <div><strong>Preview mode · illustrative sample data</strong><p>The API is not connected. These example values are for presentation only; start FastAPI and refresh to load actual readings.</p></div>
            </div>
          )}

          <section className="stats-grid" aria-label="Network summary metrics">
            <StatCard label="Planning time index" value={reliability.length ? `${formatNumber(average('planning_time_index'))}×` : '—'} note="95th percentile / free-flow" icon="↗" accent="accent-green" />
            <StatCard label="Time congested" value={reliability.length ? formatPercent(average('congested_share')) : '—'} note="Across monitored corridors" icon="◒" />
            <StatCard label="Congestion episodes" value={reliability.length ? episodeTotal.toLocaleString() : '—'} note="Detected in collected data" icon="⌁" />
            <StatCard label="Corridors monitored" value={reliability.length.toString().padStart(2, '0')} note="Reporting reliability metrics" icon="◎" />
          </section>

          <div className="dashboard-grid">
            <section className="panel corridor-panel" id="corridors">
              <div className="panel-heading">
                <div><p className="panel-kicker">RELIABILITY</p><h2>Corridor performance</h2></div>
                <span className="panel-count">{reliability.length} routes</span>
              </div>
              <div className="table-scroll">
                <table>
                  <thead><tr><th>Corridor</th><th>Planning index</th><th>Buffer time</th><th>Congested</th></tr></thead>
                  <tbody>
                    {reliability.map((row) => (
                      <tr key={row.corridor}>
                        <td><span className="route-name"><span className="route-glyph">↗</span><strong>{row.corridor}</strong></span></td>
                        <td><span className="pti-value">{formatNumber(row.planning_time_index)}<small>×</small></span></td>
                        <td>{formatPercent(row.buffer_time_index)}</td>
                        <td><span className={`congestion-chip ${Number(row.congested_share) >= 0.5 ? 'high' : ''}`}><span />{formatPercent(row.congested_share)}</span></td>
                      </tr>
                    ))}
                    {!reliability.length && (
                      <tr><td className="table-empty" colSpan="4">No corridor summaries to show yet.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
              <div className="panel-footer">
                <span><StatusDot tone={reliability.length ? 'green' : 'amber'} /> {reliability.length ? 'Summary calculated from stored readings' : 'Waiting for readings'}</span>
                <a href={`${API_DOCS_URL}/docs`} target="_blank" rel="noreferrer">API docs <span aria-hidden="true">↗</span></a>
              </div>
            </section>

            <section className="panel forecast-panel" id="forecasts">
              <div className="panel-heading">
                <div><p className="panel-kicker">LOOKING AHEAD</p><h2>Next 30 minutes</h2></div>
                <span className="forecast-badge">PREDICTED</span>
              </div>
              <ForecastList predictions={predictions} error={predictionError} />
              <div className="forecast-footnote"><span aria-hidden="true">ⓘ</span> Forecasts refresh automatically with the API.</div>
            </section>

            <section className="panel exposure-panel">
              <div className="panel-heading">
                <div><p className="panel-kicker">CONGESTION EXPOSURE</p><h2>Where delays add up</h2></div>
                <span className="chart-legend"><i /> Time congested</span>
              </div>
              <CongestionBars rows={reliability} />
              <p className="chart-caption">Share of recorded observations above the congestion threshold.</p>
            </section>
          </div>

          <footer className="page-footer">
            <span><span className="footer-mark">R</span> Roadwise <span className="footer-divider">·</span> Road reliability, at a glance.</span>
            <span>Data status: {freshnessLabel}</span>
          </footer>
        </div>
      </main>
    </div>
  )
}

export default App
