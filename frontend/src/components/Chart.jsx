import React, { useEffect, useRef, useState } from 'react'
import { createChart, ColorType } from 'lightweight-charts'
import { api } from '../api'

function Chart({ accountId, symbol = 'XAUUSD', currentPrice, fullscreen = false, onPriceUpdate }) {
  const chartContainerRef = useRef(null)
  const chartRef = useRef(null)
  const seriesRef = useRef(null)
  const wsRef = useRef(null)
  const currentBarRef = useRef(null)
  const [priceData, setPriceData] = useState([])
  const [lastPrice, setLastPrice] = useState(currentPrice || null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)

  // Fetch historical candles and initialize chart
  useEffect(() => {
    if (!chartContainerRef.current) return

    let isMounted = true

    const initChart = async () => {
      try {
        setIsLoading(true)
        setError(null)

        let candlesData = null

        // Try to fetch from account if available, otherwise use public data
        if (accountId) {
          try {
            candlesData = await api.getCandles(accountId, symbol, "M1", 200)
          } catch (error) {
            console.log('Account candles not available, trying public data:', error)
          }
        }

        // If no account data, use public market data
        if (!candlesData || !candlesData.candles || candlesData.candles.length === 0) {
          try {
            candlesData = await api.getPublicCandles(symbol, "M1", 200)
            console.log('Using public market data for', symbol)
          } catch (error) {
            console.error('Public market data also failed:', error)
          }
        }
        
        if (!isMounted) return

        const candles = candlesData.candles || []
        
        if (candles.length === 0) {
          setError("No historical data available")
          setIsLoading(false)
          return
        }

    // Wait for container to have dimensions
      const container = chartContainerRef.current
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

        setIsLoading(false)

        // Connect to WebSocket for live price updates (only if account is connected)
        if (!accountId) {
          console.log('No account connected - WebSocket updates disabled')
          return
        }

        const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8081"
        const wsUrl = API_URL.replace(/^http/, 'ws') + `/ws/${accountId}/prices`

        try {
          const ws = new WebSocket(wsUrl)
          wsRef.current = ws

          ws.onopen = () => {
            console.log('WebSocket connected for live prices')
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
            console.error('WebSocket error:', error)
            setError('Failed to connect to live price feed')
          }

          ws.onclose = () => {
            console.log('WebSocket disconnected')
            // Try to reconnect after 5 seconds
            setTimeout(() => {
              if (isMounted && accountId) {
                initChart()
              }
            }, 5000)
          }
        } catch (e) {
          console.error('Error creating WebSocket:', e)
          setError('Failed to connect to live price feed')
        }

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

        // Cleanup function
        return () => {
          window.removeEventListener('resize', handleResize)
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
      if (wsRef.current) {
        wsRef.current.close()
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

  return (
    <div 
      ref={chartContainerRef} 
      className="chart-container" 
      style={{ 
        width: '100%', 
        height: '100%',
        position: 'relative'
      }}
    >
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

export default Chart
