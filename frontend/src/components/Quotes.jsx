import React, { useState, useEffect } from 'react'
import { api } from '../api'

const TRADING_PAIRS = [
  // Major Forex Pairs
  { category: 'Major Forex', pairs: ['EURUSD', 'GBPUSD', 'USDJPY', 'USDCHF', 'AUDUSD', 'USDCAD', 'NZDUSD'] },
  // Minor Forex Pairs
  { category: 'Minor Forex', pairs: ['EURGBP', 'EURJPY', 'GBPJPY', 'AUDNZD', 'AUDCAD', 'CADCHF', 'EURAUD'] },
  // Exotic Forex Pairs
  { category: 'Exotic Forex', pairs: ['USDZAR', 'USDMXN', 'USDTRY', 'USDSEK', 'USDNOK', 'USDDKK'] },
  // Commodities
  { category: 'Commodities', pairs: ['XAUUSD', 'XAGUSD', 'XPDUSD', 'XPTUSD', 'OILUSD', 'NGASUSD'] },
  // Indices
  { category: 'Indices', pairs: ['US30', 'US500', 'NAS100', 'UK100', 'GER30', 'FRA40', 'JPN225'] },
  // Cryptocurrencies
  { category: 'Crypto', pairs: ['BTCUSD', 'ETHUSD', 'LTCUSD', 'XRPUSD', 'BCHUSD', 'ADAUSD'] },
]

