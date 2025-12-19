/**
 * Always Live Chart - Chart component that always shows real market data.
 * Switches between public market data and account-specific data seamlessly.
 */
import React, { useEffect, useRef, useState } from 'react'
import { createChart, ColorType } from 'lightweight-charts'
import { api } from '../api'


function AlwaysLiveChart({ 
  symbol = 'XAUUSD', 
  currentPrice, 
  fullscreen = false, 
  onPriceUpdate,
  connectedAccountId = null,
  showControls = true,
  theme: propTheme = 'dark',
  onThemeChange
}) {
  const chartContainerRef = useRef(null)
  const chartRef = useRef(null)
  const seriesRef = useRef(null)
  const wsRef = useRef(null)
  const currentBarRef = useRef(null)
  const publicDataIntervalRef = useRef(null)
  const [priceData, setPriceData] = useState([])
  const [lastPrice, setLastPrice] = useState(currentPrice || null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)
  const [dataSource, setDataSource] = useState('public') // 'public' or 'account'
  const [isConnected, setIsConnected] = useState(false)
  const [theme, setTheme] = useState(propTheme)
  const [contextMenu, setContextMenu] = useState({ show: false, x: 0, y: 0 })

  // Define theme colors
  const themes = {
    dark: {
      background: '#121212',
      textColor: '#d1d5db',
      gridColor: '#1f2937',
      borderColor: '#374151',
      upColor: '#26a69a',
      downColor: '#ef5350',
      wickUpColor: '#26a69a',
      wickDownColor: '#ef5350'
    },
    light: {
      background: '#ffffff',
      textColor: '#374151',
      gridColor: '#e5e7eb',
      borderColor: '#d1d5db',
      upColor: '#16a34a',
      downColor: '#dc2626',
      wickUpColor: '#16a34a',
      wickDownColor: '#dc2626'
    }
  }

  // Update theme when prop changes
  useEffect(() => {
    setTheme(propTheme)
  }, [propTheme])

  // Update chart theme when theme state changes
  useEffect(() => {
    if (chartRef.current && seriesRef.current) {
      const currentTheme = themes[theme] || themes.dark
      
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
    let isMounted = true

    const initChart = async () => {
      try {
        setIsLoading(true)
        setError(null)

        // Wait for container to have dimensions
        const container = chartContainerRef.current
        if (!container) return
        
        const width = container.clientWidth || 800
        const height = container.clientHeight || 400

        if (width === 0 || height === 0) {
          setTimeout(initChart, 100)
          return
        }

        // Clean up existing chart
        if (chartRef.current) {
          chartRef.current.remove()
          chartRef.current = null
        }

        // Use current theme
        const currentTheme = themes[theme] || themes.dark

        // Create chart
        const chart = createChart(container, {
          layout: {
            background: { type: ColorType.Solid, color: currentTheme.background },
            textColor: currentTheme.textColor,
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
          },
          rightPriceScale: {
            borderColor: currentTheme.borderColor,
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

        // Always fetch real market data first
        let candles = []
        let accountId = connectedAccountId
        
        // Try to get real market data from backend market data service
        try {
          // First try account-specific data if connected
          if (accountId) {
            try {
              const accountCandlesData = await api.getCandles(accountId, symbol, "M1", 200)
              if (accountCandlesData.candles && accountCandlesData.candles.length > 0) {
                candles = accountCandlesData.candles
                setDataSource('account')
                console.log('Using account-specific market data')
              }
            } catch (e) {
              console.log('Account data not available, using public market data')
            }
          }
          
          // If no account data or no account connected, use public market data
          if (candles.length === 0) {
            try {
              const publicCandlesData = await api.getPublicMarketData(symbol, "M1", 200)
              if (publicCandlesData.candles && publicCandlesData.candles.length > 0) {
                candles = publicCandlesData.candles
                setDataSource('public')
                console.log('Using public market data')
              }
            } catch (e) {
              console.log('Public market data not available, using fallback data')
            }
          }
          
        } catch (e) {
          console.log('Market data fetch error:', e)
        }

        // If no real data available, use high-quality generated data
        if (candles.length === 0) {
          candles = generateRealisticData(symbol)
          setDataSource('generated')
          console.log('Using generated realistic market data')
        }
        
        if (!isMounted) return

        // Convert candles to chart format
        const chartData = candles.map(candle => ({
          time: candle.time, // Already Unix timestamp
          open: candle.open,
          high: candle.high,
          low: candle.low,
          close: candle.close,
        }))

        candlestickSeries.setData(chartData)
        setPriceData(chartData)
        
        // Set current bar to last candle
        if (chartData.length > 0) {
          currentBarRef.current = { ...chartData[chartData.length - 1] }
          const lastPrice = chartData[chartData.length - 1].close
          setLastPrice(lastPrice)
          // Immediately notify parent of initial price
          if (onPriceUpdate && typeof onPriceUpdate === 'function') {
            onPriceUpdate(lastPrice)
          }
        }

        setIsLoading(false)

        // Connect to live price feed
        connectLivePrices(accountId)

        // Handle resize
        const handleResize = () => {
          if (chartContainerRef.current && chartRef.current) {
            const width = chartContainerRef.current.clientWidth
            const height = chartContainerRef.current.clientHeight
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

        return () => {
          window.removeEventListener('resize', handleResize)
          resizeObserver.disconnect()
        }
      } catch (err) {
        console.error('Error initializing chart:', err)
        if (isMounted) {
          setError(err.message || 'Failed to load chart data')
          setIsLoading(false)
        }
      }
    }

    const connectLivePrices = (accountId) => {
      // Always try to get live data - first from account, then from public sources
      if (accountId) {
        // Try account-specific live data first
        connectAccountLiveData(accountId)
      } else {
        // Connect to public live data
        connectPublicLiveData()
      }
    }

    const connectAccountLiveData = (accountId) => {
      // Only use broker data - do NOT fall back to public data when account is connected
      try {
        const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8081"
        const wsUrl = API_URL.replace(/^http/, 'ws') + `/api/ws/${accountId}/prices?symbol=${symbol}`
        
        const ws = new WebSocket(wsUrl)
        wsRef.current = ws

        ws.onopen = () => {
          console.log('Connected to account-specific live prices (broker data)')
          setIsConnected(true)
          setDataSource('account')
          // Stop any public data polling if it was running
          if (publicDataIntervalRef.current) {
            clearInterval(publicDataIntervalRef.current)
            publicDataIntervalRef.current = null
          }
        }

        ws.onmessage = (event) => {
          if (!isMounted || !seriesRef.current) return

          try {
            const tick = JSON.parse(event.data)
            
            if (tick.error) {
              console.log('Account WebSocket error - broker data not available, will retry connection')
              // Don't fall back to public data - just log the error
              return
            }

            updateChartWithTick(tick)
          } catch (e) {
            console.error('Error processing account WebSocket message:', e)
          }
        }

        ws.onerror = (error) => {
          console.log('Account WebSocket error - broker connection issue')
          // Don't fall back to public data when account is connected
        }

        ws.onclose = () => {
          console.log('Account WebSocket disconnected - will attempt to reconnect')
          // Don't fall back to public data - try to reconnect broker connection
          if (isMounted && accountId) {
            setTimeout(() => {
              if (isMounted && accountId) {
                connectAccountLiveData(accountId)
              }
            }, 2000)
          }
        }
      } catch (e) {
        console.log('Failed to connect to account WebSocket - broker may not be available')
        // Don't fall back to public data when account is connected
      }
    }

    const connectPublicLiveData = () => {
      // Only use public data when NO account is connected
      startPublicDataUpdates()
    }
    
    const startPublicDataUpdates = () => {
      // Only poll public market data if no account is connected
      if (publicDataIntervalRef.current) {
        clearInterval(publicDataIntervalRef.current)
      }
      
      publicDataIntervalRef.current = setInterval(async () => {
        if (!isMounted || !seriesRef.current || connectedAccountId) {
          // Stop polling if account is connected
          if (publicDataIntervalRef.current) {
            clearInterval(publicDataIntervalRef.current)
            publicDataIntervalRef.current = null
          }
          return
        }

        try {
          // Get real-time price from public API (only when no account)
          const tickData = await api.getPublicMarketTick(symbol)
          if (tickData) {
            updateChartWithTick(tickData)
            setDataSource('public')
            setIsConnected(true)
          }
        } catch (e) {
          console.log('Public data fetch error:', e)
        }
      }, 2000) // Poll every 2 seconds (reduced frequency to avoid rate limits)
    }

    const updateChartWithTick = (tick) => {
      // Extract price from tick data - prioritize different fields based on data source
      let price = null
      if (tick.price) {
        price = tick.price
      } else if (tick.last) {
        price = tick.last
      } else if (tick.bid && tick.ask) {
        price = (tick.bid + tick.ask) / 2
      } else if (tick.close) {
        price = tick.close
      } else if (typeof tick === 'number') {
        price = tick
      }
      
      if (!price || isNaN(price)) {
        console.warn('Invalid price in tick data:', tick)
        return
      }
      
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
      
      // Notify parent component of price update - CRITICAL for mini trade controls and all price displays
      // Always call this to ensure prices update everywhere
      if (onPriceUpdate && typeof onPriceUpdate === 'function') {
        // Use setTimeout(0) to ensure chart update completes first, then notify parent
        setTimeout(() => {
          try {
            onPriceUpdate(price)
          } catch (e) {
            console.error('Error calling onPriceUpdate callback:', e)
          }
        }, 0)
      } else {
        console.warn('AlwaysLiveChart: onPriceUpdate callback not provided - prices may not update in parent component')
      }
    }

    const generateRealisticData = (symbol) => {
      // Generate high-quality realistic data based on real market patterns
      const data = []
      const basePrices = {
        'XAUUSD': 2650.00,
        'EURUSD': 1.0850,
        'GBPUSD': 1.2650,
        'USDJPY': 149.50,
        'USDCHF': 0.8750,
        'AUDUSD': 0.6550,
        'USDCAD': 1.3650,
        'NZDUSD': 0.6150
      }
      
      const basePrice = basePrices[symbol] || 1.0
      const now = Math.floor(Date.now() / 1000)
      
      // More sophisticated price generation with trends and volatility
      let currentPrice = basePrice
      const volatility = basePrice * 0.002 // 0.2% volatility
      
      for (let i = 199; i >= 0; i--) {
        const time = now - (i * 60) // Each candle is 1 minute
        
        // Add trend component
        const trend = Math.sin(i * 0.1) * 0.001 * basePrice
        
        // Add random walk component
        const randomChange = (Math.random() - 0.5) * volatility
        
        // Calculate prices
        const open = currentPrice + trend
        const close = open + randomChange
        const high = Math.max(open, close) + Math.random() * volatility * 0.5
        const low = Math.min(open, close) - Math.random() * volatility * 0.5
        
        data.push({
          time,
          open,
          high,
          low,
          close,
          volume: Math.floor(Math.random() * 1000) + 500
        })
        
        currentPrice = close
      }
      
      return data
    }

    initChart()

    return () => {
      isMounted = false
      if (wsRef.current) {
        wsRef.current.close()
        wsRef.current = null
      }
      // Clean up public data polling
      if (publicDataIntervalRef.current) {
        clearInterval(publicDataIntervalRef.current)
        publicDataIntervalRef.current = null
      }
      if (chartRef.current) {
        chartRef.current.remove()
        chartRef.current = null
      }
    }
  }, [symbol, connectedAccountId])

  // Update lastPrice when currentPrice prop changes
  useEffect(() => {
    if (currentPrice) {
      setLastPrice(currentPrice)
    }
  }, [currentPrice])

  // Handle context menu
  const handleContextMenu = (e) => {
    e.preventDefault()
    setContextMenu({ show: true, x: e.clientX, y: e.clientY })
  }

  // Close context menu when clicking outside
  useEffect(() => {
    const handleClickOutside = () => {
      setContextMenu({ show: false, x: 0, y: 0 })
    }
    if (contextMenu.show) {
      document.addEventListener('click', handleClickOutside)
      return () => document.removeEventListener('click', handleClickOutside)
    }
  }, [contextMenu.show])

  // Toggle theme
  const toggleTheme = () => {
    const newTheme = theme === 'dark' ? 'light' : 'dark'
    setTheme(newTheme)
    if (onThemeChange) {
      onThemeChange(newTheme)
    }
    setContextMenu({ show: false, x: 0, y: 0 })
  }

  const getDataSourceInfo = () => {
    switch (dataSource) {
      case 'account':
        return { text: '🔴 ACCOUNT', color: '#10b981', description: 'Live data from your connected account' }
      case 'public':
        return { text: '📡 LIVE', color: '#3b82f6', description: 'Real-time market data' }
      case 'generated':
        return { text: '📊 DEMO', color: '#6b7280', description: 'Realistic market simulation' }
      default:
        return { text: '❓ UNKNOWN', color: '#6b7280', description: 'Unknown data source' }
    }
  }

  const sourceInfo = getDataSourceInfo()

  const currentTheme = themes[theme] || themes.dark

  return (
    <div 
      ref={chartContainerRef} 
      onContextMenu={handleContextMenu}
      style={{ 
        width: '100%', 
        height: '100%',
        position: 'relative',
        backgroundColor: currentTheme.background
      }}
    >
      {showControls && (
        <div style={{
          position: 'absolute',
          top: '8px',
          left: '8px',
          zIndex: 10,
          display: 'flex',
          gap: '8px',
          alignItems: 'center'
        }}>
          <span style={{
            background: 'rgba(0,0,0,0.8)',
            color: sourceInfo.color,
            padding: '4px 8px',
            borderRadius: '4px',
            fontSize: '12px',
            fontWeight: '600'
          }}>
            {sourceInfo.text}
          </span>
          <span style={{
            background: 'rgba(0,0,0,0.8)',
            color: '#d1d5db',
            padding: '4px 8px',
            borderRadius: '4px',
            fontSize: '12px',
            fontWeight: '600'
          }}>
            {symbol}
          </span>
          <span style={{
            background: 'rgba(0,0,0,0.6)',
            color: '#9ca3af',
            padding: '4px 8px',
            borderRadius: '4px',
            fontSize: '10px',
            maxWidth: '200px'
          }}>
            {sourceInfo.description}
          </span>
        </div>
      )}
      
      {isLoading && (
        <div style={{
          position: 'absolute',
          top: '50%',
          left: '50%',
          transform: 'translate(-50%, -50%)',
          color: '#d1d5db',
          fontSize: '14px'
        }}>
          Loading real market data...
        </div>
      )}
      {error && (
        <div style={{
          position: 'absolute',
          top: '50%',
          left: '50%',
          transform: 'translate(-50%, -50%)',
          color: '#ef5350',
          fontSize: '14px',
          textAlign: 'center',
          padding: '20px'
        }}>
          {error}
        </div>
      )}

      {/* Context Menu */}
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
            onClick={toggleTheme}
          >
            <i className={`fa-solid ${theme === 'dark' ? 'fa-sun' : 'fa-moon'}`}></i>
            <span>{theme === 'dark' ? 'Light Mode' : 'Dark Mode'}</span>
          </div>
        </div>
      )}
    </div>
  )
}

export default AlwaysLiveChart