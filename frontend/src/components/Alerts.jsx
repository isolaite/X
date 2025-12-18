import React from 'react'

function Alerts({ alerts }) {
  if (alerts.length === 0) return null

  return (
    <div className="alerts-container">
      {alerts.slice(0, 5).map((alert, idx) => (
        <div key={alert.ts || idx} className="alert-item">
          {new Date(alert.ts || Date.now()).toLocaleTimeString()} — {alert.msg}
        </div>
      ))}
    </div>
  )
}

export default Alerts