function Quotes({ onAddChart }) {
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedCategory, setSelectedCategory] = useState(null)
  // Initialize from localStorage cache first for instant display
  const [savedCharts, setSavedCharts] = useState(() => {
    try {
      const cached = localStorage.getItem('savedCharts')
      if (cached) {
        const parsed = JSON.parse(cached)
        console.log('Quotes: Initialized from cache:', parsed.length, 'pairs')
        return parsed
      }
    } catch (e) {
      console.error('Error reading cached quotes:', e)
    }
    return []
  })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const loadQuotes = async (isRetry = false) => {
    setLoading(true)
    setError(null)

    try {
      // Add a small delay to ensure authentication is fully set up
      if (!isRetry) {
        await new Promise(resolve => setTimeout(resolve, 100))
      }

      const quotes = await api.getUserQuotes()
      console.log('Quotes loaded from API:', quotes.length, 'pairs')
      
      // Only update if we got quotes or if the API explicitly returned an empty array
      // This ensures we don't overwrite cached quotes with empty data
      if (Array.isArray(quotes)) {
        setSavedCharts(quotes)
        // Update localStorage cache
        localStorage.setItem('savedCharts', JSON.stringify(quotes))
        // Store timestamp for cache validation
        localStorage.setItem('savedCharts_timestamp', Date.now().toString())
        window.dispatchEvent(new Event('savedChartsUpdated'))
        console.log('Quotes cached successfully')
      } else {
        console.warn('API returned invalid quotes format:', quotes)
        // Keep existing cached quotes if API returns invalid data
        const cached = localStorage.getItem('savedCharts')
        if (cached) {
          const parsed = JSON.parse(cached)
          setSavedCharts(parsed)
          console.log('Kept cached quotes due to invalid API response')
        }
      }
    } catch (error) {
      console.error('Error loading user quotes:', error)
      
      // Try to reload after a delay in case it was a timing issue
      if (!isRetry) {
        setTimeout(() => loadQuotes(true), 1000)
        // Don't set error on first retry - show loading state
        return
      } else {
        // On retry failure, use cached data if available
        const saved = localStorage.getItem('savedCharts')
        if (saved) {
          try {
            const parsed = JSON.parse(saved)
            console.log('Using localStorage fallback:', parsed.length, 'pairs')
            setSavedCharts(parsed)
            setError('Using cached quotes (API unavailable)')
          } catch (parseError) {
            console.error('Error parsing localStorage:', parseError)
            setError('Unable to load quotes. Please refresh the page.')
          }
        } else {
          setError('Unable to load quotes. Please check your connection.')
        }
      }
    } finally {
      setLoading(false)
    }
  }

  // Load user quotes from database on mount
  useEffect(() => {
    loadQuotes()
  }, [])

  // Refresh quotes when window regains focus (user might have changed quotes in another tab)
  useEffect(() => {
    const handleFocus = () => {
      // Only refresh if cache is older than 30 seconds
      const cacheTimestamp = localStorage.getItem('savedCharts_timestamp')
      if (cacheTimestamp) {
        const age = Date.now() - parseInt(cacheTimestamp, 10)
        if (age > 30000) { // 30 seconds
          console.log('Quotes cache is stale, refreshing...')
          loadQuotes()
        }
      } else {
        // No timestamp means cache might be from old version, refresh anyway
        loadQuotes()
      }
    }

    window.addEventListener('focus', handleFocus)
    return () => window.removeEventListener('focus', handleFocus)
  }, [])

  // Listen for updates from other components
  useEffect(() => {
    const handleStorageChange = () => {
      const saved = localStorage.getItem('savedCharts')
      if (saved) {
        const parsed = JSON.parse(saved)
        setSavedCharts(parsed)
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

  const allPairs = TRADING_PAIRS.flatMap(cat => cat.pairs)
  const filteredPairs = allPairs.filter(pair => 
    pair.toLowerCase().includes(searchTerm.toLowerCase())
  )

  const isChartSaved = (symbol) => {
    return savedCharts.includes(symbol)
  }

  const handleAddChart = async (symbol, e) => {
    e.stopPropagation()
    if (!isChartSaved(symbol)) {
      try {
        const result = await api.addUserQuote(symbol)
        console.log('Quote added successfully:', result)
        // Update state with the new quote
        const updated = [...savedCharts, symbol]
        setSavedCharts(updated)
        // Update localStorage cache
        localStorage.setItem('savedCharts', JSON.stringify(updated))
        localStorage.setItem('savedCharts_timestamp', Date.now().toString())
        window.dispatchEvent(new Event('savedChartsUpdated'))
        console.log('Quote cached after adding:', symbol)
      } catch (error) {
        console.error('Error adding quote:', error)
        // Show error to user
        alert(`Failed to add ${symbol} to your quotes. Please try again. Error: ${error.message || error}`)
        // Don't update UI on error - let user retry
      }
    }
  }

  const handleRemoveChart = async (symbol, e) => {
    e.stopPropagation()
    try {
      await api.removeUserQuote(symbol)
      const updated = savedCharts.filter(s => s !== symbol)
      setSavedCharts(updated)
      // Update localStorage cache
      localStorage.setItem('savedCharts', JSON.stringify(updated))
      localStorage.setItem('savedCharts_timestamp', Date.now().toString())
      window.dispatchEvent(new Event('savedChartsUpdated'))
      console.log('Quote cached after removing:', symbol)
    } catch (error) {
      console.error('Error removing quote:', error)
      // Still update UI on error (optimistic update)
      const updated = savedCharts.filter(s => s !== symbol)
      setSavedCharts(updated)
      localStorage.setItem('savedCharts', JSON.stringify(updated))
      localStorage.setItem('savedCharts_timestamp', Date.now().toString())
    }
  }

  const handlePairClick = (symbol) => {
    // Only add to charts if clicking the pair itself (not the add/remove buttons)
    // This functionality can be removed if you only want add/remove via buttons
  }

  return (
    <div className="quotes-page">
      <div className="quotes-header">
        <h2>Market Quotes</h2>
        {error && (
          <div className="quotes-error">
            <span className="quotes-error-text">{error}</span>
            <button
              className="quotes-refresh-btn"
              onClick={() => loadQuotes()}
              disabled={loading}
            >
              {loading ? 'Loading...' : 'Retry'}
            </button>
          </div>
        )}
        <div className="quotes-search">
          <label htmlFor="quotes-search-input" className="quotes-search-label">Search trading pairs:</label>
          <input
            id="quotes-search-input"
            name="quotesSearch"
            type="text"
            placeholder="Search trading pairs..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="quotes-search-input"
            autoComplete="on"
          />
        </div>
      </div>

      <div className="quotes-content">
        {TRADING_PAIRS.map((category) => {
          const categoryPairs = selectedCategory === category.category || !selectedCategory
            ? category.pairs.filter(pair => 
                pair.toLowerCase().includes(searchTerm.toLowerCase())
              )
            : []

          if (categoryPairs.length === 0 && selectedCategory === category.category) return null

          return (
            <div key={category.category} className="quotes-category">
              <div 
                className="quotes-category-header"
                onClick={() => setSelectedCategory(
                  selectedCategory === category.category ? null : category.category
                )}
              >
                <span className="quotes-category-title">{category.category}</span>
                <i className={`fa-solid fa-chevron-${selectedCategory === category.category ? 'down' : 'right'}`}></i>
              </div>
              {categoryPairs.length > 0 && (
                <div className="quotes-pairs-grid">
                  {categoryPairs.map((pair) => {
                    const isSaved = isChartSaved(pair)
                    return (
                      <div
                        key={pair}
                        className={`quotes-pair-item ${isSaved ? 'saved' : ''}`}
                        onClick={() => handlePairClick(pair)}
                      >
                        <span className="quotes-pair-symbol">{pair}</span>
                        <div className="quotes-pair-actions">
                          {isSaved ? (
                            <>
                              <i className="fa-solid fa-check quotes-pair-check"></i>
                              <i 
                                className="fa-solid fa-times quotes-pair-remove"
                                onClick={(e) => handleRemoveChart(pair, e)}
                              ></i>
                            </>
                          ) : (
                            <i 
                              className="fa-solid fa-plus quotes-pair-add"
                              onClick={(e) => handleAddChart(pair, e)}
                            ></i>
                          )}
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          )
        })}

        {filteredPairs.length === 0 && searchTerm && (
          <div className="quotes-no-results">
            <p>No trading pairs found matching "{searchTerm}"</p>
          </div>
        )}
      </div>
    </div>
  )
}

export default Quotes

