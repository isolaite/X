import React, { useState, useEffect, useRef, useCallback } from 'react'
import Chart from './Chart'
import OrderFlowChart from './OrderFlowChart'
import HorizontalDOM from './HorizontalDOM'
import { api } from '../api'

function FloatingCharts({ accountId, activeTab }) {
  const [floatingCharts, setFloatingCharts] = useState([])
  const [chartsLoaded, setChartsLoaded] = useState(false)
  
  // Load floating charts from database on mount
  useEffect(() => {
    const loadCharts = async () => {
      try {
        const savedCharts = await api.getFloatingCharts()
        if (savedCharts && savedCharts.length > 0) {
          // Convert database format to component format
          const formattedCharts = savedCharts.map((chart, index) => ({
            id: index + 1,
            symbol: String(chart.symbol || 'XAUUSD'),
            position: chart.positionX && chart.positionY
              ? { x: chart.positionX, y: chart.positionY }
              : undefined,
            size: chart.width && chart.height
              ? { width: `${chart.width}px`, height: `${chart.height}px` }
              : { width: '400px', height: '300px' },
            isFullscreen: chart.isFullscreen || false,
            isStuck: chart.isStuck !== false // Default to true
          }))
          setFloatingCharts(formattedCharts)
        }
      } catch (error) {
        console.error('Error loading floating charts from database:', error)
        // Fallback to localStorage
        const saved = localStorage.getItem('floatingCharts')
        if (saved) {
          try {
            const parsed = JSON.parse(saved)
            setFloatingCharts(parsed.map(chart => ({
              ...chart,
              symbol: String(chart.symbol || 'XAUUSD'),
              isFullscreen: chart.isFullscreen || false
            })))
          } catch (e) {
            console.error('Error loading floating charts from localStorage:', e)
          }
        }
      } finally {
        setChartsLoaded(true)
      }
    }
    loadCharts()
  }, [])

  const dragRef = useRef({ chartId: null, startX: 0, startY: 0, offsetX: 0, offsetY: 0 })
  const resizeRef = useRef({ chartId: null, startX: 0, startY: 0, startWidth: 0, startHeight: 0 })

  // Save floating charts to database whenever they change (debounced)
  useEffect(() => {
    if (!chartsLoaded) return // Don't save on initial load
    
    const saveTimeout = setTimeout(async () => {
      try {
        // Convert component format to database format
        const chartsToSave = floatingCharts.map(chart => ({
          symbol: chart.symbol,
          positionX: chart.position?.x,
          positionY: chart.position?.y,
          width: typeof chart.size?.width === 'string' && chart.size.width.includes('px')
            ? parseInt(chart.size.width)
            : undefined,
          height: typeof chart.size?.height === 'string' && chart.size.height.includes('px')
            ? parseInt(chart.size.height)
            : undefined,
          isFullscreen: chart.isFullscreen || false,
          isStuck: chart.isStuck !== false
        }))
        await api.saveFloatingCharts(chartsToSave)
        // Also save to localStorage as backup
        localStorage.setItem('floatingCharts', JSON.stringify(floatingCharts.map(chart => ({
          id: chart.id,
          symbol: chart.symbol,
          position: chart.position,
          size: chart.size,
          isFullscreen: chart.isFullscreen || false
        }))))
      } catch (error) {
        console.error('Error saving floating charts to database:', error)
        // Fallback to localStorage only
        localStorage.setItem('floatingCharts', JSON.stringify(floatingCharts.map(chart => ({
          id: chart.id,
          symbol: chart.symbol,
          position: chart.position,
          size: chart.size,
          isFullscreen: chart.isFullscreen || false
        }))))
      }
    }, 1000) // Debounce by 1 second
    
    return () => clearTimeout(saveTimeout)
  }, [floatingCharts, chartsLoaded])

  const handleDragStart = (e, chartId) => {
    e.preventDefault()
    const chart = floatingCharts.find(c => c.id === chartId)
    if (!chart) return

    const chartElement = e.currentTarget.closest('.floating-chart-wrapper')
    if (!chartElement) return

    const rect = chartElement.getBoundingClientRect()
    dragRef.current = {
      chartId,
      startX: e.clientX,
      startY: e.clientY,
      offsetX: e.clientX - rect.left,
      offsetY: e.clientY - rect.top,
    }

    document.addEventListener('mousemove', handleDragMove)
    document.addEventListener('mouseup', handleDragEnd)
  }

  const handleDragMove = useCallback((e) => {
    if (!dragRef.current.chartId) return

    const newX = e.clientX - dragRef.current.offsetX
    const newY = e.clientY - dragRef.current.offsetY

    // Keep within viewport
    const maxX = window.innerWidth - 300
    const maxY = window.innerHeight - 200

    setFloatingCharts(prev => prev.map(chart => 
      chart.id === dragRef.current.chartId
        ? { ...chart, position: { x: Math.max(0, Math.min(newX, maxX)), y: Math.max(0, Math.min(newY, maxY)) } }
        : chart
    ))
  }, [])

  const handleDragEnd = useCallback(() => {
    dragRef.current = { chartId: null, startX: 0, startY: 0, offsetX: 0, offsetY: 0 }
    document.removeEventListener('mousemove', handleDragMove)
    document.removeEventListener('mouseup', handleDragEnd)
  }, [handleDragMove])

  const handleResizeStart = (e, chartId) => {
    e.preventDefault()
    e.stopPropagation()
    const chart = floatingCharts.find(c => c.id === chartId)
    if (!chart) return

    const chartElement = e.currentTarget.closest('.floating-chart-wrapper')
    if (!chartElement) return

    resizeRef.current = {
      chartId,
      startX: e.clientX,
      startY: e.clientY,
      startWidth: chartElement.offsetWidth,
      startHeight: chartElement.offsetHeight,
    }

    document.addEventListener('mousemove', handleResizeMove)
    document.addEventListener('mouseup', handleResizeEnd)
  }

  const handleResizeMove = useCallback((e) => {
    if (!resizeRef.current.chartId) return

    const deltaX = e.clientX - resizeRef.current.startX
    const deltaY = e.clientY - resizeRef.current.startY

    const newWidth = Math.max(300, resizeRef.current.startWidth + deltaX)
    const newHeight = Math.max(200, resizeRef.current.startHeight + deltaY)

    setFloatingCharts(prev => prev.map(chart => 
      chart.id === resizeRef.current.chartId
        ? { ...chart, size: { width: `${newWidth}px`, height: `${newHeight}px` } }
        : chart
    ))
  }, [])

  const handleResizeEnd = useCallback(() => {
    resizeRef.current = { chartId: null, startX: 0, startY: 0, startWidth: 0, startHeight: 0 }
    document.removeEventListener('mousemove', handleResizeMove)
    document.removeEventListener('mouseup', handleResizeEnd)
  }, [handleResizeMove])

  const handleContextMenu = (e, chartId) => {
    e.preventDefault()
    const menu = document.getElementById('floating-chart-context-menu')
    if (menu) {
      menu.style.display = 'block'
      menu.style.left = `${e.clientX}px`
      menu.style.top = `${e.clientY}px`
      menu.dataset.chartId = chartId
    }
  }

  const closeFloatingChart = (chartId) => {
    setFloatingCharts(prev => prev.filter(chart => chart.id !== chartId))
    const menu = document.getElementById('floating-chart-context-menu')
    if (menu) {
      menu.style.display = 'none'
    }
  }

  const [showIndicatorsModal, setShowIndicatorsModal] = useState({ show: false, chartId: null, symbol: null })
  const [chartIndicators, setChartIndicators] = useState(() => {
    const saved = localStorage.getItem('chartIndicators')
    return saved ? JSON.parse(saved) : {}
  })
  const [chartViewModes, setChartViewModes] = useState(() => {
    const saved = localStorage.getItem('floatingChartViewModes')
    return saved ? JSON.parse(saved) : {}
  })

  // Save chart indicators to localStorage
  useEffect(() => {
    localStorage.setItem('chartIndicators', JSON.stringify(chartIndicators))
  }, [chartIndicators])

  // Save chart view modes to localStorage
  useEffect(() => {
    localStorage.setItem('floatingChartViewModes', JSON.stringify(chartViewModes))
  }, [chartViewModes])

  const toggleIndicators = (chartId, symbol) => {
    setShowIndicatorsModal({ show: true, chartId, symbol })
  }

  const addIndicatorToChart = (indicatorId) => {
    if (!showIndicatorsModal.chartId) return
    
    const chartId = showIndicatorsModal.chartId
    setChartIndicators(prev => {
      const chartInds = prev[chartId] || []
      if (!chartInds.includes(indicatorId)) {
        return { ...prev, [chartId]: [...chartInds, indicatorId] }
      }
      return prev
    })
  }

  const removeIndicatorFromChart = (chartId, indicatorId) => {
    setChartIndicators(prev => {
      const chartInds = prev[chartId] || []
      return { ...prev, [chartId]: chartInds.filter(id => id !== indicatorId) }
    })
  }

  const toggleOrderFlow = (chartId) => {
    setChartViewModes(prev => {
      const currentMode = prev[chartId] || 'candlestick'
      const newMode = currentMode === 'candlestick' ? 'orderflow' : 'candlestick'
      return { ...prev, [chartId]: newMode }
    })
    const menu = document.getElementById('floating-chart-context-menu')
    if (menu) {
      menu.style.display = 'none'
    }
  }

  const toggleTradeController = (chartId, symbol) => {
    const symbolStr = String(symbol || 'XAUUSD')
    const controllers = JSON.parse(localStorage.getItem('floatingTradeControllers') || '[]')
    
    // Check if there's already a controller attached to this chart
    const attachedController = controllers.find(c => c.attachedChartId === chartId)
    
    if (attachedController) {
      // Toggle visibility of existing controller
      const saved = localStorage.getItem(`floatingTradeController_${attachedController.id}`)
      if (saved) {
        const parsed = JSON.parse(saved)
        parsed.isVisible = !parsed.isVisible
        if (parsed.isVisible) {
          parsed.collapsed = false // Expand when showing
        }
        localStorage.setItem(`floatingTradeController_${attachedController.id}`, JSON.stringify(parsed))
        window.dispatchEvent(new Event('storage'))
      }
    } else {
      // Find a controller with matching symbol
      let matchingController = null
      controllers.forEach(c => {
        const saved = localStorage.getItem(`floatingTradeController_${c.id}`)
        if (saved) {
          const parsed = JSON.parse(saved)
          if (parsed.symbol === symbolStr) {
            matchingController = c
          }
        }
      })
      
      if (matchingController) {
        // Attach existing controller to this chart
        const updatedControllers = controllers.map(c => 
          c.id === matchingController.id 
            ? { ...c, attachedChartId: chartId }
            : c
        )
        localStorage.setItem('floatingTradeControllers', JSON.stringify(updatedControllers))
        
        // Update controller's localStorage
        const saved = localStorage.getItem(`floatingTradeController_${matchingController.id}`)
        if (saved) {
          const parsed = JSON.parse(saved)
          parsed.attachedChartId = chartId
          parsed.isVisible = true
          parsed.collapsed = false
          // Position in bottom right if fullscreen
          const chartElement = document.querySelector(`[data-chart-id="${chartId}"]`)
          if (chartElement && chartElement.classList.contains('fullscreen')) {
            parsed.position = { x: window.innerWidth - 350, y: window.innerHeight - 400 }
          }
          localStorage.setItem(`floatingTradeController_${matchingController.id}`, JSON.stringify(parsed))
        }
        
        window.dispatchEvent(new Event('storage'))
      } else {
        // Create a new trade controller for this chart
        if (window.duplicateTradeController) {
          const chartElement = document.querySelector(`[data-chart-id="${chartId}"]`)
          const position = (chartElement && chartElement.classList.contains('fullscreen'))
            ? { x: window.innerWidth - 350, y: window.innerHeight - 400 }
            : { x: window.innerWidth - 350, y: 100 }
          
          window.duplicateTradeController({
            symbol: symbolStr,
            attachedChartId: chartId,
            position: position,
            volume: 0.01
          })
        }
      }
    }
  }

  const toggleFullscreen = (chartId) => {
    const chart = floatingCharts.find(c => c.id === chartId)
    const isGoingFullscreen = !chart?.isFullscreen
    
    // If on Charts page, integrate with ChartsView's fullscreen system
    if (activeTab === 'Charts') {
      // Find any existing fullscreen charts in ChartsView and convert them to locked charts
      const existingFullscreenChart = document.querySelector('.chart-wrapper.fullscreen:not(.floating-chart-wrapper)')
      if (existingFullscreenChart && isGoingFullscreen) {
        const existingChartId = existingFullscreenChart.getAttribute('data-chart-id')
        const existingSymbol = existingFullscreenChart.getAttribute('data-symbol')
        
        if (existingChartId && existingSymbol) {
          // Get the chart's current position/size from ChartsView
          const chartsViewData = JSON.parse(localStorage.getItem('chartsView') || '[]')
          const existingChart = chartsViewData.find(c => c.id === parseInt(existingChartId))
          
          // Calculate position for the new floating chart (offset slightly)
          const rect = existingFullscreenChart.getBoundingClientRect()
          const newPosition = {
            x: Math.max(50, rect.left + 20),
            y: Math.max(50, rect.top + 20)
          }
          
          // Add the existing chart as a new floating chart
          const newFloatingId = Math.max(...floatingCharts.map(c => c.id), 0) + 1
          const newFloatingChart = {
            id: newFloatingId,
            symbol: String(existingSymbol || 'XAUUSD'),
            position: newPosition,
            size: { width: '400px', height: '300px' },
            isFullscreen: false
          }
          
          setFloatingCharts(prev => [...prev, newFloatingChart])
          
          // Update ChartsView to remove fullscreen from the chart
          const updatedChartsView = chartsViewData.map(c => 
            c.id === parseInt(existingChartId)
              ? { ...c, isFullscreen: false }
              : c
          )
          localStorage.setItem('chartsView', JSON.stringify(updatedChartsView))
          
          // Trigger ChartsView to update by dispatching storage event
          window.dispatchEvent(new Event('storage'))
          
          // Collapse trade controller for the minimized chart
          const controllers = JSON.parse(localStorage.getItem('floatingTradeControllers') || '[]')
          controllers.forEach(controller => {
            const saved = localStorage.getItem(`floatingTradeController_${controller.id}`)
            if (saved) {
              const parsed = JSON.parse(saved)
              if (parsed.attachedChartId === parseInt(existingChartId)) {
                parsed.collapsed = true
                localStorage.setItem(`floatingTradeController_${controller.id}`, JSON.stringify(parsed))
              }
            }
          })
          window.dispatchEvent(new Event('storage'))
        }
      }
      
      // Also minimize any other fullscreen floating charts
      const otherFullscreenFloating = document.querySelectorAll('.floating-chart-wrapper.charts-page-fullscreen')
      otherFullscreenFloating.forEach(chart => {
        const chartIdAttr = chart.getAttribute('data-chart-id')
        if (chartIdAttr && parseInt(chartIdAttr) !== chartId) {
          setFloatingCharts(prev => prev.map(c => 
            c.id === parseInt(chartIdAttr) 
              ? { ...c, isFullscreen: false }
              : c
          ))
          
          // Collapse trade controller for minimized chart
          const controllers = JSON.parse(localStorage.getItem('floatingTradeControllers') || '[]')
          controllers.forEach(controller => {
            const saved = localStorage.getItem(`floatingTradeController_${controller.id}`)
            if (saved) {
              const parsed = JSON.parse(saved)
              if (parsed.attachedChartId === parseInt(chartIdAttr)) {
                parsed.collapsed = true
                localStorage.setItem(`floatingTradeController_${controller.id}`, JSON.stringify(parsed))
              }
            }
          })
          window.dispatchEvent(new Event('storage'))
        }
      })
      
      // When going fullscreen, ensure trade controller is visible/attached
      if (isGoingFullscreen && chart) {
        setTimeout(() => {
          const chartElement = document.querySelector(`.floating-chart-wrapper.charts-page-fullscreen[data-chart-id="${chartId}"]`)
          if (chartElement) {
            const symbol = String(chart.symbol || 'XAUUSD')
            
            // Check if there's already a trade controller attached to this chart
            const controllers = JSON.parse(localStorage.getItem('floatingTradeControllers') || '[]')
            const attachedController = controllers.find(c => c.attachedChartId === chartId)
            
            if (attachedController) {
              // Controller already attached - ensure it's visible
              const controllerElement = document.querySelector(`[data-controller-id="${attachedController.id}"]`)
              if (controllerElement) {
                // Make sure it's visible
                const saved = localStorage.getItem(`floatingTradeController_${attachedController.id}`)
                if (saved) {
                  const parsed = JSON.parse(saved)
                  if (!parsed.isVisible) {
                    parsed.isVisible = true
                    localStorage.setItem(`floatingTradeController_${attachedController.id}`, JSON.stringify(parsed))
                    window.dispatchEvent(new Event('storage'))
                  }
                }
              }
            } else {
              // Find a controller with matching symbol
              let matchingController = null
              controllers.forEach(c => {
                const saved = localStorage.getItem(`floatingTradeController_${c.id}`)
                if (saved) {
                  const parsed = JSON.parse(saved)
                  if (parsed.symbol === symbol) {
                    matchingController = c
                  }
                }
              })
              
              if (matchingController) {
                // Attach existing controller to this chart
                const updatedControllers = controllers.map(c => 
                  c.id === matchingController.id 
                    ? { ...c, attachedChartId: chartId }
                    : c
                )
                localStorage.setItem('floatingTradeControllers', JSON.stringify(updatedControllers))
                
                // Update controller's localStorage
                const saved = localStorage.getItem(`floatingTradeController_${matchingController.id}`)
                if (saved) {
                  const parsed = JSON.parse(saved)
                  parsed.attachedChartId = chartId
                  parsed.isVisible = true
                  localStorage.setItem(`floatingTradeController_${matchingController.id}`, JSON.stringify(parsed))
                }
                
                window.dispatchEvent(new Event('storage'))
              } else {
                // Create a new trade controller for this chart
                if (window.duplicateTradeController) {
                  window.duplicateTradeController({
                    symbol: symbol,
                    attachedChartId: chartId,
                    position: { x: window.innerWidth - 350, y: 100 },
                    volume: 0.01
                  })
                }
              }
            }
          }
        }, 200)
      }
    }
    
    setFloatingCharts(prev => prev.map(chart => 
      chart.id === chartId 
        ? { ...chart, isFullscreen: !chart.isFullscreen }
        : chart
    ))
  }

  useEffect(() => {
    const handleClickOutside = () => {
      const menu = document.getElementById('floating-chart-context-menu')
      if (menu) {
        menu.style.display = 'none'
      }
    }

    document.addEventListener('click', handleClickOutside)
    return () => document.removeEventListener('click', handleClickOutside)
  }, [])

  useEffect(() => {
    return () => {
      document.removeEventListener('mousemove', handleDragMove)
      document.removeEventListener('mouseup', handleDragEnd)
      document.removeEventListener('mousemove', handleResizeMove)
      document.removeEventListener('mouseup', handleResizeEnd)
    }
  }, [handleDragMove, handleDragEnd, handleResizeMove, handleResizeEnd])

  // Expose function to add floating chart
  window.addFloatingChart = (symbol) => {
    // Ensure symbol is always a string
    const symbolStr = String(symbol || 'XAUUSD')
    const newId = Math.max(...floatingCharts.map(c => c.id), 0) + 1
    setFloatingCharts(prev => [...prev, {
      id: newId,
      symbol: symbolStr,
      position: { x: 100 + (prev.length * 20), y: 100 + (prev.length * 20) },
      size: { width: '400px', height: '300px' },
      isFullscreen: false
    }])
  }

  // Ensure z-index is correct for all floating charts (works for any number of charts)
  useEffect(() => {
    const enforceZIndex = () => {
      const allFloatingCharts = document.querySelectorAll('.floating-chart-wrapper')
      const allRegularCharts = document.querySelectorAll('.chart-wrapper:not(.floating-chart-wrapper)')
      
      allFloatingCharts.forEach(chart => {
        if (chart.classList.contains('charts-page-fullscreen') || chart.classList.contains('fullscreen')) {
          // Fullscreen floating charts: z-index 10000
          chart.style.zIndex = '10000'
        } else {
          // Non-fullscreen floating charts: z-index 10001 (locked charts above regular charts)
          chart.style.zIndex = '10001'
        }
      })
      
      // Also ensure regular charts have correct z-index
      allRegularCharts.forEach(chart => {
        if (chart.classList.contains('fullscreen')) {
          chart.style.zIndex = '10000'
        } else if (chart.classList.contains('dragging')) {
          chart.style.zIndex = '10'
        } else {
          chart.style.zIndex = '1'
        }
      })
    }
    
    // Run immediately and on any changes
    enforceZIndex()
    
    // Also run on a slight delay to catch any DOM updates
    const timeout = setTimeout(enforceZIndex, 50)
    
    return () => clearTimeout(timeout)
  }, [floatingCharts, activeTab])

  // Update fullscreen chart dimensions when on Charts page (same as ChartsView)
  useEffect(() => {
    if (activeTab !== 'Charts') return

    const updateFullscreenDimensions = () => {
      setTimeout(() => {
        const fullscreenFloatingChart = document.querySelector('.floating-chart-wrapper.charts-page-fullscreen')
        if (fullscreenFloatingChart) {
          const header = document.querySelector('.topbar')
          
          // Get header position and height (thin version when fullscreen)
          let headerHeight = 0
          if (header) {
            header.classList.add('thin-header')
            void header.offsetHeight // Force reflow
            const headerRect = header.getBoundingClientRect()
            headerHeight = headerRect.bottom
          }
          
          // Get messages tabs height (always 40px)
          const messagesTabsHeight = 40
          
          // Check if messages popup is open
          const messagesPopup = document.querySelector('.messages-popup-overlay')
          const popupHeight = messagesPopup ? 350 : 0
          
          // Position right at the bottom of header and fill to top of messages
          fullscreenFloatingChart.style.top = `${headerHeight}px`
          fullscreenFloatingChart.style.left = '0px'
          fullscreenFloatingChart.style.width = '100vw'
          fullscreenFloatingChart.style.height = `calc(100vh - ${headerHeight}px - ${messagesTabsHeight}px - ${popupHeight}px)`
          fullscreenFloatingChart.style.marginBottom = `${messagesTabsHeight + popupHeight}px`
          fullscreenFloatingChart.style.zIndex = '10000' // Same as ChartsView fullscreen charts
        }
      }, 10)
    }

    updateFullscreenDimensions()
    
    // Also update on window resize
    window.addEventListener('resize', updateFullscreenDimensions)
    
    // Update when messages popup opens/closes
    const checkPopupInterval = setInterval(() => {
      updateFullscreenDimensions()
    }, 100)
    
    // Also observe popup DOM changes
    const popupObserver = new MutationObserver(updateFullscreenDimensions)
    popupObserver.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ['class']
    })
    
    return () => {
      window.removeEventListener('resize', updateFullscreenDimensions)
      clearInterval(checkPopupInterval)
      popupObserver.disconnect()
    }
  }, [activeTab, floatingCharts])

  if (floatingCharts.length === 0) return null

  return (
    <>
      {floatingCharts.map((chart) => {
        // On Charts page, use same fullscreen styling as ChartsView charts
        const isChartsPageFullscreen = activeTab === 'Charts' && chart.isFullscreen
        
        return (
        <div
          key={chart.id}
          className={`floating-chart-wrapper ${chart.isFullscreen ? (isChartsPageFullscreen ? 'fullscreen charts-page-fullscreen' : 'fullscreen') : ''}`}
          data-chart-id={chart.id}
          data-symbol={String(chart.symbol || 'XAUUSD')}
          style={chart.isFullscreen ? (isChartsPageFullscreen ? {
            // Use same positioning as ChartsView fullscreen charts - will be adjusted by useEffect
            position: 'fixed',
            top: '0',
            left: '0',
            width: '100vw',
            height: '100vh',
            zIndex: 10000, // Same as ChartsView fullscreen charts
          } : {
            // Independent fullscreen (not on Charts page)
            position: 'fixed',
            top: '0',
            left: '0',
            width: '100vw',
            height: '100vh',
            zIndex: 10001, // Above regular fullscreen charts (10000) - locked charts go above everything
          }) : {
            position: 'fixed',
            left: `${chart.position.x}px`,
            top: `${chart.position.y}px`,
            width: chart.size.width,
            height: chart.size.height,
            zIndex: 10001, // Above fullscreen charts (10000) - locked charts go above everything
          }}
          onContextMenu={(e) => handleContextMenu(e, chart.id)}
        >
          {/* Header - only show when not fullscreen on Charts page */}
          {!(activeTab === 'Charts' && chart.isFullscreen) && (
            <div 
              className="floating-chart-header"
              onMouseDown={(e) => !chart.isFullscreen && handleDragStart(e, chart.id)}
            >
              <span className="floating-chart-title">{String(chart.symbol || 'XAUUSD')}</span>
              <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                <button
                  className="floating-chart-trade-toggle"
                  onClick={(e) => {
                    e.stopPropagation()
                    toggleIndicators(chart.id, chart.symbol)
                  }}
                  title="Manage Indicators"
                >
                  <i className="fa-solid fa-chart-line"></i>
                </button>
                <button
                  className="floating-chart-fullscreen"
                  onClick={() => toggleFullscreen(chart.id)}
                  title={chart.isFullscreen ? "Exit Fullscreen" : "Fullscreen"}
                >
                  <i className={`fa-solid fa-${chart.isFullscreen ? 'compress' : 'expand'}`}></i>
                </button>
                <button
                  className="floating-chart-close"
                  onClick={() => closeFloatingChart(chart.id)}
                  title="Close"
                >
                  <i className="fa-solid fa-times"></i>
                </button>
              </div>
            </div>
          )}
          <div className={`floating-chart-content ${activeTab === 'Charts' && chart.isFullscreen ? 'chart-content' : ''}`}>
            {(chartViewModes[chart.id] || 'candlestick') === 'orderflow' ? (
              <OrderFlowChart
                accountId={accountId}
                symbol={String(chart.symbol || 'XAUUSD')}
                theme="dark"
                fullscreen={chart.isFullscreen}
              />
            ) : (
              <Chart
                accountId={accountId}
                symbol={String(chart.symbol || 'XAUUSD')}
                fullscreen={chart.isFullscreen}
              />
            )}
            {/* Overlay controls when fullscreen on Charts page - same as ChartsView */}
            {activeTab === 'Charts' && chart.isFullscreen && (
              <div className="chart-overlay-controls">
                <span className="chart-symbol-overlay">{String(chart.symbol || 'XAUUSD')}</span>
                <div className="chart-overlay-buttons">
                  <button
                    className="chart-btn-overlay"
                    onClick={(e) => {
                      e.stopPropagation()
                      toggleIndicators(chart.id, chart.symbol)
                    }}
                    title="Manage Indicators"
                  >
                    <i className="fa-solid fa-chart-line"></i>
                  </button>
                  <button
                    className="chart-btn-overlay"
                    onClick={() => toggleFullscreen(chart.id)}
                    title="Minimize"
                  >
                    <i className="fa-solid fa-compress"></i>
                  </button>
                  <button
                    className="chart-btn-overlay chart-btn-close"
                    onClick={() => closeFloatingChart(chart.id)}
                    title="Close Chart"
                  >
                    <i className="fa-solid fa-times"></i>
                  </button>
                </div>
              </div>
            )}
          </div>
          {!chart.isFullscreen && (
            <div
              className="floating-chart-resize-handle"
              onMouseDown={(e) => handleResizeStart(e, chart.id)}
            >
              <i className="fa-solid fa-grip-lines"></i>
            </div>
          )}
        </div>
        )
      })}
      
      {/* Indicators Modal */}
      {showIndicatorsModal.show && (
        <div 
          className="indicators-modal-overlay"
          onClick={() => setShowIndicatorsModal({ show: false, chartId: null, symbol: null })}
        >
          <div 
            className="indicators-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="indicators-modal-header">
              <h3>Manage Indicators</h3>
              <button 
                className="indicators-modal-close"
                onClick={() => setShowIndicatorsModal({ show: false, chartId: null, symbol: null })}
              >
                <i className="fa-solid fa-times"></i>
              </button>
            </div>
            <div className="indicators-modal-content">
              <div className="indicators-section">
                <h4>Available Indicators</h4>
                <p style={{ fontSize: '12px', color: '#6b7280', marginBottom: '12px' }}>
                  Select indicators from Settings to make them available here.
                </p>
                <div className="indicators-list">
                  {(() => {
                    const selectedIndicators = JSON.parse(localStorage.getItem('selectedIndicators') || '[]')
                    const availableIndicators = [
                      { id: 'sma', name: 'Simple Moving Average (SMA)' },
                      { id: 'ema', name: 'Exponential Moving Average (EMA)' },
                      { id: 'rsi', name: 'Relative Strength Index (RSI)' },
                      { id: 'macd', name: 'MACD' },
                      { id: 'bollinger', name: 'Bollinger Bands' },
                      { id: 'stochastic', name: 'Stochastic Oscillator' },
                      { id: 'adx', name: 'Average Directional Index (ADX)' },
                      { id: 'atr', name: 'Average True Range (ATR)' },
                      { id: 'fibonacci', name: 'Fibonacci Retracement' },
                      { id: 'support_resistance', name: 'Support/Resistance Lines' },
                    ]
                    
                    // Get indicators already on this chart
                    const activeIndicatorIds = chartIndicators[showIndicatorsModal.chartId] || []
                    
                    // Filter: only show indicators that are selected in Settings AND not already on the chart
                    const filteredIndicators = availableIndicators.filter(ind => 
                      selectedIndicators.includes(ind.id) && !activeIndicatorIds.includes(ind.id)
                    )
                    
                    if (filteredIndicators.length === 0) {
                      return (
                        <div className="indicators-empty">
                          {selectedIndicators.length === 0 
                            ? 'No indicators selected. Go to Settings to select indicators.'
                            : 'All selected indicators are already on this chart.'}
                        </div>
                      )
                    }
                    
                    return filteredIndicators.map(indicator => (
                      <div
                        key={indicator.id}
                        className="indicator-item"
                        onClick={() => {
                          addIndicatorToChart(indicator.id)
                        }}
                      >
                        <span>{indicator.name}</span>
                      </div>
                    ))
                  })()}
                </div>
              </div>
              
              <div className="indicators-section">
                <h4>Active Indicators on This Chart</h4>
                <div className="indicators-list">
                  {chartIndicators[showIndicatorsModal.chartId]?.length > 0 ? (
                    chartIndicators[showIndicatorsModal.chartId].map(indicatorId => {
                      const indicator = [
                        { id: 'sma', name: 'Simple Moving Average (SMA)' },
                        { id: 'ema', name: 'Exponential Moving Average (EMA)' },
                        { id: 'rsi', name: 'Relative Strength Index (RSI)' },
                        { id: 'macd', name: 'MACD' },
                        { id: 'bollinger', name: 'Bollinger Bands' },
                        { id: 'stochastic', name: 'Stochastic Oscillator' },
                        { id: 'adx', name: 'Average Directional Index (ADX)' },
                        { id: 'atr', name: 'Average True Range (ATR)' },
                        { id: 'fibonacci', name: 'Fibonacci Retracement' },
                        { id: 'support_resistance', name: 'Support/Resistance Lines' },
                      ].find(ind => ind.id === indicatorId)
                      
                      return indicator ? (
                        <div
                          key={indicatorId}
                          className="indicator-item active"
                          onClick={() => removeIndicatorFromChart(showIndicatorsModal.chartId, indicatorId)}
                        >
                          <span>{indicator.name}</span>
                          <i className="fa-solid fa-times"></i>
                        </div>
                      ) : null
                    })
                  ) : (
                    <div className="indicators-empty">No indicators added to this chart</div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      <div id="floating-chart-context-menu" className="context-menu" style={{ display: 'none' }}>
        <div className="context-menu-item" onClick={() => {
          const menu = document.getElementById('floating-chart-context-menu')
          if (menu && menu.dataset.chartId) {
            const chartId = parseInt(menu.dataset.chartId)
            const chart = floatingCharts.find(c => c.id === chartId)
            if (chart) {
              toggleIndicators(chartId, chart.symbol)
            }
            menu.style.display = 'none'
          }
        }}>
          <i className="fa-solid fa-chart-line"></i> Manage Indicators
        </div>
        <div className="context-menu-item" onClick={() => {
          const menu = document.getElementById('floating-chart-context-menu')
          if (menu && menu.dataset.chartId) {
            const chartId = parseInt(menu.dataset.chartId)
            toggleOrderFlow(chartId)
          }
        }}>
          <i className="fa-solid fa-chart-bar"></i> {chartViewModes[parseInt(document.getElementById('floating-chart-context-menu')?.dataset?.chartId || 0)] === 'orderflow' ? 'Candlestick' : 'Order Flow'}
        </div>
        <div className="context-menu-item" onClick={() => {
          const menu = document.getElementById('floating-chart-context-menu')
          if (menu && menu.dataset.chartId) {
            const chartId = parseInt(menu.dataset.chartId)
            toggleFullscreen(chartId)
            menu.style.display = 'none'
          }
        }}>
          <i className="fa-solid fa-expand"></i> Toggle Fullscreen
        </div>
        <div className="context-menu-item" onClick={() => {
          const menu = document.getElementById('floating-chart-context-menu')
          if (menu && menu.dataset.chartId) {
            // Open locked chart selector
            const chartSelector = document.createElement('div')
            chartSelector.className = 'chart-selector-overlay'
            chartSelector.style.position = 'fixed'
            chartSelector.style.top = '0'
            chartSelector.style.left = '0'
            chartSelector.style.width = '100%'
            chartSelector.style.height = '100%'
            chartSelector.style.background = 'rgba(0, 0, 0, 0.5)'
            chartSelector.style.zIndex = '10005'
            chartSelector.style.display = 'flex'
            chartSelector.style.justifyContent = 'center'
            chartSelector.style.alignItems = 'center'
            chartSelector.onclick = () => document.body.removeChild(chartSelector)
            
            const modal = document.createElement('div')
            modal.className = 'chart-selector-modal'
            modal.onclick = (e) => e.stopPropagation()
            
            const TRADING_PAIRS = [
              { category: 'Major Forex', pairs: ['EURUSD', 'GBPUSD', 'USDJPY', 'USDCHF', 'AUDUSD', 'USDCAD', 'NZDUSD'] },
              { category: 'Minor Forex', pairs: ['EURGBP', 'EURJPY', 'GBPJPY', 'AUDNZD', 'AUDCAD', 'CADCHF', 'EURAUD'] },
              { category: 'Exotic Forex', pairs: ['USDZAR', 'USDMXN', 'USDTRY', 'USDSEK', 'USDNOK', 'USDDKK'] },
              { category: 'Commodities', pairs: ['XAUUSD', 'XAGUSD', 'XPDUSD', 'XPTUSD', 'OILUSD', 'NGASUSD'] },
              { category: 'Indices', pairs: ['US30', 'US500', 'NAS100', 'UK100', 'GER30', 'FRA40', 'JPN225'] },
              { category: 'Crypto', pairs: ['BTCUSD', 'ETHUSD', 'LTCUSD', 'XRPUSD', 'BCHUSD', 'ADAUSD'] },
            ]
            
            modal.innerHTML = `
              <div class="chart-selector-header">
                <h3>Select Chart to Open Locked</h3>
                <button class="chart-selector-close" onclick="this.closest('.chart-selector-overlay').remove()">
                  <i class="fa-solid fa-times"></i>
                </button>
              </div>
              <div class="chart-selector-list">
                ${TRADING_PAIRS.map(category => `
                  <div style="margin-bottom: 16px">
                    <h4 style="font-size: 14px; font-weight: 600; margin-bottom: 8px; color: var(--text-color)">${category.category}</h4>
                    <div style="display: flex; flex-wrap: wrap; gap: 8px">
                      ${category.pairs.map(pair => `
                        <div class="chart-selector-item" style="cursor: pointer" onclick="
                          if (window.addFloatingChart) window.addFloatingChart('${pair}');
                          this.closest('.chart-selector-overlay').remove();
                        ">
                          <span class="chart-selector-symbol">${pair}</span>
                        </div>
                      `).join('')}
                    </div>
                  </div>
                `).join('')}
              </div>
            `
            
            chartSelector.appendChild(modal)
            document.body.appendChild(chartSelector)
            menu.style.display = 'none'
          }
        }}>
          <i className="fa-solid fa-window-restore"></i> Open Locked Chart
        </div>
        <div className="context-menu-item" onClick={() => {
          const menu = document.getElementById('floating-chart-context-menu')
          if (menu && menu.dataset.chartId) {
            const chartId = parseInt(menu.dataset.chartId)
            const chart = floatingCharts.find(c => c.id === chartId)
            if (chart && window.duplicateTradeController) {
              const symbolStr = String(chart.symbol || 'XAUUSD')
              // Calculate position that doesn't overlap with existing locked trade controls
              const existingControllers = document.querySelectorAll('.floating-trade-controller.stuck')
              let newX = window.innerWidth - 350
              let newY = 100
              
              // Find a position that doesn't overlap
              if (existingControllers.length > 0) {
                const controllerWidth = 300
                const controllerHeight = 400
                const spacing = 20
                
                // Try positions from right to left, top to bottom
                let foundPosition = false
                for (let xOffset = 0; xOffset < 500 && !foundPosition; xOffset += controllerWidth + spacing) {
                  for (let yOffset = 0; yOffset < window.innerHeight - 200 && !foundPosition; yOffset += controllerHeight + spacing) {
                    const testX = window.innerWidth - 350 - xOffset
                    const testY = 100 + yOffset
                    
                    // Check if this position overlaps with any existing controller
                    let overlaps = false
                    existingControllers.forEach(controller => {
                      const rect = controller.getBoundingClientRect()
                      if (testX < rect.right && testX + controllerWidth > rect.left &&
                          testY < rect.bottom && testY + controllerHeight > rect.top) {
                        overlaps = true
                      }
                    })
                    
                    if (!overlaps) {
                      newX = testX
                      newY = testY
                      foundPosition = true
                    }
                  }
                }
              }
              
              window.duplicateTradeController({
                symbol: symbolStr,
                attachedChartId: chartId,
                position: { x: newX, y: newY },
                volume: 0.01,
                isStuck: true
              })
            }
            menu.style.display = 'none'
          }
        }}>
          <i className="fa-solid fa-lock"></i> Add Lock Trade Control
        </div>
        <div className="context-menu-item" onClick={() => {
          const menu = document.getElementById('floating-chart-context-menu')
          if (menu && menu.dataset.chartId) {
            closeFloatingChart(parseInt(menu.dataset.chartId))
          }
        }}>
          <i className="fa-solid fa-times"></i> Close Chart
        </div>
      </div>
    </>
  )
}

export default FloatingCharts

