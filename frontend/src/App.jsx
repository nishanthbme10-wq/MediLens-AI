
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Bell,
  CheckCircle2,
  ChevronRight,
  CircleHelp,
  ClipboardList,
  Clock3,
  FileText,
  FlaskConical,
  HeartPulse,
  LayoutDashboard,
  Menu,
  MoreHorizontal,
  Search,
  Settings,
  ShieldCheck,
  Upload,
  Users,
  X,
} from 'lucide-react'

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import './App.css'
import Auth from './Auth.jsx'
import { reportsAPI } from './api.js'

const navigation = [
  { label: 'Overview', icon: LayoutDashboard },
  { label: 'Reports', icon: FileText },
  { label: 'Lab Results', icon: FlaskConical },
  { label: 'Patients', icon: Users },
]

function normalizeResult(item, index) {
  const range = String(item.reference_range || '')
  const rangeMatch = range.match(/(-?\d+(?:\.\d+)?)\s*[–—-]\s*(-?\d+(?:\.\d+)?)/)

  return {
    id: item.id ?? `${item.test_name || item.name}-${index}`,
    name: item.test_name || item.name || 'Unknown test',
    short: (item.test_name || item.name || 'LAB')
      .split(/\s+/)
      .map((part) => part[0])
      .join('')
      .slice(0, 3)
      .toUpperCase(),
    value: item.result_value ?? item.value ?? '—',
    unit: item.unit || '',
    low: rangeMatch ? Number(rangeMatch[1]) : null,
    high: rangeMatch ? Number(rangeMatch[2]) : null,
    referenceRange: range || 'Not available',
    status: String(item.interpretation || 'NOT_AVAILABLE').toUpperCase(),
    explanation: item.explanation || item.interpretation_explanation || '',
     clinicalExplanation: item.clinical_explanation || null,
  }
}

