/**
 * Standalone Chart - Chart component that works independently of account connections.
 * Can connect to accounts when available for live data.
 */
import React, { useEffect, useRef, useState } from 'react'
import { createChart, ColorType } from 'lightweight-charts'
import { api } from '../api'


function StandaloneChart({ 
  symbol = 'XAUUSD', 
  currentPrice, 
  fullscreen = false, 
  onPriceUpdate,
  connectedAccountId = null,
  showControls = true 
}) {
  const chartContainerRef = useRef(null)
  const chartRef = useRef(null)
  const seriesRef = useRef(null)
  const wsRef = useRef(null)
  const currentBarRef = useRef(null)
  const [priceData, setPriceData] = useState([])
  const [lastPrice, setLastPrice] = useState(currentPrice || null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)
  const [isConnected, setIsConnected] = useState(false)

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

        // Create chart
        const chart = createChart(container, {
          layout: {
            background: { type: ColorType.Solid, color: '#121212' },
            textColor: '#d1d5db',
          },
          grid: {
            vertLines: { color: '#1f2937' },
            horzLines: { color: '#1f2937' },
          },
          width: width,
          height: height,
          timeScale: {
            timeVisible: true,
            secondsVisible: false,
            borderColor: '#374151',
          },
          rightPriceScale: {
            borderColor: '#374151',
          },
        })

        chartRef.current = chart

        // Add candlestick series
        const candlestickSeries = chart.addCandlestickSeries({
          upColor: '#26a69a',
          downColor: '#ef5350',
          borderVisible: false,
          wickUpColor: '#26a69a',
          wickDownColor: '#ef5350',
        })

        seriesRef.current = candlestickSeries

        // Try to get historical data from any connected account
        let candles = []
        let accountId = connectedAccountId

        if (!accountId) {
          // Try to get any connected account from the backend
          try {
            const accounts = await api.listAccounts()
            const connectedAccount = accounts.find(acc => acc.trading_enabled || acc.manual_pause)
            if (connectedAccount) {
              accountId = connectedAccount.id
            }
          } catch (e) {
            console.log('No accounts available for historical data')
          }
        }

        if (accountId) {
          try {
            const candlesData = await api.getCandles(accountId, symbol, "M1", 200)
            candles = candlesData.candles || []
          } catch (e) {
            console.log('Could not fetch historical data:', e)
          }
        }

        // If no historical data, create mock data for demonstration
        if (candles.length === 0) {
          const mockData = generateMockData(symbol)
          candles = mockData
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
          setLastPrice(chartData[chartData.length - 1].close)
        }

        setIsLoading(false)

        // Connect to live price feed if account is available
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
      if (!accountId) {
        // No account available, create mock price updates
        startMockPriceUpdates()
        return
      }

      try {
        const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8081"
        const wsUrl = API_URL.replace(/^http/, 'ws') + `/ws/${accountId}/prices`
        
        const ws = new WebSocket(wsUrl)
        wsRef.current = ws

        ws.onopen = () => {
          console.log('WebSocket connected for live prices')
          setIsConnected(true)
        }

        ws.onmessage = (event) => {
          if (!isMounted || !seriesRef.current) return

          try {
            const tick = JSON.parse(event.data)
            
            if (tick.error) {
              console.error('WebSocket error:', tick.error)
              setIsConnected(false)
              return
            }

            updateChartWithTick(tick)
          } catch (e) {
            console.error('Error processing WebSocket message:', e)
          }
        }

        ws.onerror = (error) => {
          console.error('WebSocket error:', error)
          setIsConnected(false)
          // Fall back to mock prices
          startMockPriceUpdates()
        }

        ws.onclose = () => {
          console.log('WebSocket disconnected')
          setIsConnected(false)
          // Try to reconnect after 5 seconds, or fallback to mock
          setTimeout(() => {
            if (isMounted) {
              connectLivePrices(accountId)
            }
          }, 5000)
        }
      } catch (e) {
        console.error('Error creating WebSocket:', e)
        setIsConnected(false)
        startMockPriceUpdates()
      }
    }

    const startMockPriceUpdates = () => {
      // Generate mock price updates for demonstration
      const mockInterval = setInterval(() => {
        if (!isMounted || !seriesRef.current || !currentBarRef.current) {
          clearInterval(mockInterval)
          return
        }

        const basePrice = currentBarRef.current.close
        const change = (Math.random() - 0.5) * 0.5 // Small random change
        const newPrice = basePrice + change

        const tick = {
          last: newPrice,
          bid: newPrice - 0.1,
          ask: newPrice + 0.1,
          time: Math.floor(Date.now() / 1000)
        }

        updateChartWithTick(tick)
      }, 1000)

      // Clean up interval on unmount
      return () => clearInterval(mockInterval)
    }

    const updateChartWithTick = (tick) => {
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
    }

    const generateMockData = (symbol) => {
      // Generate mock historical data for demonstration
      const data = []
      const basePrice = symbol === 'XAUUSD' ? 2650 : symbol === 'EURUSD' ? 1.08 : 1.0
      const now = Math.floor(Date.now() / 1000)
      
      for (let i = 199; i >= 0; i--) {
        const time = now - (i * 60) // Each candle is 1 minute
        const open = basePrice + (Math.random() - 0.5) * 2
        const close = open + (Math.random() - 0.5) * 1
        const high = Math.max(open, close) + Math.random() * 0.5
        const low = Math.min(open, close) - Math.random() * 0.5
        
        data.push({
          time,
          open,
          high,
          low,
          close,
          volume: Math.floor(Math.random() * 1000) + 100
        })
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

  return (
    <div 
      ref={chartContainerRef} 
      style={{ 
        width: '100%', 
        height: '100%',
        position: 'relative'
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
            background: 'rgba(0,0,0,0.7)',
            color: isConnected ? '#10b981' : '#6b7280',
            padding: '4px 8px',
            borderRadius: '4px',
            fontSize: '12px',
            fontWeight: '600'
          }}>
            {isConnected ? '🔴 LIVE' : '📊 DEMO'}
          </span>
          <span style={{
            background: 'rgba(0,0,0,0.7)',
            color: '#d1d5db',
            padding: '4px 8px',
            borderRadius: '4px',
            fontSize: '12px',
            fontWeight: '600'
          }}>
            {symbol}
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
          Loading chart data...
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
    </div>
  )
}

export default StandaloneChart