import React, { useState, useEffect } from 'react'
import { api } from '../api'
import { subscribeToNews, getCurrentNews, refreshNews } from '../services/newsManager'

// Helper function to format time ago
const formatTimeAgo = (dateString) => {
  const date = new Date(dateString)
  const now = new Date()
  const diffMs = now - date
  const diffMins = Math.floor(diffMs / 60000)
  const diffHours = Math.floor(diffMs / 3600000)
  const diffDays = Math.floor(diffMs / 86400000)
  
  if (diffMins < 60) return `${diffMins} minutes ago`
  if (diffHours < 24) return `${diffHours} hours ago`
  return `${diffDays} days ago`
}

// Generate mock AI summary
const generateMockAISummary = (term, title) => {
  const summaries = [
    `📊 Trading Insight: ${term} shows bullish momentum with key resistance at recent highs. Consider long positions above support levels with stop-loss below 2% entry. Volume indicators suggest strong institutional interest.`,
    `⚡ Market Alert: ${term} experiencing volatility spike. Short-term traders should watch for breakout above $1.0950 (resistance) or breakdown below $1.0880 (support). Risk-reward ratio favors long positions on pullbacks.`,
    `🎯 Key Levels: ${term} consolidating near critical support. Technical analysis indicates potential reversal pattern forming. Entry: $148.20-148.30, Target: $148.80, Stop: $148.00. Monitor for confirmation.`,
    `💡 Trading Opportunity: ${term} showing strong upward trend. Current price action suggests continuation pattern. Recommended: Buy on dips to $1.2680 with target at $1.2750. Risk management essential.`,
    `📈 Market Analysis: ${term} breaking key resistance levels. Momentum indicators align for potential upward move. Consider position sizing: 2-3% risk per trade. Watch for volume confirmation.`,
    `🔍 Technical View: ${term} forming bullish flag pattern. Entry zone: $0.6730-0.6740. Target: $0.6780. Stop-loss: $0.6710. Pattern completion expected within 24-48 hours.`
  ]
  return summaries[Math.floor(Math.random() * summaries.length)]
}

// Generate full article content
const generateFullArticle = (term, title, source) => {
  return `The ${term} market has been experiencing significant activity in recent trading sessions. Market analysts have been closely monitoring price movements and key technical levels that could impact trading decisions.

**Market Overview**
Recent developments in ${term} trading show substantial market activity with increased volatility compared to previous sessions. Trading volume has been above average, indicating strong institutional and retail participation.

**Technical Analysis**
Technical analysts have identified several key support and resistance levels that traders should monitor:
- Primary Support: Current price action suggests strong support at recent lows
- Resistance Levels: Multiple resistance zones have been identified at key psychological levels
- Moving Averages: Price is currently trading above/below key moving averages, indicating trend direction

**Fundamental Factors**
Economic indicators and geopolitical events continue to influence ${term} price movements. Key factors include:
- Central bank policy decisions affecting currency markets
- Economic data releases impacting market sentiment
- Geopolitical tensions creating volatility

**Trading Recommendations**
Based on current market conditions, traders should:
1. Monitor key support and resistance levels for breakout opportunities
2. Use proper risk management with stop-loss orders
3. Consider position sizing based on account risk tolerance
4. Watch for volume confirmation before entering trades

**Risk Considerations**
As with all trading, it's important to:
- Never risk more than you can afford to lose
- Use appropriate position sizing
- Set stop-loss orders to limit downside risk
- Monitor market conditions continuously

This analysis is for informational purposes only and should not be considered as financial advice. Always conduct your own research and consult with a financial advisor before making trading decisions.`
}

