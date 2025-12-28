import React, { useState, useRef, useEffect, useCallback } from 'react'
import Chart from './Chart'
import OrderFlowChart from './OrderFlowChart'
import HorizontalDOM from './HorizontalDOM'
import { api } from '../api'

function ChartsView({ accountId, onAddChart, onNavigateToTrade, onNavigateToQuotes }) {
  // Start with empty charts - only show charts if user has selected quotes
  const [charts, setCharts] = useState([])
  const [chartsLoaded, setChartsLoaded] = useState(false)
  const [showNoQuotesPrompt, setShowNoQuotesPrompt] = useState(false)
  const [processingTradePageChart, setProcessingTradePageChart] = useState(false)
  const tradePageChartCreatedRef = useRef(false) // Track if we just created a chart from trade page
  
  // Load charts from database on mount
  useEffect(() => {
    const loadCharts = async () => {
      // Check if we have trade page chart data - if so, skip initial load
      // The trade page chart handler will create the chart instead
      const hasTradePageData = localStorage.getItem('tradePageChartData')
      if (hasTradePageData) {
        console.log('Trade page chart data detected - skipping initial load, will create chart from trade page')
        setChartsLoaded(true)
        return
      }
      
      try {
        const savedCharts = await api.getUserCharts()
        // Only load charts if user has explicitly added them
        // Empty array means no charts should be shown
        if (savedCharts && savedCharts.length > 0) {
          console.log(`Loading ${savedCharts.length} saved charts from database`)
          // Convert database format to component format
          const formattedCharts = savedCharts.map((chart, index) => ({
            id: index + 1,
            symbol: chart.symbol,
            isFullscreen: chart.isFullscreen || false,
            size: chart.width && chart.height 
              ? { width: `${chart.width}px`, height: `${chart.height}px` }
              : chart.size || (savedCharts.length === 1 
                ? { width: '100%', height: 'calc(100vh - 240px)' }
                : { width: 'calc(50% - 8px)', height: '300px' }),
            position: chart.positionX && chart.positionY
              ? { x: chart.positionX, y: chart.positionY }
              : undefined,
            isLocked: chart.isLocked || false
          }))
          setCharts(formattedCharts)
        } else {
          console.log('No saved charts found - showing empty charts page')
          // Explicitly set to empty array - no charts should be shown
          setCharts([])
        }
      } catch (error) {
        console.error('Error loading charts from database:', error)
        // Don't fall back to localStorage - if database fails, show no charts
        // This ensures we only show charts that are explicitly saved in the database
        setCharts([])
      } finally {
        setChartsLoaded(true)
      }
    }
    loadCharts()
  }, [])

  // Check for trade page chart data AFTER charts are loaded
  // This runs when navigating to Charts page from Trade page with a chart to maximize
  useEffect(() => {
    if (!chartsLoaded) return // Wait for charts to load first
    
    const tradePageChartData = localStorage.getItem('tradePageChartData')
    // If we already processed this, don't process again
    if (!tradePageChartData && tradePageChartCreatedRef.current) {
      // Chart was already created, just ensure it stays
      return
    }
    if (tradePageChartData) {
      setProcessingTradePageChart(true) // Prevent saves during processing
      try {
        const data = JSON.parse(tradePageChartData)
        if (data.fromTradePage && data.symbol) {
          // Use setCharts with a function to access current charts state
          setCharts(prevCharts => {
            // Find or create chart with this symbol
            const existingChart = prevCharts.find(c => String(c.symbol || '') === String(data.symbol) && !c.isFullscreen)
            
            if (existingChart) {
              // Update existing chart to fullscreen and add indicators
              const updatedCharts = prevCharts.map(chart => 
                chart.id === existingChart.id 
                  ? { ...chart, isFullscreen: true, fromTradePage: true }
                  : chart
              )
              
              // Add indicators to this chart
              if (data.indicators && data.indicators.length > 0) {
                setChartIndicators(prev => ({
                  ...prev,
                  [existingChart.id]: data.indicators
                }))
              }

              // Set the chart view mode if provided in the trade page data
              if (data.viewMode) {
                setChartViewModes(prev => ({
                  ...prev,
                  [existingChart.id]: data.viewMode
                }))
              }

              // Clear the trade page chart data
              localStorage.removeItem('tradePageChartData')
              // Allow saves after a longer delay to ensure fullscreen state is fully rendered and saved
              setTimeout(() => setProcessingTradePageChart(false), 2000)
              return updatedCharts
            } else {
              // Create new chart - if user is maximizing from trade page, always create it
              // This allows users to maximize charts even if they haven't added any charts yet
              const newId = prevCharts.length > 0 ? Math.max(...prevCharts.map(c => c.id), 0) + 1 : 1
              
              // First, add the chart to the database (without fullscreen) to ensure it exists
              // Then immediately set it to fullscreen
              const newChart = {
                id: newId,
                symbol: data.symbol,
                isFullscreen: true, // Set to fullscreen immediately
                size: { width: '100%', height: 'calc(100vh - 240px)' },
                position: undefined,
                fromTradePage: true // Mark as coming from Trade page
              }
              const newCharts = [...prevCharts, newChart]
              
              // Add indicators
              if (data.indicators && data.indicators.length > 0) {
                setChartIndicators(prev => ({
                  ...prev,
                  [newId]: data.indicators
                }))
              }

              // Set the chart view mode if provided in the trade page data
              if (data.viewMode) {
                setChartViewModes(prev => ({
                  ...prev,
                  [newId]: data.viewMode
                }))
              }

              // Clear the trade page chart data
              localStorage.removeItem('tradePageChartData')
              
              // Mark that we just created a chart from trade page
              tradePageChartCreatedRef.current = true
              
              // Immediately save the chart to database with fullscreen state
              // This ensures it persists and doesn't get reset
              setTimeout(async () => {
                try {
                  const chartsToSave = newCharts.map(chart => ({
                    symbol: chart.symbol,
                    positionX: chart.position?.x,
                    positionY: chart.position?.y,
                    width: typeof chart.size?.width === 'string' && chart.size.width.includes('px')
                      ? parseInt(chart.size.width)
                      : undefined,
                    height: typeof chart.size?.height === 'string' && chart.size.height.includes('px')
                      ? parseInt(chart.size.height)
                      : undefined,
                    isFullscreen: chart.isFullscreen || false, // CRITICAL: Save fullscreen state
                    isLocked: chart.isLocked || false
                  }))
                  await api.saveUserCharts(chartsToSave)
                  console.log('Chart saved to database with fullscreen state:', newChart.id, 'isFullscreen:', newChart.isFullscreen)
                } catch (error) {
                  console.error('Error saving chart to database:', error)
                }
              }, 300) // Small delay to ensure React state is fully set
              
              // Allow saves after a longer delay to ensure fullscreen state is fully rendered and DOM is updated
              // This prevents the debounced save from overwriting the fullscreen state
              setTimeout(() => {
                setProcessingTradePageChart(false)
                console.log('Trade page chart processing complete, fullscreen should be active. Charts count:', newCharts.length)
                
                // Verify the chart is still in state after a short delay
                setTimeout(() => {
                  setCharts(currentCharts => {
                    // If chart was lost, restore it
                    const chartStillExists = currentCharts.some(c => c.id === newId && c.symbol === data.symbol)
                    if (!chartStillExists && newCharts.length > 0) {
                      console.warn('Chart was lost! Restoring from newCharts:', newCharts)
                      return newCharts
                    }
                    return currentCharts
                  })
                  
                  // Clear the flag after everything is stable
                  tradePageChartCreatedRef.current = false
                }, 500)
              }, 2500) // Increased delay to ensure everything is stable
              
              return newCharts
            }
          })
        } else {
          setProcessingTradePageChart(false)
        }
      } catch (e) {
        console.error('Error processing trade page chart data:', e)
        localStorage.removeItem('tradePageChartData')
        setProcessingTradePageChart(false)
      }
    }
  }, [chartsLoaded]) // Run after charts are loaded
  
  // Guard: Prevent charts from being cleared if we just created one from trade page
  useEffect(() => {
    if (tradePageChartCreatedRef.current && charts.length === 0) {
      console.warn('Charts were cleared but trade page chart was just created! This should not happen.')
      // Try to reload from database - the chart should be there now
      setTimeout(async () => {
        try {
          const savedCharts = await api.getUserCharts()
          if (savedCharts && savedCharts.length > 0) {
            console.log('Restoring charts from database after unexpected clear')
            const formattedCharts = savedCharts.map((chart, index) => ({
              id: index + 1,
              symbol: chart.symbol,
              isFullscreen: chart.isFullscreen || false,
              size: chart.width && chart.height 
                ? { width: `${chart.width}px`, height: `${chart.height}px` }
                : chart.size || (savedCharts.length === 1 
                  ? { width: '100%', height: 'calc(100vh - 240px)' }
                  : { width: 'calc(50% - 8px)', height: '300px' }),
              position: chart.positionX && chart.positionY
                ? { x: chart.positionX, y: chart.positionY }
                : undefined,
              isLocked: chart.isLocked || false
            }))
            setCharts(formattedCharts)
          }
        } catch (error) {
          console.error('Error restoring charts:', error)
        }
      }, 500)
    }
  }, [charts.length])
  
  const resizeRef = useRef({ chartId: null, startX: 0, startY: 0, startWidth: 0, startHeight: 0 })
  const dragRef = useRef({ chartId: null, startX: 0, startY: 0, offsetX: 0, offsetY: 0 })
  // Store DOM state for fullscreen restoration
  const fullscreenStateRef = useRef({})
  const [contextMenu, setContextMenu] = useState({ show: false, x: 0, y: 0, chartId: null })
  const [chartThemes, setChartThemes] = useState(() => {
    // Load chart themes from localStorage
    try {
      const saved = localStorage.getItem('chartThemes')
      return saved ? JSON.parse(saved) : {}
    } catch {
      return {}
    }
  }) // Store theme for each chart
  const [chartViewModes, setChartViewModes] = useState(() => {
    // Load chart view modes from localStorage
    try {
      const saved = localStorage.getItem('chartViewModes')
      return saved ? JSON.parse(saved) : {}
    } catch {
      return {}
    }
  }) // Store view mode for each chart: 'candlestick' or 'orderflow'

  // Persist chart themes to localStorage
  useEffect(() => {
    localStorage.setItem('chartThemes', JSON.stringify(chartThemes))
  }, [chartThemes])

  // Persist chart view modes to localStorage
  useEffect(() => {
    localStorage.setItem('chartViewModes', JSON.stringify(chartViewModes))
  }, [chartViewModes])

  // Save charts to database whenever they change (debounced)
  useEffect(() => {
    if (!chartsLoaded) return // Don't save on initial load
    if (processingTradePageChart) return // Don't save while processing trade page chart
    if (tradePageChartCreatedRef.current) return // Don't save immediately after creating from trade page (already saved)
    
    const saveTimeout = setTimeout(async () => {
      try {
        // Convert component format to database format
        const chartsToSave = charts.map(chart => ({
          symbol: chart.symbol,
          positionX: chart.position?.x,
          positionY: chart.position?.y,
          width: typeof chart.size?.width === 'string' && chart.size.width.includes('px')
            ? parseInt(chart.size.width)
            : undefined,
          height: typeof chart.size?.height === 'string' && chart.size.height.includes('px')
            ? parseInt(chart.size.height)
            : undefined,
          isFullscreen: chart.isFullscreen || false, // Preserve fullscreen state
          isLocked: chart.isLocked || false
        }))
        await api.saveUserCharts(chartsToSave)
        // Also save to localStorage as backup
        localStorage.setItem('chartsView', JSON.stringify(charts.map(chart => ({
          id: chart.id,
          symbol: chart.symbol,
          isFullscreen: chart.isFullscreen,
          size: chart.size,
          position: chart.position,
          originalPosition: chart.originalPosition
        }))))
      } catch (error) {
        console.error('Error saving charts to database:', error)
        // Fallback to localStorage only
        localStorage.setItem('chartsView', JSON.stringify(charts.map(chart => ({
          id: chart.id,
          symbol: chart.symbol,
          isFullscreen: chart.isFullscreen,
          size: chart.size,
          position: chart.position,
          originalPosition: chart.originalPosition
        }))))
      }
    }, 1000) // Debounce by 1 second
    
    return () => clearTimeout(saveTimeout)
  }, [charts, chartsLoaded])

  const addChart = useCallback((symbol = 'XAUUSD') => {
    setCharts(prevCharts => {
      const newId = Math.max(...prevCharts.map(c => c.id), 0) + 1
      const willHaveMultiple = prevCharts.length >= 1
      
      // If we're adding a second chart, resize all existing charts to uniform smaller size
      const resetCharts = prevCharts.map(chart => ({
        ...chart,
        position: chart.isFullscreen ? chart.position : undefined, // Keep position if fullscreen
        isDragging: false,
        // If we're going from 1 to 2+ charts, resize existing chart to smaller uniform size
        size: willHaveMultiple && !chart.isFullscreen 
          ? { width: 'calc(50% - 8px)', height: '300px' }
          : chart.size
      }))
      
      return [...resetCharts, {
        id: newId,
        symbol: String(symbol || 'XAUUSD'),
        isFullscreen: false,
        size: { width: 'calc(50% - 8px)', height: '300px' },
        position: undefined
      }]
    })
  }, [])
  
  // Expose addChart function to parent via callback
  useEffect(() => {
    if (onAddChart) {
      onAddChart(addChart)
    }
  }, [onAddChart, addChart])


  const removeChart = (id) => {
    setCharts(prevCharts => {
      const remaining = prevCharts.filter(chart => chart.id !== id)
      // If only one chart remains, make it full width and large height
      if (remaining.length === 1 && !remaining[0].isFullscreen) {
        remaining[0].size = { width: '100%', height: 'calc(100vh - 240px)' }
      }
      // If no charts remain, return empty array
      return remaining
    })
  }

  const closeAllCharts = () => {
    // Close all charts (keep at least one if there's only one)
    if (charts.length > 1) {
      const firstChart = charts[0]
      // Make the remaining chart full width and large height
      setCharts([{
        ...firstChart,
        isFullscreen: false,
        size: { width: '100%', height: 'calc(100vh - 240px)' },
        position: undefined
      }])
    }
  }

  const toggleFullscreen = (id) => {
    // Use requestAnimationFrame for instant visual update
    requestAnimationFrame(() => {
      setCharts(prevCharts => {
        const chart = prevCharts.find(c => c.id === id)
        if (!chart) return prevCharts

        const wasFullscreen = chart.isFullscreen
        if (wasFullscreen) {
        // Minimizing - check if this chart came from Trade page
        if (chart.fromTradePage) {
          // Check if trade page symbol has changed
          const currentTradePageSymbol = localStorage.getItem('tradePageSymbol') || 'XAUUSD'
          const chartSymbol = String(chart.symbol || 'XAUUSD')
          
          if (currentTradePageSymbol === chartSymbol) {
            // Symbol hasn't changed - navigate back to Trade page
            if (onNavigateToTrade) {
              // Remove the chart from Charts page
              setTimeout(() => {
                onNavigateToTrade()
              }, 100)
              return prevCharts.filter(c => c.id !== id)
            }
          } else {
            // Symbol has changed - stay on Charts page, override existing chart of that symbol
            const existingChart = prevCharts.find(c => c.id !== id && String(c.symbol || '') === chartSymbol && !c.isFullscreen)
            if (existingChart) {
              // Remove the existing chart and keep this one minimized
              return prevCharts.filter(c => c.id !== id && c.id !== existingChart.id).map(c => 
                c.id === id 
                  ? {
                      ...c,
                      isFullscreen: false,
                      fromTradePage: false, // No longer from Trade page
                      position: undefined,
                      originalPosition: undefined
                    }
                  : c
              )
            }
          }
        }
        
        // Check if there's already a chart with the same symbol (that is NOT fullscreen)
        const symbol = String(chart.symbol || 'XAUUSD')
        const existingChart = prevCharts.find(c => c.id !== id && String(c.symbol || 'XAUUSD') === symbol && !c.isFullscreen)
        
        if (existingChart) {
          // Close the minimized chart instead of restoring it (to avoid duplicate)
          // Only close the chart being minimized, don't affect other charts
          return prevCharts.filter(c => c.id !== id)
        }
        
        // No duplicate - restore to exact DOM position
        const state = fullscreenStateRef.current[id]
        const positionToRestore = chart.originalPosition !== undefined && chart.originalPosition !== null
          ? { ...chart.originalPosition }
          : (chart.position !== undefined && chart.position !== null ? { ...chart.position } : undefined)
        
        // Restore the minimized chart - don't affect other charts
        return prevCharts.map(c => 
          c.id === id 
            ? {
                ...c,
                isFullscreen: false,
                fromTradePage: false, // Clear Trade page flag
                position: positionToRestore,
                originalPosition: undefined,
                _needsRestore: true // Flag to trigger restoration in useEffect
              }
            : c
        )
      } else {
        // Going fullscreen - capture DOM state BEFORE changing
        const chartElement = document.querySelector(`[data-chart-id="${id}"]`)
        let savedPosition = null
        
        if (chartElement) {
          // CRITICAL: Capture DOM position (parent and nextSibling) BEFORE moving
          const parent = chartElement.parentNode
          const nextSibling = chartElement.nextElementSibling
          
          // Store in ref for restoration
          fullscreenStateRef.current[id] = {
            parent: parent,
            nextSibling: nextSibling
          }
          
          const gridElement = parent
          const chartRect = chartElement.getBoundingClientRect()
          const gridRect = gridElement?.getBoundingClientRect()
          
          if (gridRect) {
            // Calculate position relative to grid, accounting for any scroll
            const gridScrollLeft = gridElement.scrollLeft || 0
            const gridScrollTop = gridElement.scrollTop || 0
            
            savedPosition = {
              x: chartRect.left - gridRect.left + gridScrollLeft,
              y: chartRect.top - gridRect.top + gridScrollTop
            }
          } else if (chart.position) {
            savedPosition = { ...chart.position }
          }
        } else if (chart.position) {
          savedPosition = { ...chart.position }
        }
        
        return prevCharts.map(c =>
          c.id === id
            ? {
                ...c,
                isFullscreen: true,
                originalPosition: savedPosition
              }
            : c
        )
      }
      })

      // Force update fullscreen dimensions after state change
      setTimeout(() => {
        const fullscreenChart = document.querySelector('.chart-wrapper.fullscreen:not(.floating-chart-wrapper)')
        if (fullscreenChart) {
          // Force reflow
          void fullscreenChart.offsetHeight

          // Get header and messages elements
          const header = document.querySelector('.topbar')
          const messages = document.querySelector('.messages')

          let topOffset = 0
          let bottomOffset = 0

          if (header) {
            void header.offsetHeight
            const headerRect = header.getBoundingClientRect()
            // Use bottom of header as top offset
            topOffset = headerRect.bottom
            console.log(`Toggle - Header:`, {
              top: headerRect.top,
              bottom: headerRect.bottom,
              height: headerRect.height,
              topOffset
            })
          }

          if (messages) {
            const messagesRect = messages.getBoundingClientRect()
            // Use actual height of messages element
            bottomOffset = messagesRect.height || 40
            console.log(`Toggle - Messages:`, {
              top: messagesRect.top,
              bottom: messagesRect.bottom,
              height: messagesRect.height,
              bottomOffset
            })
          }

          // Get actual viewport dimensions using more reliable methods
          const viewportWidth = Math.max(document.documentElement.clientWidth, window.innerWidth)
          const viewportHeight = Math.max(document.documentElement.clientHeight, window.innerHeight)

          // Calculate available height: viewport - header - footer
          const availableHeight = viewportHeight - topOffset - bottomOffset

          console.log(`Toggle fullscreen:`, {
            viewport: `${viewportWidth}x${viewportHeight}`,
            topOffset,
            bottomOffset,
            availableHeight,
            calculation: `${viewportHeight} - ${topOffset} - ${bottomOffset} = ${availableHeight}`
          })

          // Apply positioning with !important to override all other styles
          fullscreenChart.style.setProperty('position', 'fixed', 'important')
          fullscreenChart.style.setProperty('top', `${topOffset}px`, 'important')
          fullscreenChart.style.setProperty('left', '0px', 'important')
          fullscreenChart.style.setProperty('width', `${viewportWidth}px`, 'important')
          fullscreenChart.style.setProperty('height', `${availableHeight}px`, 'important')
          fullscreenChart.style.setProperty('z-index', '10000', 'important')
          fullscreenChart.style.setProperty('margin', '0px', 'important')
          fullscreenChart.style.setProperty('padding', '0px', 'important')
          fullscreenChart.style.setProperty('border-radius', '0px', 'important')
          fullscreenChart.style.setProperty('box-sizing', 'border-box', 'important')
          fullscreenChart.style.setProperty('overflow', 'hidden', 'important')

          setTimeout(() => {
            window.dispatchEvent(new Event('resize'))
          }, 100)
        }
      }, 50)
    })
  }

  const [showIndicatorsModal, setShowIndicatorsModal] = useState({ show: false, chartId: null, symbol: null })
  const [showLockedChartSelector, setShowLockedChartSelector] = useState(false)
  const [chartIndicators, setChartIndicators] = useState({})
  const [indicatorsLoaded, setIndicatorsLoaded] = useState(false)
  
  // Load chart indicators from database on mount
  useEffect(() => {
    const loadIndicators = async () => {
      try {
        const allIndicators = await api.getAllChartIndicators()
        setChartIndicators(allIndicators || {})
      } catch (error) {
        console.error('Error loading chart indicators from database:', error)
        // Fallback to localStorage
        const saved = localStorage.getItem('chartIndicators')
        if (saved) {
          try {
            setChartIndicators(JSON.parse(saved))
          } catch (e) {
            console.error('Error loading indicators from localStorage:', e)
          }
        }
      } finally {
        setIndicatorsLoaded(true)
      }
    }
    loadIndicators()
  }, [])

  // Save chart indicators to database whenever they change (debounced)
  useEffect(() => {
    if (!indicatorsLoaded) return // Don't save on initial load
    
    const saveTimeout = setTimeout(async () => {
      try {
        // Save each chart's indicators
        for (const [chartId, indicatorIds] of Object.entries(chartIndicators)) {
          await api.saveChartIndicators(chartId, indicatorIds)
        }
        // Also save to localStorage as backup
        localStorage.setItem('chartIndicators', JSON.stringify(chartIndicators))
      } catch (error) {
        console.error('Error saving chart indicators to database:', error)
        // Fallback to localStorage only
        localStorage.setItem('chartIndicators', JSON.stringify(chartIndicators))
      }
    }, 1000) // Debounce by 1 second
    
    return () => clearTimeout(saveTimeout)
  }, [chartIndicators, indicatorsLoaded])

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
    setContextMenu({ show: false, x: 0, y: 0, chartId: null })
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
          // Position in bottom right if fullscreen
          const chartElement = document.querySelector(`[data-chart-id="${chartId}"]`)
          if (chartElement && chartElement.classList.contains('fullscreen')) {
            parsed.position = { x: window.innerWidth - 350, y: window.innerHeight - 400 }
          }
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

  // Restore chart DOM position after minimizing from fullscreen
  useEffect(() => {
    charts.forEach(chart => {
      if (chart._needsRestore) {
        const state = fullscreenStateRef.current[chart.id]
        const positionToRestore = chart.position
        
        // Use double requestAnimationFrame to ensure React has finished rendering
        requestAnimationFrame(() => {
          requestAnimationFrame(() => {
            const chartElement = document.querySelector(`[data-chart-id="${chart.id}"]`)
            if (chartElement) {
              // CRITICAL: Restore to exact DOM position using insertBefore
              if (state && state.parent && state.nextSibling !== undefined) {
                // Only move if it's not already in the correct position
                if (chartElement.parentNode !== state.parent || chartElement.nextElementSibling !== state.nextSibling) {
                  if (state.nextSibling && state.nextSibling.parentNode === state.parent) {
                    // If it had a neighbor, insert it BEFORE that neighbor
                    state.parent.insertBefore(chartElement, state.nextSibling)
                  } else {
                    // If it was the last item or nextSibling is gone, append it to the parent
                    state.parent.appendChild(chartElement)
                  }
                }
              }
              
              // Apply the saved position
              if (positionToRestore) {
                chartElement.style.position = 'absolute'
                chartElement.style.left = `${positionToRestore.x}px`
                chartElement.style.top = `${positionToRestore.y}px`
              }
            }
            // Clear the stored state
            if (state) {
              delete fullscreenStateRef.current[chart.id]
            }
          })
        })
        
        // Clear the flag
        setCharts(prevCharts => prevCharts.map(c => 
          c.id === chart.id ? { ...c, _needsRestore: false } : c
        ))
      }
    })
  }, [charts])

  // Restore fullscreen state when component mounts or charts change
  useEffect(() => {
    // Check if any charts should be fullscreen and ensure they are displayed correctly
    const fullscreenCharts = charts.filter(chart => chart.isFullscreen)
    if (fullscreenCharts.length > 0) {
      // Use requestAnimationFrame to ensure DOM is ready
      requestAnimationFrame(() => {
        // Small delay to ensure DOM has updated
        setTimeout(() => {
          fullscreenCharts.forEach(chart => {
            const chartElement = document.querySelector(`[data-chart-id="${chart.id}"]`)
            if (chartElement) {
              const header = document.querySelector('.topbar')
              const messages = document.querySelector('.messages')
              
              // Get header position and height (thin version when fullscreen)
              let headerHeight = 0
              if (header) {
                header.classList.add('thin-header')
                void header.offsetHeight
                const headerRect = header.getBoundingClientRect()
                headerHeight = headerRect.bottom
              }
              
              // Get messages position and height (thin version when fullscreen)
              let messagesHeight = 0
              if (messages) {
                messages.classList.add('thin-messages')
                void messages.offsetHeight
                messagesHeight = messages.offsetHeight || 30
              }
              
              // Position right at the bottom of header and fill to top of messages
              chartElement.style.top = `${headerHeight}px`
              chartElement.style.left = '0px'
              chartElement.style.width = '100vw'
              chartElement.style.height = `calc(100vh - ${headerHeight}px - ${messagesHeight}px)`
              chartElement.style.zIndex = '10000' // Fullscreen charts always on top
            }
          })
        }, 50)
      })
    }
  }, [charts])

  // Ensure z-index is correct for all charts (works for any number of charts)
  useEffect(() => {
    const enforceZIndex = () => {
      // Get all charts
      const allCharts = document.querySelectorAll('.chart-wrapper')
      const allFloatingCharts = document.querySelectorAll('.floating-chart-wrapper')
      
      allCharts.forEach(chart => {
        if (chart.classList.contains('fullscreen')) {
          // Fullscreen charts: z-index 10000
          chart.style.zIndex = '10000'
        } else if (chart.classList.contains('dragging')) {
          // Dragging charts: z-index 10 (temporarily raised)
          chart.style.zIndex = '10'
        } else {
          // All other non-fullscreen charts: z-index 1
          chart.style.zIndex = '1'
        }
      })
      
      allFloatingCharts.forEach(chart => {
        if (chart.classList.contains('charts-page-fullscreen') || chart.classList.contains('fullscreen')) {
          // Fullscreen floating charts: z-index 10000
          chart.style.zIndex = '10000'
        } else {
          // Non-fullscreen floating charts: z-index 10001 (locked charts above regular charts)
          chart.style.zIndex = '10001'
        }
      })
    }
    
    // Run immediately and on any changes
    enforceZIndex()
    
    // Also run on a slight delay to catch any DOM updates
    const timeout = setTimeout(enforceZIndex, 50)
    
    return () => clearTimeout(timeout)
  }, [charts])

  // Update fullscreen chart dimensions when charts change
  useEffect(() => {
    // Don't update dimensions while processing trade page chart (prevents interference)
    if (processingTradePageChart) return
    
    const updateFullscreenDimensions = () => {
      // Use requestAnimationFrame for smooth, immediate updates
      requestAnimationFrame(() => {
        // Check if a floating chart is fullscreen on Charts page - if so, minimize this chart
        const floatingFullscreen = document.querySelector('.floating-chart-wrapper.charts-page-fullscreen')
        if (floatingFullscreen) {
          // Minimize any ChartsView fullscreen charts
          const fullscreenChart = document.querySelector('.chart-wrapper.fullscreen:not(.floating-chart-wrapper)')
          if (fullscreenChart) {
            const chartId = fullscreenChart.getAttribute('data-chart-id')
            if (chartId) {
              toggleFullscreen(parseInt(chartId))
            }
          }
          return
        }

        const fullscreenChart = document.querySelector('.chart-wrapper.fullscreen:not(.floating-chart-wrapper)')
        if (fullscreenChart) {
          // Force a reflow to get accurate measurements
          void fullscreenChart.offsetHeight

          // Get header and messages elements
          const header = document.querySelector('.topbar')
          const messages = document.querySelector('.messages')

          // Calculate available space
          let topOffset = 0
          let bottomOffset = 0

          // Get header height - force reflow first
          if (header) {
            void header.offsetHeight
            const headerRect = header.getBoundingClientRect()
            // Use bottom of header as top offset
            topOffset = headerRect.bottom
            console.log(`Update - Header:`, {
              top: headerRect.top,
              bottom: headerRect.bottom,
              height: headerRect.height,
              topOffset
            })
          }

          // Get messages height
          if (messages) {
            const messagesRect = messages.getBoundingClientRect()
            // Use actual height of messages element
            bottomOffset = messagesRect.height || 40
            console.log(`Update - Messages:`, {
              top: messagesRect.top,
              bottom: messagesRect.bottom,
              height: messagesRect.height,
              bottomOffset
            })
          }

          // Get actual viewport dimensions using more reliable methods
          const viewportWidth = Math.max(document.documentElement.clientWidth, window.innerWidth)
          const viewportHeight = Math.max(document.documentElement.clientHeight, window.innerHeight)

          // Calculate available height: viewport - header - footer
          const availableHeight = viewportHeight - topOffset - bottomOffset

          console.log(`Update fullscreen:`, {
            viewport: `${viewportWidth}x${viewportHeight}`,
            topOffset,
            bottomOffset,
            availableHeight,
            calculation: `${viewportHeight} - ${topOffset} - ${bottomOffset} = ${availableHeight}`
          })

          // Apply fullscreen dimensions with setProperty to use !important
          fullscreenChart.style.setProperty('position', 'fixed', 'important')
          fullscreenChart.style.setProperty('top', `${topOffset}px`, 'important')
          fullscreenChart.style.setProperty('left', '0px', 'important')
          fullscreenChart.style.setProperty('width', `${viewportWidth}px`, 'important')
          fullscreenChart.style.setProperty('height', `${availableHeight}px`, 'important')
          fullscreenChart.style.setProperty('z-index', '10000', 'important')
          fullscreenChart.style.setProperty('margin', '0px', 'important')
          fullscreenChart.style.setProperty('padding', '0px', 'important')
          fullscreenChart.style.setProperty('border-radius', '0px', 'important')
          fullscreenChart.style.setProperty('box-sizing', 'border-box', 'important')
          fullscreenChart.style.setProperty('overflow', 'hidden', 'important')

          // Trigger a resize event to ensure the chart resizes properly
          setTimeout(() => {
            window.dispatchEvent(new Event('resize'))
          }, 100)
        }
      })
    }

    // Update dimensions when charts state changes (but not while processing trade page chart)
    if (!processingTradePageChart) {
      updateFullscreenDimensions()
    }
    
    // Also update on window resize
    window.addEventListener('resize', updateFullscreenDimensions)
    
    // Update when messages popup opens/closes
    const checkPopupInterval = setInterval(() => {
      updateFullscreenDimensions()
    }, 100)
    
    // Also observe popup DOM changes
    const popupObserver = new MutationObserver(() => {
      if (!processingTradePageChart) {
        updateFullscreenDimensions()
      }
    })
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
      // Clean up thin classes when component unmounts or no fullscreen chart
      const header = document.querySelector('.topbar')
      if (header) header.classList.remove('thin-header')
    }
  }, [charts, processingTradePageChart])
  
  // Clean up thin classes when fullscreen is toggled off
  useEffect(() => {
    const hasFullscreen = charts.some(chart => chart.isFullscreen)
    if (!hasFullscreen) {
      const header = document.querySelector('.topbar')
      const messages = document.querySelector('.messages')
      if (header) header.classList.remove('thin-header')
      if (messages) messages.classList.remove('thin-messages')
    } else {
      // Ensure thin classes are applied when fullscreen is active
      const header = document.querySelector('.topbar')
      const messages = document.querySelector('.messages')
      if (header) header.classList.add('thin-header')
      if (messages) messages.classList.add('thin-messages')
    }
  }, [charts])

  const updateChartSize = useCallback((id, size) => {
    setCharts(prevCharts => prevCharts.map(chart => 
      chart.id === id ? { ...chart, size } : chart
    ))
  }, [])

  const handleResizeMove = useCallback((e) => {
    if (!resizeRef.current.chartId) return

    const deltaX = e.clientX - resizeRef.current.startX
    const deltaY = e.clientY - resizeRef.current.startY

    const newWidth = Math.max(300, resizeRef.current.startWidth + deltaX)
    const newHeight = Math.max(200, resizeRef.current.startHeight + deltaY)

    updateChartSize(resizeRef.current.chartId, {
      width: `${newWidth}px`,
      height: `${newHeight}px`
    })

    // Trigger resize event to notify chart components
    requestAnimationFrame(() => {
      window.dispatchEvent(new Event('resize'))
    })
  }, [updateChartSize])

  const handleResizeEnd = useCallback(() => {
    resizeRef.current = { chartId: null, startX: 0, startY: 0, startWidth: 0, startHeight: 0 }
    document.removeEventListener('mousemove', handleResizeMove)
    document.removeEventListener('mouseup', handleResizeEnd)
  }, [handleResizeMove])

  const handleDragMove = useCallback((e) => {
    if (!dragRef.current.chartId) return

    const deltaX = e.clientX - dragRef.current.startX
    const deltaY = e.clientY - dragRef.current.startY

    setCharts(prevCharts => prevCharts.map(chart => {
      if (chart.id === dragRef.current.chartId && !chart.isFullscreen) {
        // Calculate position relative to grid container using start position + delta
        const chartElement = document.querySelector(`[data-chart-id="${chart.id}"]`)
        const gridElement = chartElement?.parentElement
        
        let newX = 0
        let newY = 0
        
        if (chartElement && gridElement) {
          const gridRect = gridElement.getBoundingClientRect()
          // Use the mouse position minus offset to get the new top-left corner
          const newLeft = e.clientX - dragRef.current.offsetX
          const newTop = e.clientY - dragRef.current.offsetY
          
          // Calculate position relative to grid
          newX = newLeft - gridRect.left
          newY = newTop - gridRect.top
        } else {
          // Fallback: use start grid position + delta
          newX = dragRef.current.startGridX + deltaX
          newY = dragRef.current.startGridY + deltaY
        }
        
        return {
          ...chart,
          position: { x: Math.max(0, newX), y: Math.max(0, newY) },
          isDragging: true
        }
      }
      return chart
    }))
  }, [])

  const handleDragEnd = useCallback(() => {
    dragRef.current = { chartId: null, startX: 0, startY: 0, startGridX: 0, startGridY: 0, offsetX: 0, offsetY: 0 }
    setCharts(prevCharts => prevCharts.map(chart => ({ ...chart, isDragging: false })))
    document.removeEventListener('mousemove', handleDragMove)
    document.removeEventListener('mouseup', handleDragEnd)
  }, [handleDragMove])

  const handleDragStart = (e, chartId) => {
    e.preventDefault()
    e.stopPropagation()
    const chart = charts.find(c => c.id === chartId)
    if (!chart || chart.isFullscreen) return

    const chartElement = e.currentTarget.closest('.chart-wrapper')
    if (!chartElement) return

    const rect = chartElement.getBoundingClientRect()
    const gridElement = chartElement.parentElement
    const gridRect = gridElement?.getBoundingClientRect()
    
    // Calculate current position relative to grid
    const currentGridX = gridRect ? rect.left - gridRect.left : (chart.position?.x || 0)
    const currentGridY = gridRect ? rect.top - gridRect.top : (chart.position?.y || 0)
    
    dragRef.current = {
      chartId,
      startX: e.clientX,
      startY: e.clientY,
      startGridX: currentGridX,
      startGridY: currentGridY,
      offsetX: e.clientX - rect.left,
      offsetY: e.clientY - rect.top,
    }

    document.addEventListener('mousemove', handleDragMove)
    document.addEventListener('mouseup', handleDragEnd)
  }

  const handleResizeStart = (e, chartId) => {
    e.preventDefault()
    e.stopPropagation()
    const chart = charts.find(c => c.id === chartId)
    if (!chart || chart.isFullscreen) return

    const chartElement = e.currentTarget.closest('.chart-wrapper')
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

  const handleContextMenu = (e, chartId) => {
    e.preventDefault()
    const chart = charts.find(c => c.id === chartId)
    if (chart) {
      setContextMenu({
        show: true,
        x: e.clientX,
        y: e.clientY,
        chartId: chartId,
        symbol: chart.symbol
      })
    }
  }

  const handleLockToScreen = () => {
    if (contextMenu.chartId && window.addFloatingChart) {
      const chart = charts.find(c => c.id === contextMenu.chartId)
      if (chart) {
        window.addFloatingChart(String(chart.symbol || 'XAUUSD'))
      }
    }
    setContextMenu({ show: false, x: 0, y: 0, chartId: null })
  }

  const toggleChartTheme = () => {
    if (contextMenu.chartId) {
      setChartThemes(prev => ({
        ...prev,
        [contextMenu.chartId]: prev[contextMenu.chartId] === 'dark' ? 'light' : 'dark'
      }))
    }
    setContextMenu({ show: false, x: 0, y: 0, chartId: null })
  }

  // Close context menu when clicking outside
  useEffect(() => {
    const handleClickOutside = () => {
      if (contextMenu.show) {
        setContextMenu({ show: false, x: 0, y: 0, chartId: null })
      }
    }
    if (contextMenu.show) {
      document.addEventListener('click', handleClickOutside)
      return () => document.removeEventListener('click', handleClickOutside)
    }
  }, [contextMenu.show])

  useEffect(() => {
    return () => {
      document.removeEventListener('mousemove', handleResizeMove)
      document.removeEventListener('mouseup', handleResizeEnd)
      document.removeEventListener('mousemove', handleDragMove)
      document.removeEventListener('mouseup', handleDragEnd)
    }
  }, [handleResizeMove, handleResizeEnd, handleDragMove, handleDragEnd])

  const [showChartSelector, setShowChartSelector] = useState(false)
  const [isMultiSelectMode, setIsMultiSelectMode] = useState(false) // Multi-select mode toggle
  const [selectedCharts, setSelectedCharts] = useState([]) // For multi-select
  const [isAddingCharts, setIsAddingCharts] = useState(false) // Prevent multiple simultaneous adds
  // Load user quotes from database (these are the market quotes user selected)
  // Initialize from localStorage cache first for instant display
  const [savedCharts, setSavedCharts] = useState(() => {
    try {
      const cached = localStorage.getItem('savedCharts')
      if (cached) {
        const parsed = JSON.parse(cached)
        console.log('ChartsView: Initialized quotes from cache:', parsed.length, 'pairs')
        return parsed
      }
    } catch (e) {
      console.error('Error reading cached quotes in ChartsView:', e)
    }
    return []
  })
  const [quotesLoaded, setQuotesLoaded] = useState(false)

  // Load user quotes from API on mount
  useEffect(() => {
    const loadQuotes = async () => {
      try {
        const quotes = await api.getUserQuotes()
        console.log('ChartsView: Quotes loaded from API:', quotes.length, 'pairs')
        if (Array.isArray(quotes)) {
          setSavedCharts(quotes)
          // Update localStorage cache
          localStorage.setItem('savedCharts', JSON.stringify(quotes))
          localStorage.setItem('savedCharts_timestamp', Date.now().toString())
        }
      } catch (error) {
        console.error('Error loading user quotes in ChartsView:', error)
        // Fallback to localStorage if API fails
        const saved = localStorage.getItem('savedCharts')
        if (saved) {
          try {
            const parsed = JSON.parse(saved)
            setSavedCharts(parsed)
            console.log('ChartsView: Using cached quotes due to API error')
          } catch (e) {
            console.error('Error loading quotes from localStorage:', e)
          }
        }
      } finally {
        setQuotesLoaded(true)
      }
    }
    loadQuotes()
  }, [])

  // Listen for changes to saved charts (quotes) - reload from API when updated
  useEffect(() => {
    const handleStorageChange = async () => {
      // Reload from API to ensure we have the latest data
      try {
        const quotes = await api.getUserQuotes()
        if (Array.isArray(quotes)) {
          setSavedCharts(quotes)
          localStorage.setItem('savedCharts', JSON.stringify(quotes))
          localStorage.setItem('savedCharts_timestamp', Date.now().toString())
        }
      } catch (error) {
        console.error('Error reloading quotes:', error)
        // Fallback to localStorage
        const saved = localStorage.getItem('savedCharts')
        if (saved) {
          try {
            setSavedCharts(JSON.parse(saved))
          } catch (e) {
            console.error('Error parsing savedCharts:', e)
          }
        }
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


  const handleAddChartClick = () => {
    if (savedCharts.length === 0) {
      // If no quotes selected, prompt user to go to Quotes page
      setShowNoQuotesPrompt(true)
    } else {
      setShowChartSelector(true)
    }
  }

  const handleSelectChart = (symbol, isMultiSelect = false) => {
    // Prevent multiple simultaneous chart additions
    if (isAddingCharts) return
    
    if (isMultiSelect) {
      // Toggle selection in multi-select mode
      setSelectedCharts(prev => 
        prev.includes(symbol) 
          ? prev.filter(s => s !== symbol)
          : [...prev, symbol]
      )
    } else {
      // Single select mode - add chart immediately
      setIsAddingCharts(true)
      addChart(symbol)
      setShowChartSelector(false)
      // Reset after a short delay to prevent rapid clicks
      setTimeout(() => setIsAddingCharts(false), 300)
    }
  }

  const handleAddSelectedCharts = async () => {
    if (selectedCharts.length === 0 || isAddingCharts) return
    
    setIsAddingCharts(true)
    setShowChartSelector(false)
    
    // Add charts sequentially with delay to prevent overlap
    for (let i = 0; i < selectedCharts.length; i++) {
      addChart(selectedCharts[i])
      // Wait 100ms between each chart addition to allow positioning
      if (i < selectedCharts.length - 1) {
        await new Promise(resolve => setTimeout(resolve, 100))
      }
    }
    
    // Reset selections and adding state
    setSelectedCharts([])
    setTimeout(() => setIsAddingCharts(false), 300)
  }

  const handleCloseSelector = (e) => {
    if (e.target === e.currentTarget) {
      setShowChartSelector(false)
    }
  }

  return (
    <div className="charts-view-container">
      <div className="charts-toolbar">
        <button className="btn-add-chart" onClick={handleAddChartClick}>
          <i className="fa-solid fa-plus"></i> Add Chart
        </button>
        {charts.length > 1 && (
          <button className="btn-close-all-charts" onClick={closeAllCharts}>
            <i className="fa-solid fa-times"></i> Close All
          </button>
        )}
      </div>

      {/* Prompt when user tries to add chart but has no quotes selected */}
      {showNoQuotesPrompt && (
        <div className="chart-selector-overlay" onClick={() => setShowNoQuotesPrompt(false)}>
          <div className="chart-selector-modal" onClick={(e) => e.stopPropagation()}>
            <div className="chart-selector-header">
              <h3>No Market Quotes Selected</h3>
              <button 
                className="chart-selector-close"
                onClick={() => setShowNoQuotesPrompt(false)}
              >
                <i className="fa-solid fa-times"></i>
              </button>
            </div>
            <div className="chart-selector-list" style={{ padding: '40px 20px', textAlign: 'center' }}>
              <div style={{ marginBottom: '20px' }}>
                <i className="fa-solid fa-info-circle" style={{ fontSize: '48px', color: '#4a90e2', marginBottom: '20px' }}></i>
                <p style={{ fontSize: '16px', marginBottom: '10px' }}>
                  You need to select market quotes before you can add charts.
                </p>
                <p style={{ fontSize: '14px', color: '#666' }}>
                  Go to the Quotes page to select trading pairs that you want to track.
                </p>
              </div>
              <button
                className="btn-primary"
                onClick={() => {
                  setShowNoQuotesPrompt(false)
                  // Navigate to Quotes page
                  if (onNavigateToQuotes) {
                    onNavigateToQuotes('Quotes')
                  } else if (window.location.hash) {
                    window.location.hash = '#/quotes'
                  } else {
                    // Fallback: trigger navigation event
                    window.dispatchEvent(new CustomEvent('navigate', { detail: { route: 'quotes' } }))
                  }
                }}
                style={{ padding: '12px 24px', fontSize: '16px' }}
              >
                <i className="fa-solid fa-arrow-right" style={{ marginRight: '8px' }}></i>
                Go to Market Quotes
              </button>
            </div>
          </div>
        </div>
      )}

      {showChartSelector && (
        <div className="chart-selector-overlay" onClick={handleCloseSelector}>
          <div className="chart-selector-modal" onClick={(e) => e.stopPropagation()}>
            <div className="chart-selector-header">
              <h3>Select Chart{selectedCharts.length > 0 ? `s (${selectedCharts.length} selected)` : ' to Add'}</h3>
              <div className="chart-selector-header-actions">
                {selectedCharts.length > 0 && (
                  <button 
                    className="btn-add-selected"
                    onClick={handleAddSelectedCharts}
                    disabled={isAddingCharts}
                  >
                    <i className="fa-solid fa-plus"></i> Add Selected ({selectedCharts.length})
                  </button>
                )}
                <button 
                  className="chart-selector-close"
                  onClick={() => {
                    setShowChartSelector(false)
                    setSelectedCharts([])
                    setIsMultiSelectMode(false)
                  }}
                >
                  <i className="fa-solid fa-times"></i>
                </button>
              </div>
            </div>
            <div className="chart-selector-controls">
              <label className="chart-selector-multiselect-toggle">
                <input
                  type="checkbox"
                  id="multiselect-toggle"
                  checked={isMultiSelectMode}
                  onChange={(e) => {
                    setIsMultiSelectMode(e.target.checked)
                    if (!e.target.checked) {
                      setSelectedCharts([])
                    }
                  }}
                />
                <span>Multi-select mode</span>
              </label>
            </div>
            <div className="chart-selector-list">
              {(() => {
                // Get list of currently open chart symbols
                const openChartSymbols = charts.map(chart => String(chart.symbol || '').toUpperCase())
                
                // Filter out charts that are already open
                const availableCharts = savedCharts.filter(symbol => 
                  !openChartSymbols.includes(String(symbol || '').toUpperCase())
                )
                
                if (availableCharts.length === 0) {
                  if (savedCharts.length === 0) {
                    return (
                      <div className="chart-selector-empty">
                        <p>No saved charts. Add charts from the Quotes page.</p>
                      </div>
                    )
                  } else {
                    return (
                      <div className="chart-selector-empty">
                        <p>All saved charts are already open.</p>
                      </div>
                    )
                  }
                }
                
                return availableCharts.map((symbol) => {
                  const isSelected = selectedCharts.includes(symbol)
                  
                  return (
                    <div
                      key={symbol}
                      className={`chart-selector-item ${isSelected ? 'selected' : ''}`}
                      onClick={(e) => {
                        e.stopPropagation()
                        // If clicking checkbox, don't trigger the item click
                        if (e.target.type === 'checkbox') return
                        handleSelectChart(symbol, isMultiSelectMode)
                      }}
                    >
                      {isMultiSelectMode && (
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={(e) => {
                            e.stopPropagation()
                            handleSelectChart(symbol, true)
                          }}
                          onClick={(e) => e.stopPropagation()}
                        />
                      )}
                      <span className="chart-selector-symbol">{symbol}</span>
                      {!isMultiSelectMode && <i className="fa-solid fa-chevron-right"></i>}
                    </div>
                  )
                })
              })()}
            </div>
          </div>
        </div>
      )}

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
                      { id: 'horizontal_dom', name: 'Horizontal DOM (Depth of Market)' },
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

      {/* Context Menu for Right-Click */}
      {contextMenu.show && (
        <div 
          className="chart-context-menu"
          style={{
            position: 'fixed',
            left: `${contextMenu.x}px`,
            top: `${contextMenu.y}px`,
            zIndex: 10001
          }}
          onClick={(e) => e.stopPropagation()}
        >
          <div
            className="chart-context-menu-item"
            onClick={(e) => {
              e.stopPropagation()
              if (contextMenu.chartId) {
                toggleIndicators(contextMenu.chartId, contextMenu.symbol)
              }
              setContextMenu({ show: false, x: 0, y: 0, chartId: null })
            }}
          >
            <i className="fa-solid fa-chart-line"></i>
            <span>Manage Indicators</span>
          </div>
          <div
            className="chart-context-menu-item"
            onClick={() => toggleOrderFlow(contextMenu.chartId)}
          >
            <i className="fa-solid fa-chart-bar"></i>
            <span>{(chartViewModes[contextMenu.chartId] || 'candlestick') === 'candlestick' ? 'Order Flow' : 'Candlestick'}</span>
          </div>
          <div
            className="chart-context-menu-item"
            onClick={toggleChartTheme}
          >
            <i className={`fa-solid ${(chartThemes[contextMenu.chartId] || 'dark') === 'dark' ? 'fa-sun' : 'fa-moon'}`}></i>
            <span>{(chartThemes[contextMenu.chartId] || 'dark') === 'dark' ? 'Light Mode' : 'Dark Mode'}</span>
          </div>
          <div 
            className="chart-context-menu-item"
            onClick={handleLockToScreen}
          >
            <i className="fa-solid fa-thumbtack"></i>
            <span>Lock to Screen</span>
          </div>
          <div 
            className="chart-context-menu-item"
            onClick={(e) => {
              e.stopPropagation()
              setShowLockedChartSelector(true)
              setContextMenu({ show: false, x: 0, y: 0, chartId: null })
            }}
          >
            <i className="fa-solid fa-window-restore"></i>
            <span>Open Locked Chart</span>
          </div>
          <div 
            className="chart-context-menu-item"
            onClick={(e) => {
              e.stopPropagation()
              const chart = charts.find(c => c.id === contextMenu.chartId)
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
                  attachedChartId: contextMenu.chartId,
                  position: { x: newX, y: newY },
                  volume: 0.01,
                  isStuck: true
                })
              }
              setContextMenu({ show: false, x: 0, y: 0, chartId: null })
            }}
          >
            <i className="fa-solid fa-lock"></i>
            <span>Add Lock Trade Control</span>
          </div>
        </div>
      )}

      {/* Locked Chart Selector Modal */}
      {showLockedChartSelector && (
        <div 
          className="chart-selector-overlay"
          onClick={() => setShowLockedChartSelector(false)}
        >
          <div 
            className="chart-selector-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="chart-selector-header">
              <h3>Select Chart to Open Locked</h3>
              <button 
                className="chart-selector-close"
                onClick={() => setShowLockedChartSelector(false)}
              >
                <i className="fa-solid fa-times"></i>
              </button>
            </div>
            <div className="chart-selector-list">
              {(() => {
                const TRADING_PAIRS = [
                  { category: 'Major Forex', pairs: ['EURUSD', 'GBPUSD', 'USDJPY', 'USDCHF', 'AUDUSD', 'USDCAD', 'NZDUSD'] },
                  { category: 'Minor Forex', pairs: ['EURGBP', 'EURJPY', 'GBPJPY', 'AUDNZD', 'AUDCAD', 'CADCHF', 'EURAUD'] },
                  { category: 'Exotic Forex', pairs: ['USDZAR', 'USDMXN', 'USDTRY', 'USDSEK', 'USDNOK', 'USDDKK'] },
                  { category: 'Commodities', pairs: ['XAUUSD', 'XAGUSD', 'XPDUSD', 'XPTUSD', 'OILUSD', 'NGASUSD'] },
                  { category: 'Indices', pairs: ['US30', 'US500', 'NAS100', 'UK100', 'GER30', 'FRA40', 'JPN225'] },
                  { category: 'Crypto', pairs: ['BTCUSD', 'ETHUSD', 'LTCUSD', 'XRPUSD', 'BCHUSD', 'ADAUSD'] },
                ]
                
                return TRADING_PAIRS.map((category) => (
                  <div key={category.category} style={{ marginBottom: '16px' }}>
                    <h4 style={{ fontSize: '14px', fontWeight: '600', marginBottom: '8px', color: 'var(--text-color)' }}>
                      {category.category}
                    </h4>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
                      {category.pairs.map((pair) => (
                        <div
                          key={pair}
                          className="chart-selector-item"
                          onClick={() => {
                            if (window.addFloatingChart) {
                              window.addFloatingChart(pair)
                            }
                            setShowLockedChartSelector(false)
                          }}
                          style={{ cursor: 'pointer' }}
                        >
                          <span className="chart-selector-symbol">{pair}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))
              })()}
            </div>
          </div>
        </div>
      )}

      <div className="charts-grid">
        {charts.map((chart) => (
          <div
            key={chart.id}
            data-chart-id={chart.id}
            data-symbol={String(chart.symbol || 'XAUUSD')}
            className={`chart-wrapper ${chart.isFullscreen ? 'fullscreen' : ''} ${chart.isDragging ? 'dragging' : ''}`}
            style={chart.isFullscreen ? {} : { 
              width: chart.size.width, 
              height: chart.size.height,
              position: (chart.position && chart.position !== null && typeof chart.position === 'object') ? 'absolute' : 'relative',
              left: (chart.position && chart.position.x !== undefined) ? `${chart.position.x}px` : undefined,
              top: (chart.position && chart.position.y !== undefined) ? `${chart.position.y}px` : undefined,
            }}
            onContextMenu={(e) => handleContextMenu(e, chart.id)}
          >
            {!chart.isFullscreen && (
              <div
                className="chart-header"
                onMouseDown={(e) => {
                  e.preventDefault()
                  e.stopPropagation()
                  handleDragStart(e, chart.id)
                }}
                style={{ cursor: 'move' }}
              >
                <span className="chart-title">{String(chart.symbol || '')}</span>
                {/* Buttons in header when NOT fullscreen */}
                <div className="chart-controls">
                  <button
                    className="chart-btn chart-btn-indicators"
                    onClick={(e) => {
                      e.stopPropagation()
                      toggleIndicators(chart.id, chart.symbol)
                    }}
                    title="Manage Indicators"
                    aria-label="Indicators"
                  >
                    <i className="fa-solid fa-chart-column"></i>
                  </button>
                  <button
                    className="chart-btn chart-btn-fullscreen"
                    onClick={() => toggleFullscreen(chart.id)}
                    title="Fullscreen"
                    aria-label="Fullscreen"
                  >
                    <i className="fa-solid fa-expand"></i>
                  </button>
                  <button
                    className="chart-btn chart-btn-close"
                    onClick={() => removeChart(chart.id)}
                    title="Close Chart"
                    aria-label="Close"
                  >
                    <i className="fa-solid fa-xmark"></i>
                  </button>
                </div>
              </div>
            )}
            <div className="chart-content">
              {(chartViewModes[chart.id] || 'candlestick') === 'orderflow' ? (
                <OrderFlowChart
                  accountId={accountId}
                  symbol={String(chart.symbol || 'XAUUSD')}
                  theme={chartThemes[chart.id] || 'dark'}
                  fullscreen={chart.isFullscreen}
                />
              ) : (
                <Chart
                  accountId={accountId}
                  symbol={String(chart.symbol || 'XAUUSD')}
                  theme={chartThemes[chart.id] || 'dark'}
                  fullscreen={chart.isFullscreen}
                />
              )}
              
              {/* Horizontal DOM Widget - Show if indicator is active */}
              {chartIndicators[chart.id]?.includes('horizontal_dom') && !chart.isFullscreen && (
                <div style={{ 
                  padding: '8px',
                  background: (chartThemes[chart.id] || 'dark') === 'dark' ? '#0a0a0a' : '#ffffff',
                  borderTop: `1px solid ${(chartThemes[chart.id] || 'dark') === 'dark' ? '#1f2937' : '#e5e7eb'}`
                }}>
                  <HorizontalDOM
                    accountId={accountId}
                    symbol={String(chart.symbol || 'XAUUSD')}
                    theme={chartThemes[chart.id] || 'dark'}
                    compact={true}
                  />
                </div>
              )}
              {/* Overlay controls only when fullscreen */}
              {chart.isFullscreen && (
                <div className="chart-overlay-controls">
                  <span className="chart-symbol-overlay">{String(chart.symbol || '')}</span>
                  <div className="chart-overlay-buttons">
                    <button
                      className="chart-btn-overlay chart-btn-indicators"
                      onClick={(e) => {
                        e.stopPropagation()
                        toggleIndicators(chart.id, chart.symbol)
                      }}
                      title="Manage Indicators"
                      aria-label="Indicators"
                    >
                      <i className="fa-solid fa-chart-column"></i>
                    </button>
                    <button
                      className="chart-btn-overlay chart-btn-minimize"
                      onClick={() => toggleFullscreen(chart.id)}
                      title="Minimize"
                      aria-label="Minimize"
                    >
                      <i className="fa-solid fa-compress"></i>
                    </button>
                    <button
                      className="chart-btn-overlay chart-btn-close"
                      onClick={() => removeChart(chart.id)}
                      title="Close Chart"
                      aria-label="Close"
                    >
                      <i className="fa-solid fa-xmark"></i>
                    </button>
                  </div>
                </div>
              )}
            </div>
            {!chart.isFullscreen && (
              <div 
                className="chart-resize-handle"
                onMouseDown={(e) => handleResizeStart(e, chart.id)}
              >
                <i className="fa-solid fa-grip-lines"></i>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}

export default ChartsView

