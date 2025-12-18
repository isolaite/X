/**
 * Global News Manager
 * Preloads news, persists across pages, and updates periodically
 */
import { api } from '../api'

const NEWS_STORAGE_KEY = 'xadxai_news_data'
const NEWS_TIMESTAMP_KEY = 'xadxai_news_timestamp'
const NEWS_REPLACE_INDEX_KEY = 'xadxai_news_replace_index'

// Fetch interval: 30 minutes
const FETCH_INTERVAL = 30 * 60 * 1000
// Replace interval: 5 minutes
const REPLACE_INTERVAL = 5 * 60 * 1000

let newsData = []
let replaceIndex = 0
let fetchInterval = null
let replaceInterval = null
let listeners = new Set()

/**
 * Load news from localStorage
 */
function loadStoredNews() {
  try {
    const stored = localStorage.getItem(NEWS_STORAGE_KEY)
    const storedTimestamp = localStorage.getItem(NEWS_TIMESTAMP_KEY)
    const storedIndex = localStorage.getItem(NEWS_REPLACE_INDEX_KEY)
    
    if (stored) {
      newsData = JSON.parse(stored)
      replaceIndex = storedIndex ? parseInt(storedIndex, 10) : 0
      
      // Always return stored news, even if old (we'll refresh in background)
      // This ensures news is always available
      return newsData
    }
  } catch (error) {
    console.error('Error loading stored news:', error)
  }
  return newsData
}

/**
 * Save news to localStorage
 */
function saveNews(data) {
  try {
    newsData = data
    localStorage.setItem(NEWS_STORAGE_KEY, JSON.stringify(data))
    localStorage.setItem(NEWS_TIMESTAMP_KEY, Date.now().toString())
    localStorage.setItem(NEWS_REPLACE_INDEX_KEY, replaceIndex.toString())
    notifyListeners()
  } catch (error) {
    console.error('Error saving news:', error)
  }
}

/**
 * Generate mock news (fallback)
 */
function generateMockNews(searchTerms, symbols) {
  const imageUrls = [
    'https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=400&h=300&fit=crop',
    'https://images.unsplash.com/photo-1590283603385-17ffb3a7f29f?w=400&h=300&fit=crop',
    'https://images.unsplash.com/photo-1579621970563-ebec7560ff3e?w=400&h=300&fit=crop',
    'https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=400&h=300&fit=crop',
    'https://images.unsplash.com/photo-1559526324-4b87b5e36e44?w=400&h=300&fit=crop',
    'https://images.unsplash.com/photo-1553729459-efe14ef6055d?w=400&h=300&fit=crop',
  ]

  const generateMockAISummary = (term) => {
    const summaries = [
      `📊 Trading Insight: ${term} shows bullish momentum with key resistance at recent highs. Consider long positions above support levels with stop-loss below 2% entry.`,
      `⚡ Market Alert: ${term} experiencing volatility spike. Short-term traders should watch for breakout above resistance or breakdown below support.`,
      `🎯 Key Levels: ${term} consolidating near critical support. Technical analysis indicates potential reversal pattern forming.`,
    ]
    return summaries[Math.floor(Math.random() * summaries.length)]
  }

  return searchTerms.flatMap((term, index) => {
    const symbol = symbols[index] || term
    return [
      {
        id: `${term}-${index}-1`,
        title: `${term} Market Update: Latest Price Movements and Analysis`,
        source: 'Financial Times',
        time: '2 hours ago',
        symbol: symbol,
        snippet: `Recent developments in ${term} trading show significant market activity.`,
        image: imageUrls[index % imageUrls.length],
        size: index % 3 === 0 ? 'large' : index % 3 === 1 ? 'medium' : 'small',
        aiSummary: generateMockAISummary(term),
        fullArticle: `Full article content for ${term} market update...`
      },
      {
        id: `${term}-${index}-2`,
        title: `Global Economic Factors Impacting ${term} Markets`,
        source: 'Bloomberg',
        time: '5 hours ago',
        symbol: symbol,
        snippet: `Economic indicators continue to influence ${term} price movements.`,
        image: imageUrls[(index + 1) % imageUrls.length],
        size: (index + 1) % 3 === 0 ? 'large' : (index + 1) % 3 === 1 ? 'medium' : 'small',
        aiSummary: generateMockAISummary(term),
        fullArticle: `Full article content for ${term} economic factors...`
      },
    ]
  }).slice(0, 12)
}

