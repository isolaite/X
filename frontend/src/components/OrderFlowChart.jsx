import React, { useEffect, useRef, useState } from 'react'
import LoadingSpinner from './LoadingSpinner'

function OrderFlowChart({ accountId, symbol = 'XAUUSD', theme = 'dark' }) {
  const canvasRef = useRef(null)
  const wsRef = useRef(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState(null)
  const [orderFlowData, setOrderFlowData] = useState({
    dom: { bids: [], asks: [] },
    footprint: { current_minute: { buy_volume: 0, sell_volume: 0, price_levels: {} }, historical_minutes: [] }
  })
  const [scrollOffset, setScrollOffset] = useState(0)
  const [zoomLevel, setZoomLevel] = useState(1)

  const themes = {
    dark: {
      background: '#121212',
      textColor: '#d1d5db',
      gridColor: '#1f2937',
      buyColor: '#26a69a',
      sellColor: '#ef5350',
      bidColor: '#16a34a',
      askColor: '#dc2626',
      levelColor: '#374151'
    },
    light: {
      background: '#ffffff',
      textColor: '#374151',
      gridColor: '#e5e7eb',
      buyColor: '#16a34a',
      sellColor: '#dc2626',
      bidColor: '#10b981',
      askColor: '#ef4444',
      levelColor: '#d1d5db'
    }
  }

  const currentTheme = themes[theme] || themes.dark

  useEffect(() => {
    if (!accountId) {
      setError('Account connection required for Order Flow data')
      setIsLoading(false)
      return
    }

    let isMounted = true

    const connectWebSocket = () => {
      const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8081"
      const wsUrl = API_URL.replace(/^http/, 'ws').replace(/^https/, 'wss') + 
        `/api/ws/${accountId}/order_flow?symbol=${encodeURIComponent(symbol)}`

      try {
        console.log(`Connecting to Order Flow WebSocket: ${wsUrl}`)
        const ws = new WebSocket(wsUrl)
        wsRef.current = ws

        ws.onopen = () => {
          console.log(`Order Flow WebSocket connected for ${symbol}`)
          setIsLoading(false)
          setError(null)
        }

        ws.onmessage = (event) => {
          if (!isMounted) return

          try {
            const data = JSON.parse(event.data)
            
            if (data.error) {
              console.error('Order Flow WebSocket error:', data.error)
              if (data.connected_accounts) {
                console.log('Connected accounts:', data.connected_accounts)
                console.log('Requested account:', data.requested_account)
              }
              setError(data.error)
              setIsLoading(false)
              return
            }

            // Successfully received data
            setIsLoading(false)
            setOrderFlowData({
              dom: data.dom || { bids: [], asks: [] },
              footprint: data.footprint || { current_minute: { buy_volume: 0, sell_volume: 0, price_levels: {} }, historical_minutes: [] }
            })
          } catch (e) {
            console.error('Error processing Order Flow message:', e)
            setError('Failed to process order flow data')
            setIsLoading(false)
          }
        }

        ws.onerror = (error) => {
          console.error('Order Flow WebSocket error:', error)
          setError('Failed to connect to Order Flow data stream')
        }

        ws.onclose = (event) => {
          console.log(`Order Flow WebSocket disconnected. Code: ${event.code}`)
          if (isMounted && event.code !== 1000) {
            setError('Order Flow connection closed')
          }
        }
      } catch (e) {
        console.error('Error creating Order Flow WebSocket:', e)
        setError('Failed to connect to Order Flow data stream')
        setIsLoading(false)
      }
    }

    connectWebSocket()

    return () => {
      isMounted = false
      if (wsRef.current) {
        wsRef.current.close(1000, 'Component unmounting')
        wsRef.current = null
      }
    }
  }, [accountId, symbol])

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || isLoading || error) return

    const ctx = canvas.getContext('2d')
    const dpr = window.devicePixelRatio || 1

    const drawDOM = (ctx, x, y, width, height) => {
      ctx.save()
      ctx.translate(x, y)

      ctx.fillStyle = currentTheme.textColor
      ctx.font = 'bold 14px Arial'
      ctx.fillText('Depth of Market', 10, 20)

      const { bids, asks } = orderFlowData.dom
      const midY = height / 2
      const rowHeight = 20
      const maxRows = Math.floor((height - 40) / (rowHeight * 2))

      ctx.font = '12px monospace'

      const displayBids = bids.slice(0, maxRows)
      displayBids.forEach((bid, i) => {
        const yPos = midY - (i + 1) * rowHeight
        
        ctx.fillStyle = currentTheme.bidColor + '33'
        const barWidth = (bid.volume / Math.max(...bids.map(b => b.volume), 1)) * (width - 20)
        ctx.fillRect(10, yPos - 15, barWidth, rowHeight - 2)

        ctx.fillStyle = currentTheme.bidColor
        ctx.fillText(bid.price.toFixed(5), 15, yPos)
        ctx.fillStyle = currentTheme.textColor
        ctx.fillText(bid.volume.toLocaleString(), width - 80, yPos)
      })

      const displayAsks = asks.slice(0, maxRows)
      displayAsks.forEach((ask, i) => {
        const yPos = midY + i * rowHeight + 20
        
        ctx.fillStyle = currentTheme.askColor + '33'
        const barWidth = (ask.volume / Math.max(...asks.map(a => a.volume), 1)) * (width - 20)
        ctx.fillRect(10, yPos - 15, barWidth, rowHeight - 2)

        ctx.fillStyle = currentTheme.askColor
        ctx.fillText(ask.price.toFixed(5), 15, yPos)
        ctx.fillStyle = currentTheme.textColor
        ctx.fillText(ask.volume.toLocaleString(), width - 80, yPos)
      })

      ctx.strokeStyle = currentTheme.gridColor
      ctx.lineWidth = 2
      ctx.beginPath()
      ctx.moveTo(0, midY)
      ctx.lineTo(width, midY)
      ctx.stroke()

      ctx.restore()
    }

    const drawFootprintChart = (ctx, x, y, width, height) => {
      ctx.save()
      ctx.translate(x, y)

      ctx.fillStyle = currentTheme.textColor
      ctx.font = 'bold 14px Arial'
      ctx.fillText('Footprint Chart', 10, 20)

      const { current_minute, historical_minutes } = orderFlowData.footprint
      
      // Include minutes even if price_levels is empty - we can still show the candle
      const allMinutes = [...(historical_minutes || []), current_minute].filter(m => 
        m && (m.open !== undefined || m.buy_volume > 0 || m.sell_volume > 0)
      )

      // Only log when data changes
      if (allMinutes.length > 0 && allMinutes.length % 5 === 0) {
        console.log('Footprint data:', { 
          historical_count: historical_minutes?.length || 0,
          allMinutes_count: allMinutes.length,
          latest_minute: allMinutes[allMinutes.length - 1]
        })
      }

      if (allMinutes.length === 0) {
        ctx.fillStyle = currentTheme.textColor
        ctx.font = '12px Arial'
        ctx.fillText('Accumulating tick data...', 10, height / 2)
        ctx.fillText(`Received ${historical_minutes?.length || 0} minutes`, 10, height / 2 + 20)
        ctx.restore()
        return
      }

      // Adjust candle width to show more candles (like professional footprint charts)
      const desiredCandles = Math.min(allMinutes.length, 40)  // Show up to 40 candles
      const candleWidth = Math.max(25, Math.min(60, (width - 100) / desiredCandles))  // Narrower candles
      const maxCandles = Math.floor((width - 100) / candleWidth)
      const visibleMinutes = allMinutes.slice(-maxCandles)

      // Find global price range across all visible candles
      let globalHigh = -Infinity
      let globalLow = Infinity
      visibleMinutes.forEach(minute => {
        const high = minute.high || minute.close || minute.open
        const low = minute.low || minute.close || minute.open
        if (high > globalHigh) globalHigh = high
        if (low < globalLow) globalLow = low
      })

      // Add minimal padding to price range
      let priceRange = globalHigh - globalLow
      if (priceRange === 0) {
        priceRange = globalHigh * 0.001 // 0.1% of price as minimum range
        globalHigh += priceRange / 2
        globalLow -= priceRange / 2
      } else {
        // Add 2% padding to top and bottom (less zoom)
        const padding = priceRange * 0.02
        globalHigh += padding
        globalLow -= padding
        priceRange = globalHigh - globalLow
      }

      const deltaBarHeight = 30
      const chartTop = deltaBarHeight + 15  // Make room for delta bar at top
      const chartHeight = height - 60
      const priceToY = (price) => chartTop + ((globalHigh - price) / priceRange) * chartHeight

      // Draw price axis on the right
      ctx.fillStyle = currentTheme.textColor
      ctx.font = '10px monospace'
      const numPriceLabels = 10
      for (let i = 0; i <= numPriceLabels; i++) {
        const price = globalLow + (priceRange * i / numPriceLabels)
        const yPos = priceToY(price)
        ctx.fillText(price.toFixed(2), width - 60, yPos + 4)
        ctx.strokeStyle = currentTheme.gridColor
        ctx.beginPath()
        ctx.moveTo(0, yPos)
        ctx.lineTo(width - 65, yPos)
        ctx.stroke()
      }

      // Calculate max delta for bar scaling
      const maxDelta = Math.max(...visibleMinutes.map(m => Math.abs((m.buy_volume || 0) - (m.sell_volume || 0))), 1)

      // Draw each candle with footprint data
      visibleMinutes.forEach((minute, i) => {
        const xPos = 10 + i * candleWidth
        const open = minute.open
        const high = minute.high
        const low = minute.low
        const close = minute.close
        const priceLevels = minute.price_levels || {}

        const openY = priceToY(open)
        const closeY = priceToY(close)
        const highY = priceToY(high)
        const lowY = priceToY(low)

        const isBullish = close >= open
        const bodyTop = Math.min(openY, closeY)
        const bodyBottom = Math.max(openY, closeY)
        const bodyHeight = Math.max(bodyBottom - bodyTop, 2)

        // Draw wick
        ctx.strokeStyle = isBullish ? currentTheme.buyColor : currentTheme.sellColor
        ctx.lineWidth = 1
        ctx.beginPath()
        ctx.moveTo(xPos + candleWidth / 2, highY)
        ctx.lineTo(xPos + candleWidth / 2, lowY)
        ctx.stroke()

        // Draw candle body outline
        ctx.strokeStyle = isBullish ? currentTheme.buyColor : currentTheme.sellColor
        ctx.fillStyle = currentTheme.background
        ctx.fillRect(xPos + 5, bodyTop, candleWidth - 10, bodyHeight)
        ctx.strokeRect(xPos + 5, bodyTop, candleWidth - 10, bodyHeight)

        // Draw bid/ask volume at each price level INSIDE the candle with imbalance highlighting
        ctx.font = '8px monospace'
        
        if (priceLevels && typeof priceLevels === 'object') {
          const sortedPrices = Object.keys(priceLevels).map(p => parseFloat(p)).sort((a, b) => b - a)
          
          sortedPrices.forEach((price, priceIdx) => {
            const level = priceLevels[price.toString()] || priceLevels[price]
            if (!level) return
            
            const bidVol = level.bid_vol || 0
            const askVol = level.ask_vol || 0
            
            if (bidVol === 0 && askVol === 0) return

            const priceY = priceToY(price)
            
            // Only draw if within candle body range
            if (priceY >= bodyTop && priceY <= bodyBottom) {
              const textY = priceY + 3
              
              // Detect imbalances (300%+ difference)
              const totalVol = bidVol + askVol
              const buyImbalance = askVol > 0 && bidVol > 0 && (askVol / bidVol) >= 3
              const sellImbalance = bidVol > 0 && askVol > 0 && (bidVol / askVol) >= 3
              
              // Draw imbalance highlight boxes
              if (buyImbalance) {
                ctx.fillStyle = 'rgba(38, 166, 154, 0.3)' // Green highlight
                ctx.fillRect(xPos + 5, priceY - 6, candleWidth - 10, 10)
              } else if (sellImbalance) {
                ctx.fillStyle = 'rgba(239, 83, 80, 0.3)' // Red highlight
                ctx.fillRect(xPos + 5, priceY - 6, candleWidth - 10, 10)
              }
              
              // Draw bid volume (left side, red)
              if (bidVol > 0) {
                ctx.fillStyle = currentTheme.sellColor
                ctx.fillText(bidVol.toString(), xPos + 8, textY)
              }
              
              // Draw separator line between bid/ask
              ctx.fillStyle = currentTheme.gridColor
              ctx.fillText('|', xPos + candleWidth / 2 - 2, textY)
              
              // Draw ask volume (right side, green)
              if (askVol > 0) {
                ctx.fillStyle = currentTheme.buyColor
                const askText = askVol.toString()
                const textWidth = ctx.measureText(askText).width
                ctx.fillText(askText, xPos + candleWidth - textWidth - 8, textY)
              }
            }
          })
        }
      })

      // Draw delta bar at top (moved from bottom to top for better visibility)
      const deltaBarTop = 5  // Positioned at the top instead of bottom

      // Draw delta bar at top (like professional footprint charts)
      visibleMinutes.forEach((minute, i) => {
        const xPos = 10 + i * candleWidth
        const buyVol = minute.buy_volume || 0
        const sellVol = minute.sell_volume || 0
        const delta = buyVol - sellVol

        // Calculate bar width based on delta magnitude
        const barWidth = Math.abs(delta) / maxDelta * (candleWidth - 10)
        const isDeltaPositive = delta > 0

        // Draw delta bar
        ctx.fillStyle = isDeltaPositive ? currentTheme.buyColor : currentTheme.sellColor
        if (barWidth > 0) {
          ctx.fillRect(xPos + 5, deltaBarTop, barWidth, deltaBarHeight - 5)
        }

        // Draw delta number
        ctx.fillStyle = currentTheme.textColor
        ctx.font = '9px monospace'
        const deltaText = delta > 0 ? `+${delta}` : delta.toString()
        const textWidth = ctx.measureText(deltaText).width
        ctx.fillText(deltaText, xPos + (candleWidth - textWidth) / 2, deltaBarTop + 15)
      })

      // Draw delta bar separator line
      ctx.strokeStyle = currentTheme.gridColor
      ctx.lineWidth = 1
      ctx.beginPath()
      ctx.moveTo(0, deltaBarTop + deltaBarHeight + 2)
      ctx.lineTo(width - 65, deltaBarTop + deltaBarHeight + 2)
      ctx.stroke()

      ctx.restore()
    }

    const drawOrderFlow = () => {
      const width = canvas.width / dpr
      const height = canvas.height / dpr

      ctx.fillStyle = currentTheme.background
      ctx.fillRect(0, 0, width, height)

      // Use full width for footprint chart (DOM not needed for MT5/cTrader)
      drawFootprintChart(ctx, 0, 0, width, height)
    }
    
    const resizeCanvas = () => {
      const rect = canvas.getBoundingClientRect()
      canvas.width = rect.width * dpr
      canvas.height = rect.height * dpr
      ctx.scale(dpr, dpr)
      canvas.style.width = rect.width + 'px'
      canvas.style.height = rect.height + 'px'
      drawOrderFlow()
    }

    resizeCanvas()
    window.addEventListener('resize', resizeCanvas)

    // Initial draw
    drawOrderFlow()

    // Only redraw when data changes, not on every frame (performance optimization)
    // The useEffect will re-run when orderFlowData changes

    return () => {
      window.removeEventListener('resize', resizeCanvas)
    }
  }, [orderFlowData, theme, isLoading, error])

  return (
    <div style={{ 
      width: '100%', 
      height: '100%',
      maxHeight: '100%',
      position: 'relative',
      backgroundColor: currentTheme.background,
      overflow: 'hidden'
    }}>
      <canvas
        ref={canvasRef}
        style={{
          width: '100%',
          height: '100%',
          display: isLoading || error ? 'none' : 'block'
        }}
      />
      {isLoading && (
        <div style={{
          position: 'absolute',
          top: '50%',
          left: '50%',
          transform: 'translate(-50%, -50%)'
        }}>
          <LoadingSpinner size="medium" message={`Loading Order Flow for ${symbol}...`} />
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

export default OrderFlowChart
