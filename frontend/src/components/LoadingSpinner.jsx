import React from 'react'

function LoadingSpinner({ size = 'medium', message = 'Loading...', fullscreen = false }) {
  const sizeMap = {
    small: '20px',
    medium: '40px',
    large: '60px'
  }
  
  const spinnerSize = sizeMap[size] || sizeMap.medium
  
  const spinnerStyle = {
    width: spinnerSize,
    height: spinnerSize,
    border: '3px solid rgba(255, 255, 255, 0.1)',
    borderTop: '3px solid #3b82f6',
    borderRadius: '50%',
    animation: 'spin 0.8s linear infinite'
  }
  
  const containerStyle = fullscreen ? {
    position: 'fixed',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    background: 'rgba(0, 0, 0, 0.5)',
    zIndex: 10001,
    backdropFilter: 'blur(4px)'
  } : {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    padding: '20px'
  }
  
  return (
    <div style={containerStyle}>
      <div style={spinnerStyle}></div>
      {message && (
        <div style={{
          marginTop: '16px',
          color: 'var(--text-color)',
          fontSize: '14px',
          fontWeight: '500'
        }}>
          {message}
        </div>
      )}
      <style>{`
        @keyframes spin {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  )
}

export default LoadingSpinner