// Generate mock news (fallback)
const generateMockNews = (searchTerms, symbols) => {
  const imageUrls = [
    'https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=400&h=300&fit=crop',
    'https://images.unsplash.com/photo-1590283603385-17ffb3a7f29f?w=400&h=300&fit=crop',
    'https://images.unsplash.com/photo-1579621970563-ebec7560ff3e?w=400&h=300&fit=crop',
    'https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=400&h=300&fit=crop',
    'https://images.unsplash.com/photo-1559526324-4b87b5e36e44?w=400&h=300&fit=crop',
    'https://images.unsplash.com/photo-1553729459-efe14ef6055d?w=400&h=300&fit=crop',
    'https://images.unsplash.com/photo-1551288049-bebda4e38f71?w=400&h=300&fit=crop',
    'https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=400&h=300&fit=crop',
  ]

  return searchTerms.flatMap((term, index) => {
    const symbol = symbols[index] || term
    return [
      {
        id: `${term}-${index}-1`,
        title: `${term} Market Update: Latest Price Movements and Analysis`,
        url: `https://www.ft.com/content/${term.toLowerCase()}-market-update`,
        source: 'Financial Times',
        time: '2 hours ago',
        symbol: symbol,
        snippet: `Recent developments in ${term} trading show significant market activity. Analysts are monitoring key support and resistance levels.`,
        image: imageUrls[index % imageUrls.length],
        size: index % 3 === 0 ? 'large' : index % 3 === 1 ? 'medium' : 'small',
        aiSummary: generateMockAISummary(term, `${term} Market Update`),
        fullArticle: generateFullArticle(term, `${term} Market Update`, 'Financial Times')
      },
      {
        id: `${term}-${index}-2`,
        title: `Global Economic Factors Impacting ${term} Markets`,
        url: `https://www.bloomberg.com/news/articles/${term.toLowerCase()}-economic-factors`,
        source: 'Bloomberg',
        time: '5 hours ago',
        symbol: symbol,
        snippet: `Economic indicators and geopolitical events continue to influence ${term} price movements. Traders are watching for potential breakout patterns.`,
        image: imageUrls[(index + 1) % imageUrls.length],
        size: (index + 1) % 3 === 0 ? 'large' : (index + 1) % 3 === 1 ? 'medium' : 'small',
        aiSummary: generateMockAISummary(term, `Global Economic Factors Impacting ${term}`),
        fullArticle: generateFullArticle(term, `Global Economic Factors Impacting ${term}`, 'Bloomberg')
      },
      {
        id: `${term}-${index}-3`,
        title: `${term} Technical Analysis: Key Levels to Watch`,
        url: `https://www.reuters.com/markets/${term.toLowerCase()}-technical-analysis`,
        source: 'Reuters',
        time: '8 hours ago',
        symbol: symbol,
        snippet: `Technical analysts highlight critical support and resistance zones for ${term}.`,
        image: imageUrls[(index + 2) % imageUrls.length],
        size: (index + 2) % 3 === 0 ? 'large' : (index + 2) % 3 === 1 ? 'medium' : 'small',
        aiSummary: generateMockAISummary(term, `${term} Technical Analysis`),
        fullArticle: generateFullArticle(term, `${term} Technical Analysis`, 'Reuters')
      }
    ]
  }).slice(0, 12) // Limit to 12 news items for better layout
}

