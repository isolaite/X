import React, { useState } from 'react'

function Login({ onLogin, error }) {
  const [username, setUsername] = useState('admin')
  const [password, setPassword] = useState('changeme')

  const handleSubmit = (e) => {
    e.preventDefault()
    onLogin(username, password)
  }

  return (
    <div className="login-container">
      <div className="login-card">
        <div className="brand-dot" style={{ margin: '0 auto 20px' }} />
        <h1 style={{ textAlign: 'center', marginBottom: '8px' }}>Trade Control</h1>
        <p style={{ textAlign: 'center', color: '#9aa3b5', marginBottom: '24px' }}>
          Login to access trading controls
        </p>
        <form onSubmit={handleSubmit}>
          <div style={{ marginBottom: '16px' }}>
            <label className="input-label">Username</label>
            <input
              type="text"
              className="input"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Enter username"
              autoFocus
            />
          </div>
          <div style={{ marginBottom: '24px' }}>
            <label className="input-label">Password</label>
            <input
              type="password"
              className="input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter password"
            />
          </div>
          {error && (
            <div className="error-message" style={{ marginBottom: '16px', padding: '12px', background: '#1f2937', border: '1px solid #b91c1c', borderRadius: '8px', color: '#fca5a5' }}>
              {error}
            </div>
          )}
          <button type="submit" className="btn" style={{ width: '100%' }}>
            Login
          </button>
        </form>
      </div>
    </div>
  )
}

export default Login

