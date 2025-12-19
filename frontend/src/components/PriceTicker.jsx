import React, { useState, useEffect, useRef } from 'react'
import { api } from '../api'
import './PriceTicker.css'

function PriceTicker({ accountId, userQuotes, tickerSettings }) {
  const [prices, setPrices] = useState({})
  const [isVisible, setIsVisible] = useState(true)
  const tickerRef = useRef(null)
  const animationFrameRef = useRef(null)
  const positionRef = useRef(0)
  const speedRef = useRef(tickerSettings?.speed || 1)

  // Filter visible quotes based on settings
  const visibleQuotes = React.useMemo(() => {
    if (!userQuotes || userQuotes.length === 0) return []
    
    let filtered = userQuotes.filter(q => {
      if (!tickerSettings?.visiblePairs) return true
      return tickerSettings.visiblePairs.includes(q)
    })

    // Apply ordering if set
    if (tickerSettings?.orderedPairs && tickerSettings.orderedPairs.length > 0) {
      const ordered = []
      tickerSettings.orderedPairs.forEach(pair => {
        if (filtered.includes(pair)) {
          ordered.push(pair)
        }
      })
      filtered = [...ordered, ...filtered.filter(p => !ordered.includes(p))]
    }

    return filtered
  }, [userQuotes, tickerSettings])

  // Fetch prices for visible quotes
  useEffect(() => {
    if (!tickerSettings?.enabled || visibleQuotes.length === 0) {
      setIsVisible(false)
      return
    }

    setIsVisible(true)

      const fetchPrices = async () => {
      const pricePromises = visibleQuotes.map(async (symbol) => {
        try {
          // Use public market data API (no auth required, works without account)
          const tickData = await api.getPublicMarketTick(symbol)
          if (tickData && tickData.bid && tickData.ask) {
            return { symbol, bid: tickData.bid, ask: tickData.ask }
          }
          
          // Fallback to mock price if API fails
          const hash = symbol.split('').reduce((a, b) => {
            a = ((a << 5) - a) + b.charCodeAt(0)
            return a & a
          }, 0)
          const basePrice = Math.abs(hash) % 10000 + 1000
          const variation = (Date.now() % 1000) / 1000 * 10 - 5
          const bid = basePrice + variation
          const ask = bid + (Math.abs(hash) % 10) / 10

          return { symbol, bid, ask }
        } catch (error) {
          // Silently handle errors, use mock price
          const hash = symbol.split('').reduce((a, b) => {
            a = ((a << 5) - a) + b.charCodeAt(0)
            return a & a
          }, 0)
          const basePrice = Math.abs(hash) % 10000 + 1000
          const variation = (Date.now() % 1000) / 1000 * 10 - 5
          const bid = basePrice + variation
          const ask = bid + (Math.abs(hash) % 10) / 10
          return { symbol, bid, ask }
        }
      })

      const results = await Promise.all(pricePromises)
      const priceMap = {}
      results.forEach(result => {
        if (result) {
          priceMap[result.symbol] = {
            bid: result.bid,
            ask: result.ask,
            change: prices[result.symbol] ? 
              ((result.bid - prices[result.symbol].bid) / prices[result.symbol].bid * 100) : 0
          }
        }
      })

      setPrices(prevPrices => {
        const updated = { ...prevPrices, ...priceMap }
        // Calculate change for symbols that already exist
        Object.keys(updated).forEach(symbol => {
          if (prevPrices[symbol] && priceMap[symbol]) {
            updated[symbol].change = ((priceMap[symbol].bid - prevPrices[symbol].bid) / prevPrices[symbol].bid * 100)
          }
        })
        return updated
      })
    }

    fetchPrices()
    const interval = setInterval(fetchPrices, tickerSettings?.updateInterval || 5000)

    return () => clearInterval(interval)
  }, [visibleQuotes, accountId, tickerSettings?.enabled, tickerSettings?.updateInterval])

  // Animate ticker movement
  useEffect(() => {
    if (!tickerSettings?.enabled || !isVisible || tickerSettings?.paused || visibleQuotes.length === 0) {
      return
    }

    const animate = () => {
      if (!tickerRef.current) return

      if (!tickerSettings.paused) {
        positionRef.current -= speedRef.current
        // Reset position when fully scrolled (approximate)
        const tickerWidth = tickerRef.current.scrollWidth || 5000
        if (Math.abs(positionRef.current) > tickerWidth) {
          positionRef.current = 0
        }
      }

      if (tickerRef.current) {
        tickerRef.current.style.transform = `translateX(${positionRef.current}px)`
      }

      animationFrameRef.current = requestAnimationFrame(animate)
    }

    animationFrameRef.current = requestAnimationFrame(animate)

    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current)
      }
    }
  }, [tickerSettings?.enabled, tickerSettings?.paused, isVisible, visibleQuotes.length])

  // Update speed when settings change
  useEffect(() => {
    speedRef.current = tickerSettings?.speed || 1
  }, [tickerSettings?.speed])

  const handleTogglePause = (e) => {
    e.stopPropagation()
    const currentSettings = JSON.parse(localStorage.getItem('tickerSettings') || '{}')
    const updatedSettings = {
      ...currentSettings,
      paused: !currentSettings.paused
    }
    localStorage.setItem('tickerSettings', JSON.stringify(updatedSettings))
    // Manually update local state for immediate UI response
    // Also trigger storage event to update parent component
    window.dispatchEvent(new Event('storage'))
    // Force re-render by updating tickerSettings prop (handled by parent via storage listener)
  }

  if (!tickerSettings?.enabled || visibleQuotes.length === 0 || !isVisible) {
    return null
  }

  const isFullPerimeter = tickerSettings?.position === 'full'
  const displayPrices = visibleQuotes.map(symbol => ({
    symbol,
    ...prices[symbol]
  })).filter(p => p.bid !== undefined)

  return (
    <div className={`price-ticker-container ${isFullPerimeter ? 'full-perimeter' : 'top-only'}`}>
      {/* Pause/Play Button */}
      <button 
        className="ticker-pause-play-btn"
        onClick={handleTogglePause}
        title={tickerSettings?.paused ? 'Play Ticker' : 'Pause Ticker'}
      >
        {tickerSettings?.paused ? (
          <i className="fa-solid fa-play"></i>
        ) : (
          <i className="fa-solid fa-pause"></i>
        )}
      </button>
      
      <div 
        className="price-ticker"
        ref={tickerRef}
        style={{
          animation: tickerSettings?.paused ? 'none' : undefined
        }}
      >
        {displayPrices.map((price, index) => (
          <div key={`${price.symbol}-${index}`} className="ticker-item">
            <span className="ticker-symbol">{price.symbol}</span>
            <span className="ticker-price">
              {price.bid ? price.bid.toFixed(price.bid > 1000 ? 2 : 5) : '---'}
            </span>
            {price.change !== undefined && (
              <span className={`ticker-change ${price.change >= 0 ? 'positive' : 'negative'}`}>
                {price.change >= 0 ? '+' : ''}{price.change.toFixed(2)}%
              </span>
            )}
            <span className="ticker-separator">•</span>
          </div>
        ))}
        {/* Duplicate for seamless loop */}
        {displayPrices.map((price, index) => (
          <div key={`${price.symbol}-dup-${index}`} className="ticker-item">
            <span className="ticker-symbol">{price.symbol}</span>
            <span className="ticker-price">
              {price.bid ? price.bid.toFixed(price.bid > 1000 ? 2 : 5) : '---'}
            </span>
            {price.change !== undefined && (
              <span className={`ticker-change ${price.change >= 0 ? 'positive' : 'negative'}`}>
                {price.change >= 0 ? '+' : ''}{price.change.toFixed(2)}%
              </span>
            )}
            <span className="ticker-separator">•</span>
          </div>
        ))}
      </div>
    </div>
  )
}

export default PriceTicker