function TradingNews() {
  const [savedCharts, setSavedCharts] = useState(() => {
    try {
      const saved = localStorage.getItem('savedCharts')
      if (saved) {
        const parsed = JSON.parse(saved)
        console.log('TradingNews: Initialized quotes from cache:', parsed.length, 'pairs')
        return parsed
      }
    } catch (e) {
      console.error('Error reading cached quotes in TradingNews:', e)
    }
    return []
  })
  
  const [news, setNews] = useState([])
  const [loading, setLoading] = useState(true)
  const [selectedArticle, setSelectedArticle] = useState(null)
  const [selectedPair, setSelectedPair] = useState('ALL') // Default to ALL

  // Listen for savedCharts updates
  useEffect(() => {
    const handleStorageChange = () => {
      const saved = localStorage.getItem('savedCharts')
      if (saved) {
        setSavedCharts(JSON.parse(saved))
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

  // News fetching is now handled by newsManager service

  // Subscribe to news updates from global news manager
  useEffect(() => {
    // Get initial news immediately
    const initialNews = getCurrentNews()
    if (initialNews.length > 0) {
      setNews(initialNews)
      setLoading(false)
    } else {
      // If no news, generate mock news immediately
      const fallbackPairs = savedCharts.length > 0 ? savedCharts : ['EURUSD', 'GBPUSD', 'XAUUSD', 'BTCUSD', 'USDJPY']
      const searchTerms = fallbackPairs.map(symbol => {
        if (symbol.includes('USD')) {
          const base = symbol.replace('USD', '')
          return base === 'XAU' ? 'Gold' : base === 'XAG' ? 'Silver' : base === 'BTC' ? 'Bitcoin' : base
        }
        return symbol
      }).filter(Boolean)
      const mockNews = generateMockNews(searchTerms, fallbackPairs)
      setNews(mockNews)
      setLoading(false)
    }
    
    // Subscribe to updates
    const unsubscribe = subscribeToNews((updatedNews) => {
      if (updatedNews && updatedNews.length > 0) {
        // Remove duplicates based on title and URL
        const uniqueNews = updatedNews.filter((item, index, self) => 
          index === self.findIndex((t) => (
            t.title === item.title && t.url === item.url
          ))
        )
        setNews(uniqueNews)
        setLoading(false)
      }
    })
    
    return unsubscribe
  }, [savedCharts])

  // Filter news based on selected pair
  const filteredNews = React.useMemo(() => {
    if (selectedPair === 'ALL') {
      // When ALL is selected, ensure at least one article per pair
      const pairs = savedCharts.length > 0 ? savedCharts : ['EURUSD', 'GBPUSD', 'XAUUSD', 'BTCUSD', 'USDJPY']
      const pairArticles = {}
      
      // Group articles by symbol
      news.forEach(article => {
        const symbol = article.symbol || ''
        if (!pairArticles[symbol]) {
          pairArticles[symbol] = []
        }
        pairArticles[symbol].push(article)
      })
      
      // Ensure at least one article per pair, then add remaining articles
      const result = []
      pairs.forEach(pair => {
        if (pairArticles[pair] && pairArticles[pair].length > 0) {
          result.push(pairArticles[pair][0]) // Add at least one per pair
        }
      })
      
      // Add remaining articles from all pairs
      news.forEach(article => {
        if (!result.find(r => r.id === article.id)) {
          result.push(article)
        }
      })
      
      return result
    } else {
      // Filter by selected pair
      return news.filter(article => (article.symbol || '') === selectedPair)
    }
  }, [news, selectedPair, savedCharts])

  // Get available pairs for filter
  const availablePairs = React.useMemo(() => {
    const pairs = savedCharts.length > 0 ? savedCharts : ['EURUSD', 'GBPUSD', 'XAUUSD', 'BTCUSD', 'USDJPY']
    // Get unique pairs from news
    const newsPairs = [...new Set(news.map(item => item.symbol).filter(Boolean))]
    // Combine and deduplicate
    const allPairs = [...new Set([...pairs, ...newsPairs])]
    return allPairs.sort()
  }, [savedCharts, news])

  if (loading) {
    return (
      <div className="card" style={{ padding: '20px' }}>
        <div className="muted" style={{ textAlign: 'center' }}>
          Loading news...
        </div>
      </div>
    )
  }

  if (news.length === 0) {
    return (
      <div className="card" style={{ padding: '20px' }}>
        <div className="muted" style={{ textAlign: 'center' }}>
          No news available at the moment.
        </div>
      </div>
    )
  }

  return (
    <div className="trading-news-page">
      <div className="trading-news-header">
        <h2>Trading News</h2>
        <div className="trading-news-filter-bar">
          <button
            className={`trading-news-filter-btn ${selectedPair === 'ALL' ? 'active' : ''}`}
            onClick={() => setSelectedPair('ALL')}
          >
            ALL
          </button>
          {availablePairs.map(pair => (
            <button
              key={pair}
              className={`trading-news-filter-btn ${selectedPair === pair ? 'active' : ''}`}
              onClick={() => setSelectedPair(pair)}
            >
              {pair}
            </button>
          ))}
        </div>
      </div>
      <div className="trading-news-grid">
        {filteredNews.length === 0 ? (
          <div className="card" style={{ padding: '20px', gridColumn: '1 / -1' }}>
            <div className="muted" style={{ textAlign: 'center' }}>
              No news available for {selectedPair === 'ALL' ? 'selected pairs' : selectedPair} at the moment.
            </div>
          </div>
        ) : (
          filteredNews.map((item) => (
          <div
            key={item.id}
            className={`trading-news-widget trading-news-widget-${item.size || 'medium'}`}
            onClick={() => setSelectedArticle(item)}
          >
            <div className="trading-news-widget-image">
              <img 
                src={item.image || 'https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=400&h=300&fit=crop'} 
                alt={item.title}
                onError={(e) => {
                  e.target.src = 'https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=400&h=300&fit=crop'
                }}
              />
              <div className="trading-news-widget-badge">
                {item.symbol}
              </div>
            </div>
            <div className="trading-news-widget-content">
              <h3 className="trading-news-widget-title">{item.title}</h3>
              {item.size === 'large' && (
                <p className="trading-news-widget-snippet">{item.snippet}</p>
              )}
              <div className="trading-news-widget-footer">
                <span className="trading-news-widget-source">{item.source}</span>
                <span className="trading-news-widget-time">{item.time}</span>
              </div>
            </div>
          </div>
        ))
        )}
      </div>

      {/* Article Modal */}
      {selectedArticle && (
        <div 
          className="trading-news-modal-overlay"
          onClick={() => setSelectedArticle(null)}
        >
          <div 
            className="trading-news-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="trading-news-modal-header">
              <div className="trading-news-modal-title-section">
                <div className="trading-news-modal-badge">{selectedArticle.symbol}</div>
                <h2 className="trading-news-modal-title">{selectedArticle.title}</h2>
                <div className="trading-news-modal-meta">
                  <span className="trading-news-modal-source">{selectedArticle.source}</span>
                  <span className="trading-news-modal-time">{selectedArticle.time}</span>
                </div>
              </div>
              <button 
                className="trading-news-modal-close"
                onClick={() => setSelectedArticle(null)}
              >
                <i className="fa-solid fa-times"></i>
              </button>
            </div>
            
            <div className="trading-news-modal-image">
              <img 
                src={selectedArticle.image} 
                alt={selectedArticle.title}
                onError={(e) => {
                  e.target.src = 'https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?w=800&h=400&fit=crop'
                }}
              />
            </div>

            <div className="trading-news-modal-content">
              {/* AI Summary Section */}
              <div className="trading-news-ai-summary">
                <div className="trading-news-ai-summary-header">
                  <i className="fa-solid fa-robot" style={{ marginRight: '8px' }}></i>
                  <span className="trading-news-ai-summary-title">XADXAI Trading Summary</span>
                </div>
                <p className="trading-news-ai-summary-text">{selectedArticle.aiSummary}</p>
              </div>

              {/* Full Article Content */}
              <div className="trading-news-article-content">
                {(() => {
                  // Check if we have meaningful full article text (at least 200 characters)
                  const fullText = selectedArticle.fullText || selectedArticle.fullArticle || '';
                  const hasFullText = fullText && fullText.trim().length >= 200;
                  
                  if (hasFullText) {
                    // Display full article text with link to original
                    return (
                      <div style={{ 
                        padding: '20px',
                        borderTop: '1px solid #e0e0e0',
                        marginTop: '20px'
                      }}>
                        <h3 style={{ 
                          marginBottom: '15px', 
                          color: '#333',
                          fontSize: '18px',
                          fontWeight: '600'
                        }}>
                          Full Article
                        </h3>
                        <div style={{ 
                          color: '#555',
                          fontSize: '15px',
                          lineHeight: '1.7',
                          whiteSpace: 'pre-wrap',
                          wordWrap: 'break-word',
                          maxHeight: '500px',
                          overflowY: 'auto',
                          padding: '15px',
                          backgroundColor: '#f9f9f9',
                          borderRadius: '6px',
                          marginBottom: '20px'
                        }}>
                          {fullText}
                        </div>
                        {selectedArticle.url && (
                          <div style={{ textAlign: 'center', marginTop: '20px' }}>
                            <a 
                              href={selectedArticle.url} 
                              target="_blank" 
                              rel="noopener noreferrer"
                              className="btn-primary"
                              style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: '8px',
                                padding: '12px 24px',
                                textDecoration: 'none',
                                borderRadius: '6px',
                                fontSize: '16px',
                                fontWeight: '500'
                              }}
                            >
                              <i className="fa-solid fa-external-link-alt"></i>
                              Read Original Article
                            </a>
                          </div>
                        )}
                      </div>
                    );
                  } else {
                    // Fallback: Show URL link when full text is not available
                    return (
                      <div style={{ 
                        padding: '20px', 
                        textAlign: 'center',
                        borderTop: '1px solid #e0e0e0',
                        marginTop: '20px'
                      }}>
                        <p style={{ 
                          marginBottom: '15px', 
                          color: '#666',
                          fontSize: '14px'
                        }}>
                          Full article text is not available. Read the full article on the original source.
                        </p>
                        {selectedArticle.url ? (
                          <a 
                            href={selectedArticle.url} 
                            target="_blank" 
                            rel="noopener noreferrer"
                            className="btn-primary"
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '8px',
                              padding: '12px 24px',
                              textDecoration: 'none',
                              borderRadius: '6px',
                              fontSize: '16px',
                              fontWeight: '500'
                            }}
                          >
                            <i className="fa-solid fa-external-link-alt"></i>
                            Read Full Article
                          </a>
                        ) : (
                          <p style={{ color: '#999', fontSize: '14px' }}>
                            Article URL not available
                          </p>
                        )}
                      </div>
                    );
                  }
                })()}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default TradingNews
