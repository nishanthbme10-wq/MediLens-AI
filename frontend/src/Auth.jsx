import { useState } from 'react'
import { Activity, Mail, Lock, UserRound, Eye, EyeOff, ArrowRight, ShieldCheck } from 'lucide-react'
import { authAPI } from './api'
import './Auth.css'

function Auth({ onAuthenticated }) {
  const [mode, setMode] = useState('login')
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const changeMode = (nextMode) => {
    setMode(nextMode)
    setError('')
    setMessage('')
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setMessage('')
    setLoading(true)

    try {
      if (mode === 'signup') {
        const result = await authAPI.signup({
          full_name: fullName.trim(),
          email: email.trim(),
          password,
        })

        if (result.access_token) {
          onAuthenticated(result)
        } else {
          setMessage(result.message || 'Account created. Please verify your email before logging in.')
          setMode('login')
          setPassword('')
        }
      } else if (mode === 'login') {
        const result = await authAPI.login({
          email: email.trim(),
          password,
        })

        onAuthenticated(result)
      } else {
        const result = await authAPI.forgotPassword(email.trim())
        setMessage(result.message || 'Password reset email request submitted.')
      }
    } catch (err) {
      setError(err.message || 'Unable to complete your request.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="auth-page">
      <div className="auth-decoration auth-decoration-one" />
      <div className="auth-decoration auth-decoration-two" />

      <section className="auth-card">
        <div className="auth-brand">
          <div className="auth-brand-icon"><Activity size={25} /></div>
          <div>
            <div className="auth-brand-name">MediLens<span> AI</span></div>
            <div className="auth-brand-caption">CLINICAL INTELLIGENCE</div>
          </div>
        </div>

        <div className="auth-heading">
          <div className="auth-kicker">
            <span className="auth-live-dot" />
            SECURE HEALTH WORKSPACE
          </div>

          <h1>
            {mode === 'login' && 'Welcome back'}
            {mode === 'signup' && 'Create your account'}
            {mode === 'forgot' && 'Reset your password'}
          </h1>

          <p>
            {mode === 'login' && 'Sign in to access your clinical workspace.'}
            {mode === 'signup' && 'Create an account to get started with MediLens AI.'}
            {mode === 'forgot' && 'Enter your email to receive a password reset link.'}
          </p>
        </div>

        {error && <div className="auth-alert auth-error">{error}</div>}
        {message && <div className="auth-alert auth-success">{message}</div>}

        <form className="auth-form" onSubmit={handleSubmit}>
          {mode === 'signup' && (
            <label className="auth-field">
              <span>FULL NAME</span>
              <div className="auth-input-wrap">
                <UserRound size={17} />
                <input
                  type="text"
                  placeholder="Enter your full name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  minLength={2}
                  maxLength={100}
                  required
                />
              </div>
            </label>
          )}

          <label className="auth-field">
            <span>EMAIL ADDRESS</span>
            <div className="auth-input-wrap">
              <Mail size={17} />
              <input
                type="email"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
          </label>

          {mode !== 'forgot' && (
            <label className="auth-field">
              <span>PASSWORD</span>
              <div className="auth-input-wrap">
                <Lock size={17} />
                <input
                  type={showPassword ? 'text' : 'password'}
                  placeholder={mode === 'signup' ? 'Minimum 8 characters' : 'Enter your password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  minLength={mode === 'signup' ? 8 : undefined}
                  maxLength={128}
                  required
                />
                <button
                  type="button"
                  className="auth-eye"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label="Toggle password visibility"
                >
                  {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </div>
            </label>
          )}

          {mode === 'login' && (
            <div className="auth-forgot-row">
              <button type="button" onClick={() => changeMode('forgot')}>
                Forgot password?
              </button>
            </div>
          )}

          <button className="auth-submit" type="submit" disabled={loading}>
            {loading ? 'Please wait...' : (
              <>
                {mode === 'login' && 'Sign in'}
                {mode === 'signup' && 'Create account'}
                {mode === 'forgot' && 'Send reset link'}
                <ArrowRight size={17} />
              </>
            )}
          </button>
        </form>

        <div className="auth-switch">
          {mode === 'login' && (
            <>Don't have an account? <button onClick={() => changeMode('signup')}>Create account</button></>
          )}
          {mode === 'signup' && (
            <>Already have an account? <button onClick={() => changeMode('login')}>Sign in</button></>
          )}
          {mode === 'forgot' && (
            <button onClick={() => changeMode('login')}>Back to sign in</button>
          )}
        </div>

        <div className="auth-security">
          <ShieldCheck size={16} />
          <span>Secure authentication · Protected access</span>
        </div>
      </section>

      <footer className="auth-footer">
        © 2026 MediLens AI · Intelligent Clinical Laboratory Analysis
      </footer>
    </main>
  )
}

export default Auth