function App() {
  const [authSession, setAuthSession] = useState(() => {
    const token = sessionStorage.getItem('medilens_access_token')
    const savedUser = sessionStorage.getItem('medilens_user')

    if (!token) return null

    try {
      return {
        access_token: token,
        user: savedUser ? JSON.parse(savedUser) : null,
      }
    } catch {
      return { access_token: token, user: null }
    }
  })

  const [activePage, setActivePage] = useState('Overview')
  const [search, setSearch] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)

  const [reports, setReports] = useState([])
  const [labResults, setLabResults] = useState([])
  const [selectedReport, setSelectedReport] = useState(null)

  const [loading, setLoading] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [disclaimer, setDisclaimer] = useState('')

  const fileInput = useRef(null)

  const handleAuthenticated = (result) => {
    if (!result?.access_token) return

    sessionStorage.setItem('medilens_access_token', result.access_token)
    sessionStorage.setItem('medilens_user', JSON.stringify(result.user))
    setAuthSession(result)
  }

  const handleLogout = () => {
    sessionStorage.removeItem('medilens_access_token')
    sessionStorage.removeItem('medilens_user')
    setAuthSession(null)
    setReports([])
    setLabResults([])
    setSelectedReport(null)
  }

  const displayName =
    authSession?.user?.full_name ||
    authSession?.user?.name ||
    authSession?.user?.email ||
    'User'

  const userInitial = displayName.charAt(0).toUpperCase()

  const greetingName = displayName.includes('@')
    ? displayName.split('@')[0]
    : displayName

  const getGreeting = () => {
    const hour = new Date().getHours()

    if (hour >= 5 && hour < 12) return 'Good morning'
    if (hour >= 12 && hour < 17) return 'Good afternoon'
    if (hour >= 17 && hour < 21) return 'Good evening'
    return 'Good night'
  }

  const loadReportAnalysis = useCallback(async (report) => {
    setSelectedReport(report)
    setLabResults([])
    setDisclaimer('')

    try {
      const result = await reportsAPI.interpret(report.id)

      setLabResults((result.results || []).map(normalizeResult))
      setDisclaimer(result.disclaimer || '')
    } catch (interpretError) {
      // If results have not been extracted yet, try extracting them.
      try {
        const extracted = await reportsAPI.extractResults(report.id)

        if (
          extracted.status === 'success' ||
          extracted.status === 'already_processed'
        ) {
          const interpreted = await reportsAPI.interpret(report.id)

          setLabResults(
            (interpreted.results || []).map(normalizeResult)
          )
          setDisclaimer(interpreted.disclaimer || '')
        } else {
          setNotice(extracted.message || 'No laboratory results available.')
        }
      } catch (extractError) {
        setNotice(
          extractError.message || interpretError.message ||
          'No extracted laboratory results are available for this report.'
        )
      }
    }
  }, [])

  const loadDashboard = useCallback(async () => {
    setLoading(true)
    setError('')
    setNotice('')

    try {
      const response = await reportsAPI.getAll()
      const reportList = response.reports || []

      setReports(reportList)

      if (reportList.length > 0) {
        await loadReportAnalysis(reportList[0])
      } else {
        setSelectedReport(null)
        setLabResults([])
      }
    } catch (err) {
      setError(err.message || 'Unable to load your reports.')
    } finally {
      setLoading(false)
    }
  }, [loadReportAnalysis])

  useEffect(() => {
    if (authSession?.access_token) {
      loadDashboard()
    }
  }, [authSession?.access_token, loadDashboard])

  const handleFile = async (event) => {
    const file = event.target.files?.[0]
    event.target.value = ''

    if (!file) return

    if (file.type !== 'application/pdf') {
      setError('Please select a PDF file.')
      return
    }

    if (file.size > 10 * 1024 * 1024) {
      setError('PDF size must not exceed 10 MB.')
      return
    }

    setUploading(true)
    setError('')
    setNotice('Uploading your PDF report...')

    try {
      const uploadResponse = await reportsAPI.upload(file)
      const report = uploadResponse.report

      if (!report?.id) {
        throw new Error('Upload succeeded, but report ID was not returned.')
      }

      setNotice('PDF uploaded. Extracting laboratory results...')

      const extraction = await reportsAPI.extractResults(report.id)

      if (
        extraction.status !== 'success' &&
        extraction.status !== 'already_processed'
      ) {
        throw new Error(
          extraction.message || 'Laboratory extraction could not be completed.'
        )
      }

      setNotice('Results extracted. Running clinical interpretation...')

      const interpretation = await reportsAPI.interpret(report.id)

      setLabResults(
        (interpretation.results || []).map(normalizeResult)
      )
      setDisclaimer(interpretation.disclaimer || '')
      setSelectedReport(report)

      const refreshed = await reportsAPI.getAll()
      setReports(refreshed.reports || [])

      setNotice('Report uploaded and interpreted successfully.')
    } catch (err) {
      setError(err.message || 'Unable to process this report.')
    } finally {
      setUploading(false)
    }
  }

  const filteredResults = useMemo(() => {
    return labResults.filter((item) =>
      `${item.name} ${item.short} ${item.status}`
        .toLowerCase()
        .includes(search.toLowerCase())
    )
  }, [labResults, search])

  const normalCount = labResults.filter(
    (item) => item.status === 'NORMAL'
  ).length

  const abnormalCount = labResults.filter(
    (item) => ['LOW', 'HIGH', 'ABNORMAL'].includes(item.status)
  ).length

  const normalPercentage = labResults.length
    ? Math.round((normalCount / labResults.length) * 100)
    : 0

  const handleDownload = async () => {
    if (!selectedReport?.id) return

    try {
      const result = await reportsAPI.download(selectedReport.id)
      window.open(result.download_url, '_blank', 'noopener,noreferrer')
    } catch (err) {
      setError(err.message || 'Unable to download this report.')
    }
  }

  if (!authSession) {
    return <Auth onAuthenticated={handleAuthenticated} />
  }

  return (
    <div className="app-shell">
      <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <div className="brand-mark">
            <Activity size={23} />
          </div>

          <div>
            <div className="brand-name">
              MediLens<span> AI</span>
            </div>
            <div className="brand-caption">CLINICAL INTELLIGENCE</div>
          </div>

          <button
            className="mobile-close"
            onClick={() => setMenuOpen(false)}
            aria-label="Close menu"
          >
            <X size={19} />
          </button>
        </div>

        <div className="workspace-label">WORKSPACE</div>

        <nav className="nav-list">
          {navigation.map(({ label, icon: Icon }) => (
            <button
              key={label}
              className={`nav-item ${activePage === label ? 'active' : ''}`}
              onClick={() => {
                setActivePage(label)
                setMenuOpen(false)
              }}
            >
              <Icon size={18} />
              <span>{label}</span>

              {label === 'Reports' && reports.length > 0 && (
                <span className="nav-count">{reports.length}</span>
              )}
            </button>
          ))}
        </nav>

        <div className="workspace-label tools-label">PREFERENCES</div>

        <nav className="nav-list">
          <button
            className={`nav-item ${activePage === 'Settings' ? 'active' : ''}`}
            onClick={() => setActivePage('Settings')}
          >
            <Settings size={18} />
            <span>Settings</span>
          </button>

          <button
            className={`nav-item ${activePage === 'Help & Support' ? 'active' : ''}`}
            onClick={() => setActivePage('Help & Support')}
          >
            <CircleHelp size={18} />
            <span>Help & Support</span>
          </button>
        </nav>

        <div className="sidebar-bottom">
          <div className="security-card">
            <div className="security-icon">
              <ShieldCheck size={18} />
            </div>

            <div className="security-title">Your data, protected</div>

            <p>
              Designed with privacy and secure health data handling in mind.
            </p>

            <span className="security-link">
              Security overview <ArrowUpRight size={13} />
            </span>
          </div>

          <div className="profile-row">
            <div className="avatar">{userInitial}</div>

            <div className="profile-info">
              <strong>{displayName}</strong>
              <span>Authenticated account</span>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              title="Sign out"
              aria-label="Sign out"
              className="logout-button"
            >
              Sign out
            </button>
          </div>
        </div>
      </aside>

      {menuOpen && (
        <button
          className="sidebar-overlay"
          onClick={() => setMenuOpen(false)}
          aria-label="Close navigation"
        />
      )}

      <main className="main-area">
        <header className="topbar">
          <button
            className="mobile-menu"
            onClick={() => setMenuOpen(true)}
            aria-label="Open menu"
          >
            <Menu size={21} />
          </button>

          <div className="breadcrumb">
            Workspace <ChevronRight size={14} />
            <strong>{activePage}</strong>
          </div>

          <div className="topbar-actions">
            <label className="search-box">
              <Search size={17} />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search lab results..."
              />
              <span className="search-shortcut">⌘ K</span>
            </label>

            <button
              className="icon-button notification-button"
              aria-label="Notifications"
            >
              <Bell size={18} />
              <i />
            </button>

            <div className="top-avatar">{userInitial}</div>
          </div>
        </header>

        <div className="page-content">
          <section className="welcome-row">
            <div>
              <div className="eyebrow">
                <span className="live-dot" /> CLINICAL OVERVIEW
              </div>

              <h1>
                {activePage === 'Overview'
                  ? `${getGreeting()}, ${greetingName}!`
                  : activePage}
              </h1>

              <p className="welcome-subtitle">
                {activePage === 'Overview'
                  ? 'Here’s an overview of your laboratory report analysis.'
                  : `Explore your ${activePage.toLowerCase()} workspace.`}
              </p>
            </div>

            <button
              className="primary-button"
              onClick={() => fileInput.current?.click()}
              disabled={uploading}
            >
              <Upload size={17} />
              {uploading ? 'Processing...' : 'Upload report'}
            </button>

            <input
              ref={fileInput}
              type="file"
              accept=".pdf,application/pdf"
              hidden
              onChange={handleFile}
            />
          </section>

          {(error || notice) && (
            <div className="file-notice">
              {error ? <AlertTriangle size={17} /> : <CheckCircle2 size={17} />}
              <span>{error || notice}</span>
              <button
                onClick={() => {
                  setError('')
                  setNotice('')
                }}
                aria-label="Dismiss message"
              >
                <X size={16} />
              </button>
            </div>
          )}

          {loading && (
            <div className="panel">
              <p>Loading your reports and laboratory results...</p>
            </div>
          )}

          {activePage === 'Overview' && (
            <>
              <section className="stats-grid">
                <article className="stat-card">
                  <div className="stat-top">
                    <span className="stat-label">TOTAL REPORTS</span>
                    <span className="stat-icon green">
                      <FileText size={18} />
                    </span>
                  </div>
                  <div className="stat-value">{reports.length}</div>
                  <div className="stat-foot">
                    <span className="stat-neutral">Your account</span>
                    <span>Uploaded reports</span>
                  </div>
                </article>

                <article className="stat-card">
                  <div className="stat-top">
                    <span className="stat-label">TEST PARAMETERS</span>
                    <span className="stat-icon blue">
                      <FlaskConical size={18} />
                    </span>
                  </div>
                  <div className="stat-value">{labResults.length}</div>
                  <div className="stat-foot">
                    <span className="stat-neutral">Extracted</span>
                    <span>Lab measurements</span>
                  </div>
                </article>

                <article className="stat-card">
                  <div className="stat-top">
                    <span className="stat-label">NORMAL RESULTS</span>
                    <span className="stat-icon green">
                      <CheckCircle2 size={18} />
                    </span>
                  </div>
                  <div className="stat-value">{normalCount}</div>
                  <div className="stat-foot">
                    <span className="positive-dot" />
                    Within reference range
                  </div>
                </article>

                <article className="stat-card">
                  <div className="stat-top">
                    <span className="stat-label">NEEDS REVIEW</span>
                    <span className="stat-icon red">
                      <AlertTriangle size={18} />
                    </span>
                  </div>
                  <div className="stat-value">{abnormalCount}</div>
                  <div className="stat-foot">
                    <span className="stat-neutral">LOW / HIGH</span>
                    <span>Flagged values</span>
                  </div>
                </article>
              </section>

              <section className="content-grid">
                <article className="panel results-panel">
                  <div className="panel-heading">
                    <div>
                      <div className="panel-kicker">LABORATORY ANALYSIS</div>
                      <h2>Test results</h2>
                      <p className="panel-description">
                        Extracted values and reference range comparison
                      </p>
                    </div>

                    <button
                      className="subtle-button"
                      onClick={() => setActivePage('Lab Results')}
                    >
                      View all <ArrowUpRight size={15} />
                    </button>
                  </div>

                  {labResults.length > 0 ? (
                    <>
                      <div className="results-summary">
                        <div className="summary-check">
                          <CheckCircle2 size={18} />
                        </div>
                        <div>
                          <strong>Analysis completed</strong>
                          <span>
                            {normalCount} normal · {abnormalCount} flagged ·{' '}
                            {labResults.length} total parameters
                          </span>
                        </div>
                        <span className="normal-pill">
                          {abnormalCount > 0 ? 'REVIEW' : 'NORMAL'}
                        </span>
                      </div>

                      <div className="table-wrap">
                        <table className="results-table">
                          <thead>
                            <tr>
                              <th>TEST NAME</th>
                              <th>RESULT</th>
                              <th>REFERENCE RANGE</th>
                              <th>STATUS</th>
                            </tr>
                          </thead>
                          <tbody>
                            {filteredResults.slice(0, 6).map((item) => {
                              let position = null

                              if (
                                item.low !== null &&
                                item.high !== null &&
                                item.high > item.low &&
                                Number.isFinite(Number(item.value))
                              ) {
                                position = Math.max(
                                  0,
                                  Math.min(
                                    100,
                                    ((Number(item.value) - item.low) /
                                      (item.high - item.low)) *
                                      100
                                  )
                                )
                              }

                              return (
                                <tr key={item.id}>
                                  <td>
                                    <div className="test-name">
                                      <span className="test-code">
                                        {item.short}
                                      </span>
                                      <strong>{item.name}</strong>
                                    </div>
                                  </td>
                                  <td>
                                    <strong className="result-value">
                                      {item.value}
                                    </strong>
                                    <span className="result-unit">
                                      {' '}{item.unit}
                                    </span>
                                  </td>
                                  <td>
                                    <div className="range-cell">
                                      {position !== null && (
                                        <div className="range-track">
                                          <span
                                            style={{ left: `${position}%` }}
                                          />
                                        </div>
                                      )}
                                      <span>{item.referenceRange}</span>
                                    </div>
                                  </td>
                                  <td>
                                    <span className="status-pill">
                                      <i />
                                      {item.status}
                                    </span>
                                  </td>
                                </tr>
                              )
                            })}

                            {filteredResults.length === 0 && (
                              <tr>
                                <td colSpan="4" className="empty-state">
                                  No matching lab results found.
                                </td>
                              </tr>
                            )}
                          </tbody>
                        </table>
                      </div>

                      <div className="panel-footer">
                        <span>
                          Showing {Math.min(filteredResults.length, 6)} of{' '}
                          {labResults.length} parameters
                        </span>
                        <span>Source: {selectedReport?.file_name || 'Report'}</span>
                      </div>
                    </>
                  ) : (
                    <div className="empty-state">
                      No laboratory results available yet. Upload a supported
                      text-based PDF report to begin.
                    </div>
                  )}
                </article>

                <article className="panel report-panel">
                  <div className="panel-heading">
                    <div>
                      <div className="panel-kicker">DOCUMENT CENTRE</div>
                      <h2>Recent report</h2>
                      <p className="panel-description">
                        Your latest uploaded document
                      </p>
                    </div>
                    <button
                      className="dots-button"
                      aria-label="Refresh reports"
                      onClick={loadDashboard}
                    >
                      <MoreHorizontal size={20} />
                    </button>
                  </div>

                  {selectedReport ? (
                    <>
                      <div className="report-preview">
                        <div className="pdf-icon">
                          <FileText size={25} />
                        </div>
                        <div className="report-meta">
                          <strong>{selectedReport.file_name}</strong>
                          <span>PDF document</span>
                        </div>
                        <span className="processed-tag">
                          <CheckCircle2 size={13} /> Available
                        </span>
                      </div>

                      <div className="report-details">
                        <div>
                          <span>Report ID</span>
                          <strong>#{selectedReport.id}</strong>
                        </div>
                        <div>
                          <span>Parameters extracted</span>
                          <strong>{labResults.length} results</strong>
                        </div>
                        <div>
                          <span>Interpretation</span>
                          <strong className="green-text">
                            {labResults.length ? 'Completed' : 'Pending'}
                          </strong>
                        </div>
                        <div>
                          <span>Analysis type</span>
                          <strong>Reference range</strong>
                        </div>
                      </div>

                      <div className="report-disclaimer">
                        <ShieldCheck size={16} />
                        <span>
                          {disclaimer ||
                            'Automated reference-range comparison only. Not a medical diagnosis.'}
                        </span>
                      </div>

                      <button className="outline-button" onClick={handleDownload}>
                        <ClipboardList size={16} />
                        Download report
                        <ArrowUpRight size={15} />
                      </button>
                    </>
                  ) : (
                    <div className="empty-state">
                      You have not uploaded a report yet.
                    </div>
                  )}
                </article>
              </section>

              <section className="bottom-grid">
                <article className="panel insight-panel">
                  <div className="panel-heading">
                    <div>
                      <div className="panel-kicker">ANALYSIS SUMMARY</div>
                      <h2>Result distribution</h2>
                    </div>
                    <span className="demo-label">LIVE DATA</span>
                  </div>

                  <div className="distribution">
                    <div className="distribution-number">
                      <strong>{normalPercentage}<span>%</span></strong>
                      <small>Normal results</small>
                    </div>
                    <div className="distribution-bar">
                      <span style={{ width: `${normalPercentage}%` }} />
                    </div>
                    <div className="distribution-legend">
                      <span>
                        <i className="legend-green" /> Normal{' '}
                        <strong>{normalCount}</strong>
                      </span>
                      <span>
                        <i className="legend-red" /> Abnormal{' '}
                        <strong>{abnormalCount}</strong>
                      </span>
                    </div>
                  </div>
                </article>

                <article className="panel activity-panel">
                  <div className="panel-heading">
                    <div>
                      <div className="panel-kicker">SYSTEM STATUS</div>
                      <h2>Analysis engine</h2>
                    </div>
                    <span className="online-pill">
                      <i /> READY
                    </span>
                  </div>

                  <div className="engine-row">
                    <div className="engine-icon">
                      <HeartPulse size={20} />
                    </div>
                    <div>
                      <strong>Clinical interpretation</strong>
                      <span>Reference-range comparison service</span>
                    </div>
                    <CheckCircle2 size={18} className="engine-check" />
                  </div>

                  <div className="engine-row">
                    <div className="engine-icon">
                      <Clock3 size={20} />
                    </div>
                    <div>
                      <strong>Report processing</strong>
                      <span>PDF extraction and result storage</span>
                    </div>
                    <CheckCircle2 size={18} className="engine-check" />
                  </div>
                </article>
              </section>
            </>
          )}

          {activePage === 'Reports' && (
            <section className="panel">
              <div className="panel-heading">
                <div>
                  <div className="panel-kicker">DOCUMENT CENTRE</div>
                  <h2>My reports</h2>
                  <p className="panel-description">
                    Reports uploaded to your account
                  </p>
                </div>
                <button className="subtle-button" onClick={loadDashboard}>
                  Refresh <ArrowUpRight size={15} />
                </button>
              </div>

              {reports.length === 0 ? (
                <div className="empty-state">No reports uploaded yet.</div>
              ) : (
                <div className="table-wrap">
                  <table className="results-table">
                    <thead>
                      <tr>
                        <th>FILE NAME</th>
                        <th>REPORT ID</th>
                        <th>STATUS</th>
                        <th>ACTION</th>
                      </tr>
                    </thead>
                    <tbody>
                      {reports.map((report) => (
                        <tr key={report.id}>
                          <td>
                            <div className="test-name">
                              <span className="test-code">
                                <FileText size={15} />
                              </span>
                              <strong>{report.file_name}</strong>
                            </div>
                          </td>
                          <td>#{report.id}</td>
                          <td>
                            <span className="status-pill">
                              <i />
                              {report.status || 'UPLOADED'}
                            </span>
                          </td>
                          <td>
                            <button
                              className="subtle-button"
                              onClick={async () => {
                                setActivePage('Overview')
                                await loadReportAnalysis(report)
                              }}
                            >
                              Analyse <ArrowUpRight size={15} />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}

          {activePage === 'Lab Results' && (
            <section className="panel results-panel">
              <div className="panel-heading">
                <div>
                  <div className="panel-kicker">LABORATORY ANALYSIS</div>
                  <h2>All test results</h2>
                  <p className="panel-description">
                    Results from the selected report
                  </p>
                </div>
              </div>

              {selectedReport && (
                <p className="panel-description">
                  Report: {selectedReport.file_name}
                </p>
              )}

              {labResults.length === 0 ? (
                <div className="empty-state">
                  No laboratory results available. Upload and process a report
                  first.
                </div>
              ) : (
                <div className="table-wrap">
                  <table className="results-table">
                    <thead>
                      <tr>
                        <th>TEST NAME</th>
                        <th>RESULT</th>
                        <th>REFERENCE RANGE</th>
                        <th>STATUS</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredResults.map((item) => (
                        <tr key={item.id}>
                          <td>
                            <div className="test-name">
                              <span className="test-code">{item.short}</span>
                              <strong>{item.name}</strong>
                            </div>
                          </td>
                          <td>
                            <strong className="result-value">{item.value}</strong>
                            <span className="result-unit">{' '}{item.unit}</span>
                          </td>
                          <td>{item.referenceRange}</td>
                          <td>
                            <span className="status-pill">
                              <i />
                              {item.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}


<div className="clinical-explanations">
                <div className="panel-heading">
                  <div>
                    <div className="panel-kicker">CLINICAL INSIGHTS</div>
                    <h2>Clinical Explanations</h2>
                    <p className="panel-description">
                      Educational information based on extracted laboratory values
                    </p>
                  </div>
                </div>

                {labResults.map((item) => (
                  <article className="panel" key={`clinical-${item.id}`}>
                    <div className="panel-heading">
                      <h3>{item.name}</h3>
                      <span className="status-pill">
                        <i />
                        {item.status}
                      </span>
                    </div>

                    <div className="clinical-detail">
                      <strong>What it measures</strong>
                      <p>
                        {item.clinicalExplanation?.what_it_measures ||
                          'Clinical information is not available.'}
                      </p>
                    </div>

                    <div className="clinical-detail">
                      <strong>Possible reasons</strong>
                      <p>
                        {item.clinicalExplanation?.possible_reasons ||
                          item.explanation ||
                          'No additional explanation is available.'}
                      </p>
                    </div>

                    <div className="clinical-detail">
                      <strong>Suggested next step</strong>
                      <p>
                        {item.clinicalExplanation?.suggested_next_step ||
                          'Consult a qualified healthcare professional for interpretation.'}
                      </p>
                    </div>
                  </article>
                ))}
              </div>


              {disclaimer && (
                <div className="report-disclaimer">
                  <ShieldCheck size={16} />
                  <span>{disclaimer}</span>
                </div>
              )}
            </section>
          )}

          {activePage === 'Patients' && (
            <section className="panel">
              <div className="panel-heading">
                <div>
                  <div className="panel-kicker">PATIENT WORKSPACE</div>
                  <h2>Patient profile</h2>
                  <p className="panel-description">
                    Signed-in account information
                  </p>
                </div>
              </div>
              <p>{displayName}</p>
              <p>{authSession?.user?.email || ''}</p>
              <p className="panel-description">
                Patient profile management is available through the backend
                patient API.
              </p>
            </section>
          )}

          {activePage === 'Settings' && (
            <section className="panel">
              <h2>Settings</h2>
              <p className="panel-description">
                Account: {authSession?.user?.email || displayName}
              </p>
              <button className="outline-button" onClick={handleLogout}>
                Sign out
              </button>
            </section>
          )}

          {activePage === 'Help & Support' && (
            <section className="panel">
              <h2>Help & Support</h2>
              <p className="panel-description">
                Upload a text-based laboratory PDF (maximum 10 MB). The current
                extraction engine supports rows containing a test name, numeric
                result, unit and numeric reference range. Scanned PDFs may
                require OCR.
              </p>
            </section>
          )}

          <footer className="page-footer">
            <span>
              © 2026 MediLens AI
              <span className="footer-separator"> · </span>
              Intelligent Clinical Laboratory Analysis
            </span>
            <span>For educational and clinical support purposes</span>
          </footer>
        </div>
      </main>
    </div>
  )
}

export default App