/**
 * Fetch news from backend
 */
async function fetchNewsFromBackend(tradingPairs) {
  try {
    const userGroqKey = localStorage.getItem('userGroqKey') || null
    const userGeminiKey = localStorage.getItem('userGeminiKey') || null
    
    const newsData = await api.fetchNews(tradingPairs, userGroqKey, userGeminiKey)
    
    return newsData.map((item, index) => ({
      id: item.id || `news-${index}`,
      title: item.title,
      url: item.url || item.article_url || '',
      source: item.source,
      time: item.time,
      symbol: item.symbol,
      snippet: item.snippet,
      image: item.image || 'https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=400&h=300&fit=crop',
      size: index % 3 === 0 ? 'large' : index % 3 === 1 ? 'medium' : 'small',
      aiSummary: item.aiSummary || item.ai_summary || '',
      fullArticle: item.fullText || item.full_text || item.fullArticle || item.snippet || ''
    }))
  } catch (error) {
    // Silently handle authentication errors (user not logged in yet)
    // Other errors are logged for debugging
    if (error.message && error.message.includes('Not authenticated')) {
      // User not logged in - this is expected, use mock news instead
      return null
    }
    console.error('Error fetching news from backend:', error)
    return null
  }
}

/**
 * Get trading pairs (from saved charts or defaults)
 */
function getTradingPairs() {
  try {
    const saved = localStorage.getItem('savedCharts')
    const savedCharts = saved ? JSON.parse(saved) : []
    return savedCharts.length > 0 ? savedCharts : ['EURUSD', 'GBPUSD', 'XAUUSD', 'BTCUSD', 'USDJPY']
  } catch {
    return ['EURUSD', 'GBPUSD', 'XAUUSD', 'BTCUSD', 'USDJPY']
  }
}

/**
 * Fetch fresh news (full refresh)
 */
async function fetchFreshNews() {
  try {
    // Don't pass trading pairs - let backend get from user's quotes in DB
    // This ensures news is always relevant to user's selected markets
    const backendNews = await fetchNewsFromBackend([])
    
    if (backendNews && backendNews.length > 0) {
      saveNews(backendNews)
      replaceIndex = 0 // Reset replace index on full refresh
      return backendNews
    }
  } catch (error) {
    // Silently handle authentication errors (user not logged in yet)
    if (!error.message || !error.message.includes('Not authenticated')) {
      console.error('Error fetching news from backend, using fallback:', error)
    }
  }
  
  // Always fallback to mock news if backend fails or returns empty
  const fallbackPairs = getTradingPairs()
  const searchTerms = fallbackPairs.map(symbol => {
    if (symbol.includes('USD')) {
      const base = symbol.replace('USD', '')
      return base === 'XAU' ? 'Gold' : base === 'XAG' ? 'Silver' : base === 'BTC' ? 'Bitcoin' : base
    }
    return symbol
  }).filter(Boolean)
  
  const mockNews = generateMockNews(searchTerms, fallbackPairs)
  saveNews(mockNews)
  replaceIndex = 0
  return mockNews
}

/**
 * Replace a single article (rotating from bottom to top)
 */
