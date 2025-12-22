import React, { useState } from 'react'
import { api } from '../api'

function ConfigPanels({ accountId, accountInfo, onAction }) {
  const [tradingMode, setTradingMode] = useState(false)
  const [directionOverride, setDirectionOverride] = useState(false)
  const [selectedTiSl, setSelectedTiSl] = useState(null)
  const [selectedTsVol, setSelectedTsVol] = useState(null)
  const [selectedTsEntry, setSelectedTsEntry] = useState(null)
  
  // Input states
  const [tiVolume, setTiVolume] = useState('')
  const [stepSize, setStepSize] = useState('')
  const [hedgeLoss, setHedgeLoss] = useState('')
  const [hedgeReentry, setHedgeReentry] = useState('')
  
  // Defense settings
  const [pingPongPercent, setPingPongPercent] = useState('2.5')
  const [tsTriggerPercent, setTsTriggerPercent] = useState('4')
  const [hedgeTriggerPercent, setHedgeTriggerPercent] = useState('4')
  const [hedgeWaitMinutes, setHedgeWaitMinutes] = useState('60')
  
  // Danger Zone toggles
  const [dangerZone, setDangerZone] = useState({
    hedge: true,
    ultimateHedge: true,
    silent: true,
    hedgedPause: true,
    autoHedge: true,
    quickRecovery: true,
    opp: true
  })

  const tiSlOptions = ['1%', '5%', '10%', '15%', '20%', '25%', '30%', '40%', '50%']
  const tsVolOptions = ['1x', '1.25x', '1.5x', '1.75x', '2x', '2.5x', '3x', '3.5x']
  const tsEntryOptions = ['1%', '5%', '10%', '15%', '20%', '30%', '40%', '50%']

  const toggleDangerZone = (key) => {
    setDangerZone(prev => ({ ...prev, [key]: !prev[key] }))
  }

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  
  // Context menu state
  const [contextMenu, setContextMenu] = useState({
    show: false,
    x: 0,
    y: 0,
    type: null // 'buys', 'sells', or 'all'
  })

  const handleAction = async (actionFn, successMsg) => {
    if (!accountId) return
    setLoading(true)
    setError('')
    try {
      await actionFn()
      if (onAction) onAction()
    } catch (err) {
      setError(err.message || 'Action failed')
      console.error('Action error:', err)
    } finally {
      setLoading(false)
    }
  }

  const handleStart = () => handleAction(() => api.start(accountId), 'Bot started')
  const handleStop = () => handleAction(() => api.stop(accountId), 'Bot stopped')
  const handlePause = () => handleAction(() => api.pause(accountId), 'Bot paused')
  const handlePlay = () => handleAction(() => api.play(accountId), 'Bot resumed')
  const handleBuy = () => handleAction(() => api.buy(accountId), 'Buy order placed')
  const handleSell = () => handleAction(() => api.sell(accountId), 'Sell order placed')
  const handleCloseBuys = () => handleAction(() => api.closeBuys(accountId), 'Buy positions closed')
  const handleCloseSells = () => handleAction(() => api.closeSells(accountId), 'Sell positions closed')
  const handleCloseAll = () => handleAction(() => api.closeAll(accountId), 'All positions closed')
  const handleQuickRecovery = () => handleAction(() => api.quickRecovery(accountId), 'Quick recovery triggered')
  const handleIgnoreRecovery = () => handleAction(() => api.ignoreRecovery(accountId), 'Recovery ignored')
  const handleSilentToggle = () => handleAction(() => api.silentToggle(accountId), 'Silent mode toggled')

  const isTrading = accountInfo?.trading_enabled
  const isPaused = accountInfo?.manual_pause

  return (
    <div className="config-panels">
      {error && (
        <div style={{ 
          gridColumn: '1 / -1',
          padding: '12px', 
          background: '#1f2a3e', 
          border: '1px solid #ef4444', 
          borderRadius: '8px',
          color: '#ef4444',
          marginBottom: '16px'
        }}>
          {error}
        </div>
      )}

      {/* Account Info Panel */}
      {accountInfo && (
        <div className="config-panel">
          <div className="panel-header">
            <div className="panel-title">Account</div>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <div style={{ fontSize: '12px', color: '#9aa3b5' }}>
              Name: {accountInfo.name || accountId}
            </div>
            <div style={{ fontSize: '12px', color: '#9aa3b5' }}>
              Balance: ${accountInfo.balance?.toFixed(2) || '0.00'}
            </div>
            <div style={{ fontSize: '12px', color: '#2dd4bf' }}>
              Equity: ${accountInfo.equity?.toFixed(2) || '0.00'}
            </div>
            <div style={{ marginTop: '8px' }}>
              <span className={`pill ${isTrading ? 'active' : ''}`} style={{ fontSize: '11px', padding: '4px 8px' }}>
                {isTrading ? 'TRADING ON' : 'TRADING OFF'}
              </span>
            </div>
          </div>
        </div>
      )}

      {/* Trading Controls Panel */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">Trading</div>
        </div>
        <div className="button-grid" style={{ gridTemplateColumns: 'repeat(2, 1fr)' }}>
          <button 
            className={`config-btn ${isTrading ? '' : 'active'}`}
            onClick={handleStart}
            disabled={loading || isTrading}
          >
            ► Start
          </button>
          <button 
            className={`config-btn ${!isTrading ? 'active' : ''}`}
            onClick={handleStop}
            disabled={loading || !isTrading}
            style={{ borderColor: isTrading ? '#ef4444' : undefined }}
          >
            ■ Stop
          </button>
          <button 
            className={`config-btn ${isPaused ? '' : 'active'}`}
            onClick={handlePlay}
            disabled={loading || !isTrading || !isPaused}
          >
            ► Play
          </button>
          <button 
            className={`config-btn ${isPaused ? 'active' : ''}`}
            onClick={handlePause}
            disabled={loading || !isTrading || isPaused}
          >
            ⏸ Pause
          </button>
        </div>
      </div>

      {/* Safety Panel */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">Safety</div>
        </div>
        <div className="button-grid" style={{ gridTemplateColumns: 'repeat(2, 1fr)' }}>
          <button className="config-btn" onClick={() => {/* TODO: Hedge & Pause */}}>
            Hedge & Pause
          </button>
          <button className="config-btn" onClick={handleQuickRecovery}>
            Quick Recovery
          </button>
          <button className="config-btn" onClick={handleIgnoreRecovery}>
            Ignore Recovery
          </button>
          <button className="config-btn" onClick={handleSilentToggle}>
            Silent Toggle
          </button>
        </div>
      </div>

      {/* Actions Panel */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">Actions</div>
        </div>
        <div className="button-grid" style={{ gridTemplateColumns: 'repeat(2, 1fr)' }}>
          <button className="config-btn" onClick={handleBuy} disabled={loading}>
            BUY
          </button>
          <button className="config-btn" onClick={handleSell} disabled={loading}>
            SELL
          </button>
          <button
            className="config-btn"
            onClick={handleCloseBuys}
            disabled={loading}
          >
            Close Buys
          </button>
          <button
            className="config-btn"
            onClick={handleCloseSells}
            disabled={loading}
          >
            Close Sells
          </button>
          <button 
            className="config-btn" 
            onClick={() => handleAction(() => api.removeAllSlTp(accountId), 'All TP/SL removed')}
            disabled={loading}
            style={{ borderColor: '#f59e0b', color: '#f59e0b' }}
          >
            Remove S/L T/P
          </button>
          <button
            className="config-btn"
            onClick={handleCloseAll}
            disabled={loading}
            style={{ borderColor: '#ef4444', color: '#ef4444' }}
          >
            Close ALL
          </button>
        </div>
      </div>

      {/* Danger Zone Panel */}
      <div className="config-panel" style={{ borderColor: '#ef4444' }}>
        <div className="panel-header">
          <div className="panel-title" style={{ color: '#ef4444' }}>Danger Zone</div>
        </div>
        <div style={{ fontSize: '11px', color: '#9aa3b5', marginBottom: '10px' }}>Reset all to default</div>
        <button 
          className="btn btn-danger" 
          style={{ width: '100%', fontSize: '12px', padding: '8px' }}
          onClick={() => handleAction(() => api.resetDefaults(accountId), 'Defaults reset')}
          disabled={loading}
        >
          Reset all to default
        </button>
      </div>
      {/* Trading Mode */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">Trading Mode</div>
          <div 
            className={`toggle-switch ${tradingMode ? 'active' : ''}`}
            onClick={() => setTradingMode(!tradingMode)}
          />
        </div>
        <div className="button-grid" style={{ gridTemplateColumns: 'repeat(2, 1fr)' }}>
          <button className="config-btn">Aggressive</button>
          <button className="config-btn active">Normal</button>
        </div>
        <button className="btn btn-secondary" style={{ width: '100%', marginTop: '8px', fontSize: '11px', padding: '4px 8px' }}>Hide</button>
      </div>

      {/* Direction Override */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">Direction Override</div>
          <div 
            className={`toggle-switch ${directionOverride ? 'active' : ''}`}
            onClick={() => setDirectionOverride(!directionOverride)}
          />
        </div>
        <div className="button-grid" style={{ gridTemplateColumns: 'repeat(2, 1fr)' }}>
          <button className="config-btn">Force BUY</button>
          <button className="config-btn">Force SELL</button>
        </div>
        <button className="btn btn-secondary" style={{ width: '100%', marginTop: '8px', fontSize: '11px', padding: '4px 8px' }}>Hide</button>
      </div>

      {/* TI SL Step %} */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">TI SL Step %</div>
          <button className="btn btn-secondary" style={{ fontSize: '11px', padding: '4px 8px' }}>Hide</button>
        </div>
        <div className="button-grid">
          {tiSlOptions.map(opt => (
            <button
              key={opt}
              className={`config-btn ${selectedTiSl === opt ? 'active' : ''}`}
              onClick={() => setSelectedTiSl(opt)}
            >
              {opt}
            </button>
          ))}
        </div>
      </div>

      {/* TS Volume Mult. */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">TS Volume Mult.</div>
          <button className="btn btn-secondary" style={{ fontSize: '11px', padding: '4px 8px' }}>Hide</button>
        </div>
        <div className="button-grid">
          {tsVolOptions.map(opt => (
            <button
              key={opt}
              className={`config-btn ${selectedTsVol === opt ? 'active' : ''}`}
              onClick={() => setSelectedTsVol(opt)}
            >
              {opt}
            </button>
          ))}
        </div>
      </div>

      {/* TI Volume */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">TI Volume</div>
          <button className="btn btn-secondary" style={{ fontSize: '11px', padding: '4px 8px' }}>Hide</button>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <div style={{ fontSize: '11px', color: '#9aa3b5' }}>Current: auto</div>
          <input
            type="text"
            className="input-field"
            placeholder="Enter volume"
            value={tiVolume}
            onChange={(e) => setTiVolume(e.target.value)}
          />
          <div style={{ display: 'flex', gap: '8px' }}>
            <button className="btn btn-primary" style={{ flex: 1, fontSize: '12px', padding: '6px' }}>SET</button>
            <button className="btn btn-secondary" style={{ flex: 1, fontSize: '12px', padding: '6px' }}>RESET</button>
          </div>
        </div>
      </div>

      {/* Step Size */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">Step Size</div>
          <button className="btn btn-secondary" style={{ fontSize: '11px', padding: '4px 8px' }}>Hide</button>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <div style={{ fontSize: '11px', color: '#9aa3b5' }}>Current: 0.02</div>
          <input
            type="text"
            className="input-field"
            placeholder="Enter step size"
            value={stepSize}
            onChange={(e) => setStepSize(e.target.value)}
          />
          <div style={{ display: 'flex', gap: '8px' }}>
            <button className="btn btn-primary" style={{ flex: 1, fontSize: '12px', padding: '6px' }}>SET</button>
            <button className="btn btn-secondary" style={{ flex: 1, fontSize: '12px', padding: '6px' }}>RESET</button>
          </div>
        </div>
      </div>

      {/* Hedge Loss Threshold */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">Hedge Loss Threshold (£)</div>
          <button className="btn btn-secondary" style={{ fontSize: '11px', padding: '4px 8px' }}>Hide</button>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <div style={{ fontSize: '11px', color: '#9aa3b5' }}>Current: £ 100</div>
          <input
            type="text"
            className="input-field"
            placeholder="Enter threshold"
            value={hedgeLoss}
            onChange={(e) => setHedgeLoss(e.target.value)}
          />
          <div style={{ display: 'flex', gap: '8px' }}>
            <button className="btn btn-primary" style={{ flex: 1, fontSize: '12px', padding: '6px' }}>SET</button>
            <button className="btn btn-secondary" style={{ flex: 1, fontSize: '12px', padding: '6px' }}>RESET</button>
          </div>
        </div>
      </div>

      {/* TS Entry Offset %} */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">TS Entry Offset %</div>
          <button className="btn btn-secondary" style={{ fontSize: '11px', padding: '4px 8px' }}>Hide</button>
        </div>
        <div className="button-grid">
          {tsEntryOptions.map(opt => (
            <button
              key={opt}
              className={`config-btn ${selectedTsEntry === opt ? 'active' : ''}`}
              onClick={() => setSelectedTsEntry(opt)}
            >
              {opt}
            </button>
          ))}
        </div>
      </div>

      {/* Defense Settings */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">Defense Settings</div>
          <button className="btn btn-secondary" style={{ fontSize: '11px', padding: '4px 8px' }}>Hide</button>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          <div>
            <div style={{ fontSize: '11px', color: '#9aa3b5', marginBottom: '4px' }}>Ping-Pong % (Current: {pingPongPercent})</div>
            <input
              type="text"
              className="input-field"
              value={pingPongPercent}
              onChange={(e) => setPingPongPercent(e.target.value)}
            />
          </div>
          <div>
            <div style={{ fontSize: '11px', color: '#9aa3b5', marginBottom: '4px' }}>TS Trigger % (Current: {tsTriggerPercent})</div>
            <input
              type="text"
              className="input-field"
              value={tsTriggerPercent}
              onChange={(e) => setTsTriggerPercent(e.target.value)}
            />
          </div>
          <div>
            <div style={{ fontSize: '11px', color: '#9aa3b5', marginBottom: '4px' }}>Hedge Trigger % (Current: {hedgeTriggerPercent})</div>
            <input
              type="text"
              className="input-field"
              value={hedgeTriggerPercent}
              onChange={(e) => setHedgeTriggerPercent(e.target.value)}
            />
          </div>
          <div>
            <div style={{ fontSize: '11px', color: '#9aa3b5', marginBottom: '4px' }}>Hedge Wait (min) (Current: {hedgeWaitMinutes})</div>
            <input
              type="text"
              className="input-field"
              value={hedgeWaitMinutes}
              onChange={(e) => setHedgeWaitMinutes(e.target.value)}
            />
          </div>
          <div style={{ display: 'flex', gap: '8px', marginTop: '4px' }}>
            <button className="btn btn-primary" style={{ flex: 1, fontSize: '12px', padding: '6px' }}>Apply Defence</button>
            <button className="btn btn-secondary" style={{ flex: 1, fontSize: '12px', padding: '6px' }}>Reset Defence</button>
          </div>
        </div>
      </div>

      {/* Hedge Re-entry Distance */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">Hedge Re-entry Distance (£)</div>
          <button className="btn btn-secondary" style={{ fontSize: '11px', padding: '4px 8px' }}>Hide</button>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <div style={{ fontSize: '11px', color: '#9aa3b5' }}>Current: € 5</div>
          <input
            type="text"
            className="input-field"
            placeholder="Enter distance"
            value={hedgeReentry}
            onChange={(e) => setHedgeReentry(e.target.value)}
          />
          <div style={{ display: 'flex', gap: '8px' }}>
            <button className="btn btn-primary" style={{ flex: 1, fontSize: '12px', padding: '6px' }}>SET</button>
            <button className="btn btn-secondary" style={{ flex: 1, fontSize: '12px', padding: '6px' }}>RESET</button>
          </div>
        </div>
      </div>

      {/* Danger Zone */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">Danger Zone</div>
          <button className="btn btn-secondary" style={{ fontSize: '11px', padding: '4px 8px' }}>Hide</button>
        </div>
        <div style={{ fontSize: '11px', color: '#9aa3b5', marginBottom: '10px' }}>Reset all to default</div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          {Object.entries(dangerZone).map(([key, active]) => (
            <div key={key} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '12px', textTransform: 'capitalize' }}>{key.replace(/([A-Z])/g, ' $1').trim()}</span>
              <div 
                className={`toggle-switch ${active ? 'active' : ''}`}
                onClick={() => toggleDangerZone(key)}
              />
            </div>
          ))}
        </div>
      </div>

      {/* Indicator */}
      <div className="config-panel">
        <div className="panel-header">
          <div className="panel-title">Indicator</div>
          <button className="btn btn-secondary" style={{ fontSize: '11px', padding: '4px 8px' }}>Hide</button>
        </div>
        <div className="button-grid" style={{ gridTemplateColumns: 'repeat(2, 1fr)' }}>
          <button className="config-btn">RSI</button>
          <button className="config-btn">SOLDIER</button>
          <button className="config-btn">GENERAL</button>
          <button className="config-btn">MARKET REGIME</button>
        </div>
      </div>

      {/* Context Menu */}
      {contextMenu.show && (
        <>
          <div 
            style={{
              position: 'fixed',
              top: 0,
              left: 0,
              right: 0,
              bottom: 0,
              zIndex: 999
            }}
            onClick={() => setContextMenu({ show: false, x: 0, y: 0, type: null })}
          />
          <div
            style={{
              position: 'fixed',
              top: contextMenu.y,
              left: contextMenu.x,
              backgroundColor: '#1a1d29',
              border: '1px solid #2d3142',
              borderRadius: '4px',
              padding: '4px',
              zIndex: 1000,
              minWidth: '150px',
              boxShadow: '0 4px 6px rgba(0, 0, 0, 0.3)'
            }}
          >
            <button
              className="config-btn"
              style={{
                width: '100%',
                marginBottom: '4px',
                fontSize: '12px',
                padding: '8px',
                backgroundColor: '#22c55e',
                borderColor: '#22c55e',
                color: 'white'
              }}
              onClick={async () => {
                setContextMenu({ show: false, x: 0, y: 0, type: null })
                if (contextMenu.type === 'buys') {
                  await handleAction(() => api.closeProfitableBuys(accountId), 'Profitable BUYs closed')
                } else if (contextMenu.type === 'sells') {
                  await handleAction(() => api.closeProfitableSells(accountId), 'Profitable SELLs closed')
                } else if (contextMenu.type === 'all') {
                  await handleAction(() => api.closeProfitableAll(accountId), 'All profitable trades closed')
                }
              }}
            >
              Profit
            </button>
            <button
              className="config-btn"
              style={{
                width: '100%',
                fontSize: '12px',
                padding: '8px',
                backgroundColor: '#ef4444',
                borderColor: '#ef4444',
                color: 'white'
              }}
              onClick={async () => {
                setContextMenu({ show: false, x: 0, y: 0, type: null })
                if (contextMenu.type === 'buys') {
                  await handleAction(() => api.closeLosingBuys(accountId), 'Losing BUYs closed')
                } else if (contextMenu.type === 'sells') {
                  await handleAction(() => api.closeLosingLls(accountId), 'Losing SELLs closed')
                } else if (contextMenu.type === 'all') {
                  await handleAction(() => api.closeLosingAll(accountId), 'All losing trades closed')
                }
              }}
            >
              Loss
            </button>
          </div>
        </>
      )}
    </div>
  )
}

export default ConfigPanels
