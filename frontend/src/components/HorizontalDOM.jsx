import React, { useEffect, useState, useRef } from 'react'
import './HorizontalDOM.css'


function HorizontalDOM({ accountId, symbol = 'XAUUSD', theme = 'dark', compact = false }) {
  const wsRef = useRef(null)
  const [domData, setDomData] = useState({
    bestBid: 0,
    bestAsk: 0,
    bestBidVolume: 0,
    bestAskVolume: 0,
    bidDepth: 0,
    askDepth: 0
  })
  const [isConnected, setIsConnected] = useState(false)
  const [orderBookError, setOrderBookError] = useState("")

  useEffect(() => {
    if (!accountId) return

    let isMounted = true

    const connectWebSocket = () => {
      const wsUrl = `ws://localhost:8081/api/ws/${accountId}/order_flow?symbol=${symbol}`
      console.log('Connecting to DOM WebSocket:', wsUrl)

      const ws = new WebSocket(wsUrl)
      wsRef.current = ws

      ws.onopen = () => {
        if (!isMounted) return
        console.log('DOM WebSocket connected')
        setIsConnected(true)
      }

      ws.onmessage = (event) => {
        if (!isMounted) return

        try {
          const data = JSON.parse(event.data)
          

          if (data.error) {
            console.error('DOM WebSocket error:', data.error)
            setOrderBookError(data.error)
            setDomData({
              bestBid: 0,
              bestAsk: 0,
              bestBidVolume: 0,
              bestAskVolume: 0,
              bidDepth: 0,
              askDepth: 0
            })
            return
          }
          setOrderBookError("")

          const dom = data.dom || { bids: [], asks: [] }
          
          console.log('DOM data received:', {
            bidsCount: dom.bids?.length || 0,
            asksCount: dom.asks?.length || 0,
            sampleBid: dom.bids?.[0],
            sampleAsk: dom.asks?.[0]
          })
          
          // Extract best bid/ask (top of book)
          const bestBid = dom.bids[0]?.price || 0
          const bestAsk = dom.asks[0]?.price || 0
          const bestBidVolume = dom.bids[0]?.volume || 0
          const bestAskVolume = dom.asks[0]?.volume || 0
          
          // Calculate depth (sum of next 5-10 levels)
          const bidDepth = dom.bids.slice(1, 11).reduce((sum, level) => sum + (level.volume || 0), 0)
          const askDepth = dom.asks.slice(1, 11).reduce((sum, level) => sum + (level.volume || 0), 0)
          
          setDomData({
            bestBid,
            bestAsk,
            bestBidVolume: Math.round(bestBidVolume),
            bestAskVolume: Math.round(bestAskVolume),
            bidDepth: Math.round(bidDepth),
            askDepth: Math.round(askDepth)
          })
        } catch (e) {
          console.error('Error processing DOM message:', e)
        }
      }

      ws.onerror = (error) => {
        console.error('DOM WebSocket error:', error)
        setIsConnected(false)
        setOrderBookError("WebSocket connection error. Please check backend and broker support.")
      }

      ws.onclose = () => {
        if (!isMounted) return
        console.log('DOM WebSocket disconnected')
        setIsConnected(false)
        
        // Reconnect after 3 seconds
        setTimeout(() => {
          if (isMounted) connectWebSocket()
        }, 3000)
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

  // Calculate bar widths (percentage based on total depth)
  const totalDepth = domData.bidDepth + domData.askDepth
  const bidDepthPercent = totalDepth > 0 ? (domData.bidDepth / totalDepth) * 100 : 50
  const askDepthPercent = totalDepth > 0 ? (domData.askDepth / totalDepth) * 100 : 50

  return (
    <div className={`horizontal-dom ${theme} ${compact ? 'compact' : ''}`}>
      {/* Left: SELL + SUPPLY */}
      <div className="dom-section sell-section">
        <div className="dom-label">SELL</div>
        <div className="dom-content">
          <div className="dom-text">SUPPLY</div>
          <div className="dom-value">{domData.askDepth}</div>
        </div>
      </div>

      {/* Center: DEMAND + DEMAND */}
      <div className="dom-section demand-section">
        <div className="dom-content">
          <div className="dom-text">DEMAND</div>
          <div className="dom-value">{domData.bestBidVolume}</div>
        </div>
        <div className="dom-content">
          <div className="dom-text">DEMAND</div>
          <div className="dom-value">{domData.bestAskVolume}</div>
        </div>
      </div>

      {/* Right: SUPPLY + BUY */}
      <div className="dom-section buy-section">
        <div className="dom-content">
          <div className="dom-value">{domData.bidDepth}</div>
          <div className="dom-text">SUPPLY</div>
        </div>
        <div className="dom-label">BUY</div>
      </div>

      {/* Connection Status Indicator */}
      {orderBookError ? (
        <div className="dom-status-indicator dom-error-message" style={{ color: 'red', fontWeight: 600, padding: '12px' }}>
          {orderBookError}
        </div>
      ) : !isConnected && (
        <div className="dom-status-indicator">
          <i className="fa-solid fa-circle-notch fa-spin"></i>
        </div>
      )}
    </div>
  )
}

export default HorizontalDOM