async function replaceSingleArticle() {
  if (newsData.length === 0) {
    // No news to replace, fetch fresh
    await fetchFreshNews()
    return
  }
  
  try {
    // Fetch one new article (backend will use user's quotes from DB)
    const newArticle = await fetchNewsFromBackend([])
    
    if (newArticle && newArticle.length > 0) {
      // Replace article at current index (from bottom)
      const indexToReplace = newsData.length - 1 - replaceIndex
      
      // Update the article
      newsData[indexToReplace] = {
        ...newArticle[0],
        size: newsData[indexToReplace]?.size || 'medium' // Preserve size
      }
      
      // Move to next index (cycling)
      replaceIndex = (replaceIndex + 1) % newsData.length
      
      saveNews(newsData)
      console.log(`Replaced article at index ${indexToReplace}`)
    }
  } catch (error) {
    console.error('Error replacing article, keeping existing news:', error)
    // Don't fail - keep existing news
  }
}

/**
 * Notify all listeners of news updates
 */
function notifyListeners() {
  listeners.forEach(listener => {
    try {
      listener([...newsData])
    } catch (error) {
      console.error('Error notifying listener:', error)
    }
  })
}

/**
 * Initialize news manager
 */
export function initNewsManager() {
  // Load stored news immediately
  const stored = loadStoredNews()
  if (stored.length > 0) {
    newsData = stored
    notifyListeners()
  }
  
  // Always fetch fresh news on init (even if we have stored news, update it)
  // This ensures news is always current
  fetchFreshNews().catch((error) => {
    console.error('Error fetching fresh news on init:', error)
    // If fetch fails and we have no stored news, generate mock news
    if (newsData.length === 0) {
      const fallbackPairs = getTradingPairs()
      const searchTerms = fallbackPairs.map(symbol => {
        if (symbol.includes('USD')) {
          const base = symbol.replace('USD', '')
          return base === 'XAU' ? 'Gold' : base === 'XAG' ? 'Silver' : base === 'BTC' ? 'Bitcoin' : base
        }
        return symbol
      }).filter(Boolean)
      const mockNews = generateMockNews(searchTerms, fallbackPairs)
      saveNews(mockNews)
      notifyListeners()
    }
  })
  
  // Set up periodic fetching (every 30 minutes)
  if (fetchInterval) clearInterval(fetchInterval)
  fetchInterval = setInterval(() => {
    console.log('Fetching fresh news (30 min interval)')
    fetchFreshNews().catch(console.error)
  }, FETCH_INTERVAL)
  
  // Set up periodic replacement (every 5 minutes)
  if (replaceInterval) clearInterval(replaceInterval)
  replaceInterval = setInterval(() => {
    console.log('Replacing single article (5 min interval)')
    replaceSingleArticle().catch(console.error)
  }, REPLACE_INTERVAL)
  
  console.log('News manager initialized')
}

/**
 * Cleanup intervals
 */
export function cleanupNewsManager() {
  if (fetchInterval) {
    clearInterval(fetchInterval)
    fetchInterval = null
  }
  if (replaceInterval) {
    clearInterval(replaceInterval)
    replaceInterval = null
  }
}

/**
 * Subscribe to news updates
 */
export function subscribeToNews(listener) {
  listeners.add(listener)
  // Immediately call with current news
  if (newsData.length > 0) {
    listener([...newsData])
  } else {
    // If no news, generate mock news immediately
    const fallbackPairs = getTradingPairs()
    const searchTerms = fallbackPairs.map(symbol => {
      if (symbol.includes('USD')) {
        const base = symbol.replace('USD', '')
        return base === 'XAU' ? 'Gold' : base === 'XAG' ? 'Silver' : base === 'BTC' ? 'Bitcoin' : base
      }
      return symbol
    }).filter(Boolean)
    const mockNews = generateMockNews(searchTerms, fallbackPairs)
    saveNews(mockNews)
    listener([...mockNews])
  }
  // Return unsubscribe function
  return () => {
    listeners.delete(listener)
  }
}

/**
 * Get current news (synchronous)
 */
export function getCurrentNews() {
  return [...newsData]
}

/**
 * Force refresh news
 */
export async function refreshNews() {
  return await fetchFreshNews()
}

