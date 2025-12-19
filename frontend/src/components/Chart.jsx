import React, { useEffect, useRef, useState } from 'react'
import { createChart, ColorType } from 'lightweight-charts'
import { api } from '../api'
import LoadingSpinner from './LoadingSpinner'

// Simple cache for candle data to speed up chart loading
const candleCache = new Map()
const CACHE_DURATION = 60000 // 1 minute

function Chart({ accountId, symbol = 'XAUUSD', currentPrice, fullscreen = false, onPriceUpdate, theme = 'dark' }) {
  const chartContainerRef = useRef(null)
  const chartRef = useRef(null)
  const seriesRef = useRef(null)
  const wsRef = useRef(null)
  const currentBarRef = useRef(null)
  const reconnectTimeoutRef = useRef(null)
  const [priceData, setPriceData] = useState([])
  const [lastPrice, setLastPrice] = useState(currentPrice || null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)

  // Define theme colors (shared between initialization and updates)
  const themes = {
    dark: {
      background: '#121212', // Dark grey/black background for chart
      textColor: '#d1d5db', // Light grey text
      gridColor: '#1f2937', // Dark grey grid lines
      borderColor: '#374151', // Dark grey borders
      upColor: '#26a69a', // Teal for up candles
      downColor: '#ef5350', // Red for down candles
      wickUpColor: '#26a69a',
      wickDownColor: '#ef5350'
    },
    light: {
      background: '#ffffff', // White background for chart
      textColor: '#374151', // Dark grey text
      gridColor: '#e5e7eb', // Light grey grid lines
      borderColor: '#d1d5db', // Light grey borders
      upColor: '#16a34a', // Green for up candles
      downColor: '#dc2626', // Red for down candles
      wickUpColor: '#16a34a',
      wickDownColor: '#dc2626'
    }
  }

  // Update chart theme when theme prop changes
  useEffect(() => {
    if (chartRef.current && seriesRef.current) {
      const currentTheme = themes[theme] || themes.dark

      console.log(`Updating chart theme to: ${theme}`, currentTheme)

      // Update chart layout
      chartRef.current.applyOptions({
        layout: {
          background: { type: ColorType.Solid, color: currentTheme.background },
          textColor: currentTheme.textColor,
        },
        grid: {
          vertLines: { color: currentTheme.gridColor },
          horzLines: { color: currentTheme.gridColor },
        },
        timeScale: {
          borderColor: currentTheme.borderColor,
        },
        rightPriceScale: {
          borderColor: currentTheme.borderColor,
        },
      })

      // Update candlestick colors
      seriesRef.current.applyOptions({
        upColor: currentTheme.upColor,
        downColor: currentTheme.downColor,
        wickUpColor: currentTheme.wickUpColor,
        wickDownColor: currentTheme.wickDownColor,
      })
    }
  }, [theme])

  // Fetch historical candles and initialize chart
  useEffect(() => {
    if (!chartContainerRef.current) return

    let isMounted = true

    const initChart = async () => {
      try {
        setIsLoading(true)
        setError(null)

        let candlesData = null

        // PRIORITY 1: If account is connected, ALWAYS fetch from MT5/cTrader (skip cache for fresh data)
        if (accountId) {
          console.log(`Fetching fresh broker data for ${symbol} from account ${accountId} (skipping cache)`)
          
          // Retry logic for broker data (MT5/cTrader can be slow to respond sometimes)
          let retries = 3
          let lastError = null
          
          while (retries > 0 && !candlesData) {
            try {
              candlesData = await api.getCandles(accountId, symbol, "M1", 200)
              if (candlesData && candlesData.candles && candlesData.candles.length > 0) {
                console.log(`✓ Successfully fetched ${candlesData.candles.length} candles from broker for ${symbol}`)
                break
              } else {
                throw new Error('Broker returned empty candle data')
              }
            } catch (error) {
              lastError = error
              retries--
              console.warn(`Broker data fetch attempt failed for ${symbol}, retries left: ${retries}`, error.message)
              
              if (retries > 0) {
                // Wait before retry (exponential backoff)
                await new Promise(resolve => setTimeout(resolve, 1000 * (4 - retries)))
              }
            }
          }
          
          if (!candlesData) {
            console.error(`Failed to fetch broker data for ${symbol} after all retries:`, lastError)
            if (!isMounted) return
            setError(`Unable to fetch data for ${symbol} from your trading account. Please ensure MT5/cTrader is connected and the symbol is available.`)
            setIsLoading(false)
            return
          }
          
          // Cache broker data (but with shorter TTL since we want fresh data)
          const cacheKey = `${accountId}_${symbol}_M1_200`
          candleCache.set(cacheKey, { data: candlesData, timestamp: Date.now() })
        } else {
          // PRIORITY 2: No account - use cache or public data
          const cacheKey = `public_${symbol}_M1_200`
          const cached = candleCache.get(cacheKey)
          
          if (cached && (Date.now() - cached.timestamp < CACHE_DURATION)) {
            console.log(`Using cached public data for ${symbol}`)
            candlesData = cached.data
          } else {
            // Fetch from public market data
            try {
              candlesData = await api.getPublicCandles(symbol, "M1", 200)
              console.log('Using public market data for', symbol)
              
              // Cache public data
              if (candlesData && candlesData.candles && candlesData.candles.length > 0) {
                candleCache.set(cacheKey, { data: candlesData, timestamp: Date.now() })
              }
            } catch (error) {
              console.error('Public market data failed:', error)
              if (!isMounted) return
              setError(`Market data not available for ${symbol}. This symbol may not be supported by free data providers.`)
              setIsLoading(false)
              return
            }
          }
        }

        if (!isMounted) return

        const candles = candlesData.candles || []

        if (candles.length === 0) {
          setError(`No historical data available for ${symbol}. Try a different symbol or connect a trading account.`)
          setIsLoading(false)
          return
        }

    // Wait for container to have dimensions
      const container = chartContainerRef.current

      // Enforce minimum dimensions to ensure axes are always visible
      const MIN_WIDTH = 300
      const MIN_HEIGHT = 200

      const width = Math.max(container.clientWidth || 800, MIN_WIDTH)
      const height = Math.max(container.clientHeight || 400, MIN_HEIGHT)

      if (width === 0 || height === 0) {
        setTimeout(initChart, 100)
        return
      }

      // Clean up existing chart
      if (chartRef.current) {
        chartRef.current.remove()
        chartRef.current = null
      }

        // Use the shared theme definition
        const currentTheme = themes[theme] || themes.dark

        // Create chart with better interaction options
        const chart = createChart(container, {
          layout: {
            background: { type: ColorType.Solid, color: currentTheme.background },
            textColor: currentTheme.textColor,
            fontSize: 12,
            fontFamily: 'Trebuchet MS, Roboto, Ubuntu, sans-serif',
          },
          grid: {
            vertLines: { color: currentTheme.gridColor },
            horzLines: { color: currentTheme.gridColor },
          },
          width: width,
          height: height,
          timeScale: {
            timeVisible: true,
            secondsVisible: false,
            borderColor: currentTheme.borderColor,
            rightOffset: 6, // Reduced right offset to maximize chart area
            barSpacing: 6, // Space between bars
            minBarSpacing: 0.5,
            visible: true, // Ensure time axis is always visible
            fixLeftEdge: false,
            fixRightEdge: false,
            borderVisible: true,
          },
          rightPriceScale: {
            borderColor: currentTheme.borderColor,
            scaleMargins: {
              top: 0.03,  // Further reduced margins to maximize chart area
              bottom: 0.03, // Further reduced margins to maximize chart area
            },
            autoScale: true, // Auto-scale price axis to fit visible data
            visible: true, // Ensure price axis is always visible
            alignLabels: true,
            borderVisible: true,
          },
          leftPriceScale: {
            visible: false,
          },
          handleScroll: {
            mouseWheel: true,
            pressedMouseMove: true,
            horzTouchDrag: true,
            vertTouchDrag: true,
          },
          handleScale: {
            axisPressedMouseMove: true,
            mouseWheel: true,
            pinch: true,
          },
        })

        chartRef.current = chart

        // Add candlestick series
        const candlestickSeries = chart.addCandlestickSeries({
          upColor: currentTheme.upColor,
          downColor: currentTheme.downColor,
          borderVisible: false,
          wickUpColor: currentTheme.wickUpColor,
          wickDownColor: currentTheme.wickDownColor,
        })

        seriesRef.current = candlestickSeries

        // Convert candles to chart format (time needs to be Unix timestamp)
        const chartData = candles.map(candle => {
          // Handle different time formats
          let timestamp
          if (typeof candle.time === 'string') {
            // ISO string format (e.g., "2025-12-18 09:27:00" or "2025-12-18T09:27:00")
            timestamp = Math.floor(new Date(candle.time.replace(' ', 'T')).getTime() / 1000)
          } else {
            // Already a Unix timestamp
            timestamp = candle.time
          }

          return {
            time: timestamp,
            open: candle.open,
            high: candle.high,
            low: candle.low,
            close: candle.close,
          }
        })

        candlestickSeries.setData(chartData)
        setPriceData(chartData)

        // Set current bar to last candle
        if (chartData.length > 0) {
          currentBarRef.current = { ...chartData[chartData.length - 1] }
          setLastPrice(chartData[chartData.length - 1].close)
        }

        // Auto-focus on the latest data with proper visibility
        // Use setTimeout to ensure the chart has fully rendered
        setTimeout(() => {
          if (chartRef.current && chartData.length > 0) {
            // Fit content to show all data properly scaled
            chart.timeScale().fitContent()

            // Scroll to the right to show latest candles
            // Negative value scrolls right (to show latest data)
            chart.timeScale().scrollToPosition(-5, false)
          }
        }, 100)

        // Add custom mouse wheel handler for faster zoom
        const handleWheel = (event) => {
          if (!chartRef.current) return

          // Check if Ctrl key is pressed for zoom (standard behavior)
          if (event.ctrlKey || event.metaKey) {
            event.preventDefault()
            const delta = -event.deltaY
            const zoomSpeed = 0.02 // Increase for faster zoom

            if (delta > 0) {
              // Zoom in
              chart.timeScale().applyOptions({
                barSpacing: Math.min(50, (chart.timeScale().options().barSpacing || 6) * (1 + zoomSpeed))
              })
            } else {
              // Zoom out
              chart.timeScale().applyOptions({
                barSpacing: Math.max(0.5, (chart.timeScale().options().barSpacing || 6) * (1 - zoomSpeed))
              })
            }
          }
        }

        container.addEventListener('wheel', handleWheel, { passive: false })

        setIsLoading(false)

        // Connect to WebSocket for live price updates (only if account is connected)
        if (!accountId) {
          console.log('No account connected - WebSocket updates disabled')
          return
        }

        const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8081"
        // Use /api/ws path to match backend route
        const wsUrl = API_URL.replace(/^http/, 'ws').replace(/^https/, 'wss') + `/api/ws/${accountId}/prices?symbol=${encodeURIComponent(symbol)}`

        try {
          console.log(`Connecting WebSocket for ${symbol}: ${wsUrl}`)
          const ws = new WebSocket(wsUrl)
          wsRef.current = ws

          ws.onopen = () => {
            console.log(`WebSocket connected for live prices: ${symbol}`)
            setError(null) // Clear any previous errors
          }

          ws.onmessage = (event) => {
            if (!isMounted || !seriesRef.current) return

            try {
              const tick = JSON.parse(event.data)
              
              if (tick.error) {
                console.error('WebSocket error:', tick.error)
                return
              }

              // Use mid price (average of bid/ask) or last price
              const price = tick.last || (tick.bid + tick.ask) / 2
          const now = Math.floor(Date.now() / 1000)
              
              // Get current minute timestamp (rounded down)
              const currentMinute = Math.floor(now / 60) * 60

              if (!currentBarRef.current) {
                // Initialize current bar
                currentBarRef.current = {
                  time: currentMinute,
                  open: price,
                  high: price,
                  low: price,
                  close: price,
                }
                seriesRef.current.update(currentBarRef.current)
              } else {
                const barTime = currentBarRef.current.time
                
                if (currentMinute > barTime) {
            // New minute - finalize old bar and create new one
                  const newBar = {
                    time: currentMinute,
                    open: price,
                    high: price,
                    low: price,
                    close: price,
                  }
                  currentBarRef.current = newBar
            seriesRef.current.update(newBar)
            setPriceData(prev => [...prev.slice(-199), newBar])

            // Scroll to show the latest bar when new minute starts
            if (chartRef.current) {
              chartRef.current.timeScale().scrollToRealTime()
            }
          } else {
            // Same minute - update current bar
                  currentBarRef.current = {
                    ...currentBarRef.current,
                    high: Math.max(currentBarRef.current.high, price),
                    low: Math.min(currentBarRef.current.low, price),
                    close: price,
                  }
                  seriesRef.current.update(currentBarRef.current)
                }
          }
          
              setLastPrice(price)
              
          // Notify parent component of price update
          if (onPriceUpdate) {
                onPriceUpdate(price)
              }
            } catch (e) {
              console.error('Error processing WebSocket message:', e)
          }
          }

          ws.onerror = (error) => {
            console.error('WebSocket error for', symbol, ':', error)
            // Don't set error immediately - wait for onclose to see if it's a connection rejection
          }

          ws.onclose = (event) => {
            console.log(`WebSocket disconnected for ${symbol}. Code: ${event.code}, Reason: ${event.reason || 'No reason'}`)
            
            // Clear any existing reconnect timeout
            if (reconnectTimeoutRef.current) {
              clearTimeout(reconnectTimeoutRef.current)
              reconnectTimeoutRef.current = null
            }
            
            // Only show error if it wasn't a normal closure and we're still mounted
            if (event.code !== 1000 && isMounted && accountId) {
              // Don't set error for 403 (Forbidden) - that's expected if broker not connected
              if (event.code !== 1008 && event.code !== 403) {
                setError('Failed to connect to live price feed')
              }
              
              // Try to reconnect after 5 seconds (only if not manually closed)
              if (event.code !== 1000) {
                reconnectTimeoutRef.current = setTimeout(() => {
                  if (isMounted && accountId && wsRef.current === null) {
                    console.log(`Attempting to reconnect WebSocket for ${symbol}...`)
                    // Reconnect by creating new WebSocket
                    const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8081"
                    const wsUrl = API_URL.replace(/^http/, 'ws').replace(/^https/, 'wss') + `/api/ws/${accountId}/prices?symbol=${encodeURIComponent(symbol)}`
                    try {
                      const newWs = new WebSocket(wsUrl)
                      wsRef.current = newWs
                      newWs.onopen = () => {
                        console.log(`WebSocket reconnected for ${symbol}`)
                        setError(null)
                      }
                      newWs.onmessage = ws.onmessage
                      newWs.onerror = ws.onerror
                      newWs.onclose = ws.onclose
                    } catch (e) {
                      console.error('Error reconnecting WebSocket:', e)
                    }
                  }
                }, 5000)
              }
            }
          }
        } catch (e) {
          console.error('Error creating WebSocket:', e)
          setError('Failed to connect to live price feed')
        }

        // Handle resize
        const handleResize = () => {
          if (chartContainerRef.current && chartRef.current) {
            // Enforce minimum dimensions to ensure axes are always visible
            const MIN_WIDTH = 300
            const MIN_HEIGHT = 200

            const width = Math.max(chartContainerRef.current.clientWidth, MIN_WIDTH)
            const height = Math.max(chartContainerRef.current.clientHeight, MIN_HEIGHT)

            if (width > 0 && height > 0) {
              chartRef.current.applyOptions({
                width: width,
                height: height,
              })
            }
          }
        }

        window.addEventListener('resize', handleResize)
        
        const resizeObserver = new ResizeObserver(() => {
          handleResize()
        })
        
        if (chartContainerRef.current) {
          resizeObserver.observe(chartContainerRef.current)
        }

        // Cleanup function
        return () => {
          window.removeEventListener('resize', handleResize)
          container.removeEventListener('wheel', handleWheel)
          resizeObserver.disconnect()
          if (wsRef.current) {
            wsRef.current.close()
            wsRef.current = null
          }
          if (chartRef.current) {
            chartRef.current.remove()
            chartRef.current = null
          }
        }
      } catch (err) {
        console.error('Error initializing chart:', err)
        setError(err.message || 'Failed to load chart data')
        setIsLoading(false)
      }
    }

    initChart()

    return () => {
      isMounted = false
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current)
        reconnectTimeoutRef.current = null
      }
      if (wsRef.current) {
        wsRef.current.close(1000, 'Component unmounting')
        wsRef.current = null
      }
      if (chartRef.current) {
        chartRef.current.remove()
        chartRef.current = null
      }
    }
  }, [accountId, symbol])

  // Update lastPrice when currentPrice prop changes
  useEffect(() => {
    if (currentPrice) {
      setLastPrice(currentPrice)
    }
  }, [currentPrice])

  // Get current theme for container styling
  const currentTheme = themes[theme] || themes.dark

  return (
    <div 
      ref={chartContainerRef} 
      className="chart-container" 
      style={{ 
        width: '100%', 
        height: '100%',
        position: 'relative',
        backgroundColor: currentTheme.background // Match chart background
      }}
    >
      {isLoading && (
        <div style={{
          position: 'absolute',
          top: '50%',
          left: '50%',
          transform: 'translate(-50%, -50%)'
        }}>
          <LoadingSpinner size="medium" message={`Loading ${symbol}...`} />
        </div>
      )}
      {error && (
        <div style={{
          position: 'absolute',
          top: '50%',
          left: '50%',
          transform: 'translate(-50%, -50%)',
          color: theme === 'dark' ? '#ef5350' : '#dc2626',
          fontSize: '13px',
          textAlign: 'center',
          padding: '20px',
          maxWidth: '80%',
          background: theme === 'dark' ? 'rgba(239, 83, 80, 0.15)' : 'rgba(220, 38, 38, 0.1)',
          borderRadius: '8px',
          border: `1px solid ${theme === 'dark' ? 'rgba(239, 83, 80, 0.4)' : 'rgba(220, 38, 38, 0.3)'}`
        }}>
          <i className="fa-solid fa-exclamation-triangle" style={{ marginRight: '8px' }}></i>
          {error}
        </div>
      )}
    </div>
  )
}

export default Chart
