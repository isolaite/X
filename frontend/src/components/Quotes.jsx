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
  const [savedCharts, setSavedCharts] = useState([])
  const [loading, setLoading] = useState(true)

  // Load user quotes from database on mount
  useEffect(() => {
    const loadQuotes = async () => {
      try {
        const quotes = await api.getUserQuotes()
        setSavedCharts(quotes)
        // Also update localStorage for backward compatibility
        localStorage.setItem('savedCharts', JSON.stringify(quotes))
        window.dispatchEvent(new Event('savedChartsUpdated'))
      } catch (error) {
        console.error('Error loading user quotes:', error)
        // Fallback to localStorage if API fails
        const saved = localStorage.getItem('savedCharts')
        if (saved) {
          setSavedCharts(JSON.parse(saved))
        }
      } finally {
        setLoading(false)
      }
    }
    loadQuotes()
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
        // Update localStorage for backward compatibility
        localStorage.setItem('savedCharts', JSON.stringify(updated))
        window.dispatchEvent(new Event('savedChartsUpdated'))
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
      // Update localStorage for backward compatibility
      localStorage.setItem('savedCharts', JSON.stringify(updated))
      window.dispatchEvent(new Event('savedChartsUpdated'))
    } catch (error) {
      console.error('Error removing quote:', error)
      // Still update UI on error (optimistic update)
      const updated = savedCharts.filter(s => s !== symbol)
      setSavedCharts(updated)
      localStorage.setItem('savedCharts', JSON.stringify(updated))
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
        <div className="quotes-search">
          <input
            type="text"
            placeholder="Search trading pairs..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="quotes-search-input"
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

