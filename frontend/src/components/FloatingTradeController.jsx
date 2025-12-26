import React, { useState, useEffect, useRef, useCallback } from 'react'
import { api } from '../api'

function FloatingTradeController({ accountId, accountInfo, currentPrice, trades = [], onRefresh, activeTab, controllerId = 'default', attachedChartId = null, onClose, isStuck: propIsStuck = false, initialSymbol = '' }) {
  const [isVisible, setIsVisible] = useState(() => {
    const saved = localStorage.getItem('floatingTradeController')
    if (saved) {
      try {
        const parsed = JSON.parse(saved)
        return parsed.visible !== false
      } catch (e) {
        return true
      }
    }
    return false // Hidden by default
  })
  const [isCollapsed, setIsCollapsed] = useState(() => {
    const saved = localStorage.getItem(`floatingTradeController_${controllerId}`)
    if (saved) {
      try {
        const parsed = JSON.parse(saved)
        return parsed.collapsed === true
      } catch (e) {
        return false
      }
    }
    return false
  })
  const [position, setPosition] = useState(() => {
    const saved = localStorage.getItem('floatingTradeController')
    if (saved) {
      try {
        const parsed = JSON.parse(saved)
        return parsed.position || { x: 100, y: 100 }
      } catch (e) {
        return { x: 100, y: 100 }
      }
    }
    return { x: 100, y: 100 }
  })
  const [isStuck, setIsStuck] = useState(() => {
    // Use prop if provided, otherwise check localStorage
    if (propIsStuck) return true
    const saved = localStorage.getItem(`floatingTradeController_${controllerId}`)
    if (saved) {
      try {
        const parsed = JSON.parse(saved)
        return parsed.stuck === true
      } catch (e) {
        return false
      }
    }
    return false
  })
  
  // Update isStuck when prop changes
  useEffect(() => {
    if (propIsStuck !== undefined && propIsStuck !== isStuck) {
      setIsStuck(propIsStuck)
    }
  }, [propIsStuck, isStuck])

  const [symbol, setSymbol] = useState(() => {
    // Use initialSymbol prop if provided (from controller config)
    if (initialSymbol) return initialSymbol
    const saved = localStorage.getItem(`floatingTradeController_${controllerId}`)
    if (saved) {
      try {
        const parsed = JSON.parse(saved)
        return parsed.symbol || ''
      } catch (e) {
        return ''
      }
    }
    return ''
  })
  
  // Update symbol when initialSymbol prop changes (for newly created controllers)
  useEffect(() => {
    if (initialSymbol && initialSymbol !== symbol) {
      setSymbol(initialSymbol)
    }
  }, [initialSymbol])
  const [showSymbolDropdown, setShowSymbolDropdown] = useState(false)
  const [savedCharts, setSavedCharts] = useState(() => {
    const saved = localStorage.getItem('savedCharts')
    return saved ? JSON.parse(saved) : []
  })

  const [volume, setVolume] = useState(0.01)
  const [volumeInput, setVolumeInput] = useState('0.01')
  const [isVolumeEditing, setIsVolumeEditing] = useState(false)
  const [useStop, setUseStop] = useState(false)
  const [livePrice, setLivePrice] = useState(currentPrice || 4299.50)

  const dragRef = useRef({ isDragging: false, startX: 0, startY: 0, offsetX: 0, offsetY: 0 })
  const symbolInputRef = useRef(null)
  const dropdownRef = useRef(null)

  // Listen for saved charts updates
  useEffect(() => {
    const handleStorageChange = () => {
      const saved = localStorage.getItem('savedCharts')
      if (saved) {
        setSavedCharts(JSON.parse(saved))
      }
    }
    window.addEventListener('savedChartsUpdated', handleStorageChange)
    window.addEventListener('storage', (e) => {
      if (e.key === 'savedCharts') {
        handleStorageChange()
      }
    })
    return () => {
      window.removeEventListener('savedChartsUpdated', handleStorageChange)
      window.removeEventListener('storage', handleStorageChange)
    }
  }, [])

  // Auto-detect symbol based on context
  useEffect(() => {
    // Only auto-detect if symbol is empty or we're on Charts page (to update when chart changes)
    const shouldAutoDetect = !symbol || activeTab === 'Charts'

    if (!shouldAutoDetect) return

    if (activeTab === 'Trade') {
      // On Trade page, use the default symbol (XAUUSD)
      if (!symbol) {
        setSymbol('XAUUSD')
      }
    } else if (activeTab === 'Charts') {
      // On Charts page, detect from fullscreen chart or attached chart
      const checkChartSymbol = () => {
        if (attachedChartId) {
          // Find the chart by ID
          const chartElement = document.querySelector(`[data-chart-id="${attachedChartId}"]`)
          if (chartElement) {
            const chartSymbol = chartElement.getAttribute('data-symbol')
            if (chartSymbol) {
              setSymbol(chartSymbol)
              return
            }
          }
        }
        // Check for fullscreen chart (only if no attached chart or symbol is empty)
        if (!symbol || !attachedChartId) {
          const fullscreenChart = document.querySelector('.chart-wrapper.fullscreen')
          if (fullscreenChart) {
            const chartSymbol = fullscreenChart.getAttribute('data-symbol')
            if (chartSymbol) {
              setSymbol(chartSymbol)
            }
          }
        }
      }
      checkChartSymbol()
      const observer = new MutationObserver(checkChartSymbol)
      observer.observe(document.body, {
        childList: true,
        subtree: true,
        attributes: true,
        attributeFilter: ['class', 'data-symbol', 'data-chart-id']
      })
      return () => observer.disconnect()
    }
  }, [activeTab, attachedChartId])

  // Check if any chart is fullscreen (only if not stuck)
  useEffect(() => {
    if (isStuck) {
      setIsVisible(true)
      return
    }

    const checkFullscreen = () => {
      const fullscreenChart = document.querySelector('.chart-wrapper.fullscreen')
      const isFullscreen = !!fullscreenChart
      setIsVisible(isFullscreen)
      
      // If chart is not fullscreen and controller is attached to a chart, collapse it by default
      if (!isFullscreen && attachedChartId) {
        const chartElement = document.querySelector(`[data-chart-id="${attachedChartId}"]`)
        if (chartElement && !chartElement.classList.contains('fullscreen')) {
          // Chart is minimized - collapse controller
          if (!isCollapsed) {
            setIsCollapsed(true)
            const saved = localStorage.getItem(`floatingTradeController_${controllerId}`)
            if (saved) {
              const parsed = JSON.parse(saved)
              parsed.collapsed = true
              localStorage.setItem(`floatingTradeController_${controllerId}`, JSON.stringify(parsed))
            }
          }
        } else if (chartElement && chartElement.classList.contains('fullscreen')) {
          // Chart is fullscreen - expand controller
          if (isCollapsed) {
            setIsCollapsed(false)
            const saved = localStorage.getItem(`floatingTradeController_${controllerId}`)
            if (saved) {
              const parsed = JSON.parse(saved)
              parsed.collapsed = false
              localStorage.setItem(`floatingTradeController_${controllerId}`, JSON.stringify(parsed))
            }
          }
        }
      }
    }

    checkFullscreen()
    const observer = new MutationObserver(checkFullscreen)
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ['class']
    })

    return () => observer.disconnect()
  }, [isStuck, attachedChartId, isCollapsed, controllerId])

  // Save state to localStorage
  useEffect(() => {
    localStorage.setItem(`floatingTradeController_${controllerId}`, JSON.stringify({
      visible: isVisible,
      collapsed: isCollapsed,
      position,
      stuck: isStuck,
      symbol
    }))
  }, [isVisible, isCollapsed, position, isStuck, symbol, controllerId])

  // Update live price
  useEffect(() => {
    if (currentPrice) {
      setLivePrice(currentPrice)
    }
  }, [currentPrice])

  // Calculate prices
  const buyTrades = trades.filter(t => t.direction === 'BUY')
  const sellTrades = trades.filter(t => t.direction === 'SELL')
  const sellPrice = sellTrades.length > 0 
    ? (sellTrades[0].price_current || sellTrades[0].price_open)?.toFixed(2) 
    : livePrice?.toFixed(2) || '0.00'
  const buyPrice = buyTrades.length > 0 
    ? (buyTrades[0].price_current || buyTrades[0].price_open)?.toFixed(2) 
    : livePrice?.toFixed(2) || '0.00'

  // Handlers
  const handleBuy = async () => {
    try {
      await api.manualBuy(accountId, volume, symbol)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Buy error:', error)
    }
  }

  const handleSell = async () => {
    try {
      await api.manualSell(accountId, volume, symbol)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Sell error:', error)
    }
  }

  const handleCloseBuys = async () => {
    try {
      await api.manualCloseBuys(accountId)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Close buys error:', error)
    }
  }

  const handleCloseSells = async () => {
    try {
      await api.manualCloseSells(accountId)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Close sells error:', error)
    }
  }

  const handleCloseAll = async () => {
    try {
      await api.manualCloseAll(accountId)
      if (onRefresh) onRefresh()
    } catch (error) {
      console.error('Close all error:', error)
    }
  }

  const handleUseStop = () => {
    setUseStop(!useStop)
  }

  const handleVolumeUp = () => {
    const newVolume = volume + 0.01
    setVolume(newVolume)
    setVolumeInput(newVolume.toFixed(2))
  }

  const handleVolumeDown = () => {
    const newVolume = Math.max(0.01, volume - 0.01)
    setVolume(newVolume)
    setVolumeInput(newVolume.toFixed(2))
  }

  const handleVolumeFocus = (e) => {
    setIsVolumeEditing(true)
    setVolumeInput('')
  }

  const handleVolumeChange = (e) => {
    setVolumeInput(e.target.value)
  }

  const handleVolumeKeyDown = (e) => {
    if (e.key === 'Enter') {
      e.preventDefault()
      e.target.blur()
    }
  }

  const handleVolumeBlur = (e) => {
    setIsVolumeEditing(false)
    const inputValue = e.target.value.trim()
    if (inputValue === '') {
      setVolumeInput(volume.toFixed(2))
      return
    }
    const value = parseFloat(inputValue)
    if (isNaN(value) || value < 0.01) {
      setVolumeInput(volume.toFixed(2))
      if (isNaN(value) || value < 0.01) {
        setVolume(0.01)
        setVolumeInput('0.01')
      }
    } else {
      setVolume(value)
      setVolumeInput(value.toFixed(2))
    }
  }

  const quickVolumeOptions = [0.01, 0.02, 0.05, 0.1, 0.2]
  
  const handleQuickVolume = (increment) => {
    const newVolume = volume + increment
    setVolume(newVolume)
    setVolumeInput(newVolume.toFixed(2))
    setIsVolumeEditing(false)
  }

  // Drag handlers
  const handleDragStart = (e) => {
    e.preventDefault()
    dragRef.current = {
      isDragging: true,
      startX: e.clientX,
      startY: e.clientY,
      offsetX: e.clientX - position.x,
      offsetY: e.clientY - position.y
    }
    document.addEventListener('mousemove', handleDragMove)
    document.addEventListener('mouseup', handleDragEnd)
  }

  const handleDragMove = useCallback((e) => {
    if (!dragRef.current.isDragging) return
    const newX = e.clientX - dragRef.current.offsetX
    const newY = e.clientY - dragRef.current.offsetY
    setPosition({
      x: Math.max(0, Math.min(window.innerWidth - 200, newX)),
      y: Math.max(0, Math.min(window.innerHeight - 100, newY))
    })
  }, [])

  const handleDragEnd = useCallback(() => {
    dragRef.current.isDragging = false
    document.removeEventListener('mousemove', handleDragMove)
    document.removeEventListener('mouseup', handleDragEnd)
  }, [handleDragMove])


  // Handle symbol input change
  const handleSymbolChange = (e) => {
    setSymbol(e.target.value.toUpperCase())
  }

  // Handle symbol selection from dropdown
  const handleSymbolSelect = (selectedSymbol) => {
    setSymbol(selectedSymbol)
    setShowSymbolDropdown(false)
  }

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target) &&
          symbolInputRef.current && !symbolInputRef.current.contains(e.target)) {
        setShowSymbolDropdown(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  // Context menu for stick/unstick and duplicate (on Charts page)
  const handleContextMenu = (e) => {
    e.preventDefault()
    if (activeTab === 'Charts') {
      // Show context menu with duplicate option
      const menu = document.createElement('div')
      menu.className = 'trade-controller-context-menu'
      menu.style.position = 'fixed'
      menu.style.left = `${e.clientX}px`
      menu.style.top = `${e.clientY}px`
      menu.style.zIndex = '10004'
      menu.style.background = '#ffffff'
      menu.style.border = '1px solid #e5e7eb'
      menu.style.borderRadius = '6px'
      menu.style.boxShadow = '0 4px 12px rgba(0, 0, 0, 0.15)'
      menu.style.padding = '4px'
      menu.style.minWidth = '150px'

      const duplicateItem = document.createElement('div')
      duplicateItem.className = 'context-menu-item'
      duplicateItem.style.padding = '8px 12px'
      duplicateItem.style.cursor = 'pointer'
      duplicateItem.style.fontSize = '14px'
      duplicateItem.style.color = '#111827'
      duplicateItem.textContent = 'Duplicate'
      duplicateItem.onmouseenter = () => duplicateItem.style.background = '#f3f4f6'
      duplicateItem.onmouseleave = () => duplicateItem.style.background = 'transparent'
      duplicateItem.onclick = () => {
        if (window.duplicateTradeController) {
          // Try to detect the current fullscreen chart ID
          let chartIdToAttach = attachedChartId
          const fullscreenChart = document.querySelector('.chart-wrapper.fullscreen')
          if (fullscreenChart && !chartIdToAttach) {
            chartIdToAttach = fullscreenChart.getAttribute('data-chart-id')
          }
          
          window.duplicateTradeController({
            symbol,
            position: { x: position.x + 20, y: position.y + 20 },
            volume,
            attachedChartId: chartIdToAttach,
            isStuck: false
          })
        }
        document.body.removeChild(menu)
      }
      menu.appendChild(duplicateItem)

      const closeItem = document.createElement('div')
      closeItem.className = 'context-menu-item'
      closeItem.style.padding = '8px 12px'
      closeItem.style.cursor = 'pointer'
      closeItem.style.fontSize = '14px'
      closeItem.style.color = '#111827'
      closeItem.textContent = 'Close'
      closeItem.onmouseenter = () => closeItem.style.background = '#f3f4f6'
      closeItem.onmouseleave = () => closeItem.style.background = 'transparent'
      closeItem.onclick = () => {
        if (onClose) {
          onClose()
        }
        document.body.removeChild(menu)
      }
      menu.appendChild(closeItem)

      const closeAllItem = document.createElement('div')
      closeAllItem.className = 'context-menu-item'
      closeAllItem.style.padding = '8px 12px'
      closeAllItem.style.cursor = 'pointer'
      closeAllItem.style.fontSize = '14px'
      closeAllItem.style.color = '#ef4444'
      closeAllItem.textContent = 'Close All'
      closeAllItem.onmouseenter = () => closeAllItem.style.background = '#fee2e2'
      closeAllItem.onmouseleave = () => closeAllItem.style.background = 'transparent'
      closeAllItem.onclick = () => {
        if (window.closeAllTradeControllers) {
          window.closeAllTradeControllers()
        }
        document.body.removeChild(menu)
      }
      menu.appendChild(closeAllItem)

      const stickItem = document.createElement('div')
      stickItem.className = 'context-menu-item'
      stickItem.style.padding = '8px 12px'
      stickItem.style.cursor = 'pointer'
      stickItem.style.fontSize = '14px'
      stickItem.style.color = '#111827'
      stickItem.textContent = isStuck ? 'Unstick' : 'Stick to all pages'
      stickItem.onmouseenter = () => stickItem.style.background = '#f3f4f6'
      stickItem.onmouseleave = () => stickItem.style.background = 'transparent'
      stickItem.onclick = () => {
        setIsStuck(!isStuck)
        document.body.removeChild(menu)
      }
      menu.appendChild(stickItem)

      document.body.appendChild(menu)
      const removeMenu = () => {
        if (document.body.contains(menu)) {
          document.body.removeChild(menu)
        }
        document.removeEventListener('click', removeMenu)
      }
      setTimeout(() => document.addEventListener('click', removeMenu), 0)
    } else {
      // On other pages, just show stick/unstick
      const confirmStick = window.confirm(isStuck ? 'Unstick trade controller from all pages?' : 'Stick trade controller to all pages?')
      if (confirmStick) {
        setIsStuck(!isStuck)
      }
    }
  }

  useEffect(() => {
    return () => {
      document.removeEventListener('mousemove', handleDragMove)
      document.removeEventListener('mouseup', handleDragEnd)
    }
  }, [handleDragMove, handleDragEnd])

  if (!isVisible && !isStuck) return null
  if (!accountId) return null

  return (
    <div 
      className={`floating-trade-controller ${isStuck ? 'stuck' : ''}`}
      style={{
        position: 'fixed',
        left: `${position.x}px`,
        top: `${position.y}px`,
        zIndex: 10002,
        display: 'flex',
        flexDirection: 'column',
        gap: '8px',
        pointerEvents: 'auto'
      }}
      onContextMenu={handleContextMenu}
    >
      {/* Collapse/Expand Button and Close Button */}
      <div 
        className="floating-trade-header"
        onMouseDown={handleDragStart}
        style={{ cursor: 'grab', userSelect: 'none', display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0 4px' }}
      >
        <button
          className="floating-trade-btn"
          onClick={(e) => {
            e.stopPropagation()
            e.preventDefault()
            const newCollapsed = !isCollapsed
            setIsCollapsed(newCollapsed)
            // Save to localStorage immediately
            const saved = localStorage.getItem(`floatingTradeController_${controllerId}`)
            if (saved) {
              const parsed = JSON.parse(saved)
              parsed.collapsed = newCollapsed
              localStorage.setItem(`floatingTradeController_${controllerId}`, JSON.stringify(parsed))
            }
          }}
          title={isCollapsed ? 'Expand' : 'Collapse'}
          style={{ background: 'transparent', border: 'none', cursor: 'pointer', padding: '4px', zIndex: 10004, position: 'relative' }}
        >
          <i className={`fa-solid fa-chevron-${isCollapsed ? 'down' : 'up'}`} style={{ color: '#6b7280', fontSize: '12px' }}></i>
        </button>
        {onClose && (
          <button
            className="floating-trade-close-btn"
            onClick={(e) => {
              e.stopPropagation()
              e.preventDefault()
              if (onClose) {
                onClose()
              }
            }}
            title="Close"
            style={{ 
              background: 'transparent', 
              border: 'none', 
              cursor: 'pointer', 
              padding: '4px 8px',
              color: '#6b7280',
              fontSize: '14px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              zIndex: 10004,
              position: 'relative'
            }}
            onMouseEnter={(e) => e.target.style.color = '#ef4444'}
            onMouseLeave={(e) => e.target.style.color = '#6b7280'}
          >
            <i className="fa-solid fa-times"></i>
          </button>
        )}
      </div>
      
      {!isCollapsed && (
        <>
          {/* Symbol Input Bar */}
          <div style={{ display: 'flex', gap: '4px', alignItems: 'center', position: 'relative' }}>
            <input
              ref={symbolInputRef}
              type="text"
              value={symbol}
              onChange={handleSymbolChange}
              placeholder="Symbol (e.g., XAUUSD)"
              style={{
                fontSize: '11px',
                padding: '4px 8px',
                border: '1px solid #e5e7eb',
                borderRadius: '4px',
                width: '120px',
                background: '#ffffff',
                color: '#111827'
              }}
              onFocus={() => setShowSymbolDropdown(true)}
            />
            <button
              ref={dropdownRef}
              onClick={() => setShowSymbolDropdown(!showSymbolDropdown)}
              style={{
                fontSize: '10px',
                padding: '4px 8px',
                border: '1px solid #e5e7eb',
                borderRadius: '4px',
                background: '#ffffff',
                color: '#6b7280',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center'
              }}
            >
              <i className="fa-solid fa-chevron-down"></i>
            </button>
            {showSymbolDropdown && savedCharts.length > 0 && (
              <div
                ref={dropdownRef}
                style={{
                  position: 'absolute',
                  top: '100%',
                  left: 0,
                  marginTop: '4px',
                  background: '#ffffff',
                  border: '1px solid #e5e7eb',
                  borderRadius: '6px',
                  boxShadow: '0 4px 12px rgba(0, 0, 0, 0.15)',
                  maxHeight: '200px',
                  overflowY: 'auto',
                  zIndex: 10005,
                  minWidth: '150px'
                }}
              >
                {savedCharts.map((savedSymbol) => (
                  <div
                    key={savedSymbol}
                    onClick={() => handleSymbolSelect(savedSymbol)}
                    style={{
                      padding: '8px 12px',
                      cursor: 'pointer',
                      fontSize: '12px',
                      color: '#111827',
                      borderBottom: '1px solid #f3f4f6'
                    }}
                    onMouseEnter={(e) => e.target.style.background = '#f3f4f6'}
                    onMouseLeave={(e) => e.target.style.background = 'transparent'}
                  >
                    {savedSymbol}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Action Buttons */}
          <div className="actions-row" style={{ display: 'flex', gap: '4px', justifyContent: 'center' }}>
            <button className="action-btn btn-close-sells" onClick={handleCloseSells} style={{ fontSize: '10px', padding: '4px 8px' }}>
              Close Sells
            </button>
            <div className="action-center-column" style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
              <button className="action-btn btn-use-step" onClick={handleUseStop} style={{ fontSize: '10px', padding: '4px 8px' }}>
                Use Step
              </button>
              <button className="action-btn btn-close-all" onClick={handleCloseAll} style={{ fontSize: '10px', padding: '4px 8px' }}>
                Close ALL
              </button>
            </div>
            <button className="action-btn btn-close-buys" onClick={handleCloseBuys} style={{ fontSize: '10px', padding: '4px 8px' }}>
              Close Buys
            </button>
          </div>

          {/* Trading Bar */}
          <div className="trading-bar" style={{ display: 'flex', padding: '8px', gap: '4px', alignItems: 'center' }}>
            <div className="trade-side trade-sell" onClick={handleSell} style={{ padding: '8px', fontSize: '11px', position: 'relative', zIndex: 10 }}>
              <span style={{ fontSize: '0.6rem', opacity: 0.8 }}>SELL</span>
              <span>{sellPrice}</span>
            </div>
            <div className="stepper-center" style={{ padding: '0 8px', marginLeft: '-20px', position: 'relative', zIndex: 1 }}>
              <span className="step-arrow" onClick={handleVolumeUp} style={{ fontSize: '10px' }}>^</span>
              <input
                type="number"
                className="step-val-input"
                value={isVolumeEditing ? volumeInput : volume.toFixed(2)}
                onChange={handleVolumeChange}
                onFocus={handleVolumeFocus}
                onBlur={handleVolumeBlur}
                onKeyDown={handleVolumeKeyDown}
                min="0.01"
                step="0.01"
                style={{ fontSize: '11px', width: '50px', padding: '2px' }}
              />
              <span className="step-arrow" onClick={handleVolumeDown} style={{ fontSize: '10px' }}>v</span>
            </div>
            <div className="trade-side trade-buy" onClick={handleBuy} style={{ padding: '8px', fontSize: '11px' }}>
              <span style={{ fontSize: '0.6rem', opacity: 0.8 }}>BUY</span>
              <span>{buyPrice}</span>
            </div>
          </div>
          
          {/* Volume Quick Select */}
          <div className="volume-quick-select" style={{ display: 'flex', padding: '4px', gap: '4px', justifyContent: 'center' }}>
            {quickVolumeOptions.map((val) => (
              <button
                key={val}
                className="volume-quick-btn"
                onClick={() => handleQuickVolume(val)}
                style={{ fontSize: '10px', padding: '4px 8px' }}
              >
                +{val.toFixed(2)}
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

export default FloatingTradeController

