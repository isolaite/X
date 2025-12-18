/**
 * Public Market Data API
 * Endpoints that provide real market data without authentication
 */

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8081";


export const publicMarketAPI = {
  /**
   * Get real-time tick data for a symbol
   * No authentication required - always shows real market data
   */
  getPublicMarketTick: async (symbol) => {
    try {
      const response = await fetch(`${API_URL}/api/public/market-data/${encodeURIComponent(symbol)}/tick`)
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }
      const data = await response.json()
      return data
    } catch (error) {
      console.error(`Error fetching public tick for ${symbol}:`, error)
      throw error
    }
  },

  /**
   * Get historical candle data for a symbol
   * No authentication required - always shows real market data
   */
  getPublicMarketData: async (symbol, timeframe = "M1", count = 200) => {
    try {
      const params = new URLSearchParams({
        timeframe,
        count: count.toString()
      })
      const response = await fetch(`${API_URL}/api/public/market-data/${encodeURIComponent(symbol)}/candles?${params}`)
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }
      const data = await response.json()
      return data
    } catch (error) {
      console.error(`Error fetching public candles for ${symbol}:`, error)
      throw error
    }
  },

  /**
   * Get list of available symbols for public market data
   */
  getAvailableSymbols: async () => {
    try {
      const response = await fetch(`${API_URL}/api/public/market-data/symbols`)
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }
      const data = await response.json()
      return data
    } catch (error) {
      console.error('Error fetching available symbols:', error)
      throw error
    }
  },

  /**
   * Get status of public market data service
   */
  getMarketDataStatus: async () => {
    try {
      const response = await fetch(`${API_URL}/api/public/market-data/status`)
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }
      const data = await response.json()
      return data
    } catch (error) {
      console.error('Error fetching market data status:', error)
      throw error
    }
  },

  /**
   * Get real-time price for multiple symbols (batch request)
   */
  getMultipleTicks: async (symbols) => {
    try {
      const promises = symbols.map(symbol => 
        publicMarketAPI.getPublicMarketTick(symbol).catch(error => ({
          symbol,
          error: error.message,
          fallback: true
        }))
      )
      
      const results = await Promise.all(promises)
      return results
    } catch (error) {
      console.error('Error fetching multiple ticks:', error)
      throw error
    }
  }
}

// Instructions to integrate:
// Add these methods to your existing api.js file:

/*
// Add to existing api.js file:

// Public Market Data (no authentication required)
getPublicMarketTick: async (symbol) => {
  try {
    const response = await fetch(`${API_URL}/api/public/market-data/${encodeURIComponent(symbol)}/tick`)
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }
    return await response.json()
  } catch (error) {
    console.error(`Error fetching public tick for ${symbol}:`, error)
    throw error
  }
},

getPublicMarketData: async (symbol, timeframe = "M1", count = 200) => {
  try {
    const params = new URLSearchParams({
      timeframe,
      count: count.toString()
    })
    const response = await fetch(`${API_URL}/api/public/market-data/${encodeURIComponent(symbol)}/candles?${params}`)
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }
    return await response.json()
  } catch (error) {
    console.error(`Error fetching public candles for ${symbol}:`, error)
    throw error
  }
},

getAvailableSymbols: async () => {
  try {
    const response = await fetch(`${API_URL}/api/public/market-data/symbols`)
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }
    return await response.json()
  } catch (error) {
    console.error('Error fetching available symbols:', error)
    throw error
  }
},

getMarketDataStatus: async () => {
  try {
    const response = await fetch(`${API_URL}/api/public/market-data/status`)
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }
    return await response.json()
  } catch (error) {
    console.error('Error fetching market data status:', error)
    throw error
  }
},
*/