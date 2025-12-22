const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8081";

let authHeader = "";

export function setAuth(user, pass) {
  authHeader = "Basic " + btoa(`${user}:${pass}`);
}

export function isAuthenticated() {
  return !!authHeader;
}

async function request(path, options = {}) {
  if (!authHeader) {
    throw new Error("Not authenticated. Please log in first.");
  }
  
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      Authorization: authHeader,
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    // Provide more helpful error messages
    if (res.status === 401) {
      throw new Error("Authentication failed. Please log out and log back in.");
    }
    throw new Error(text || res.statusText);
  }
  if (res.status === 204) return null;
  return res.json();
}

// Unauthenticated request for health check during login
async function unauthenticatedRequest(path, options = {}) {
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  listAccounts: () => request("/api/accounts"),
  getAccount: (id) => request(`/api/accounts/${encodeURIComponent(id)}`),
  listTrades: (id) => request(`/api/accounts/${encodeURIComponent(id)}/trades`),
  start: (id) => request(`/api/accounts/${encodeURIComponent(id)}/start`, { method: "POST" }),
  stop: (id) => request(`/api/accounts/${encodeURIComponent(id)}/stop`, { method: "POST" }),
  pause: (id) => request(`/api/accounts/${encodeURIComponent(id)}/pause`, { method: "POST" }),
  play: (id) => request(`/api/accounts/${encodeURIComponent(id)}/play`, { method: "POST" }),
  forceTrade: (payload) =>
    request("/api/force_trade", { method: "POST", body: JSON.stringify(payload) }),
  hedgePause: (payload) =>
    request("/api/hedge_pause", { method: "POST", body: JSON.stringify(payload) }),
  equityAlert: (payload) =>
    request("/api/equity_alert", { method: "POST", body: JSON.stringify(payload) }),
  tradeAlert: (payload) =>
    request("/api/trade_alert", { method: "POST", body: JSON.stringify(payload) }),
  health: () => request("/health"),
  healthCheck: () => unauthenticatedRequest("/health"),
  quickRecovery: (id) => request(`/api/accounts/${encodeURIComponent(id)}/quick_recovery`, { method: "POST" }),
  ignoreRecovery: (id) => request(`/api/accounts/${encodeURIComponent(id)}/ignore_recovery`, { method: "POST" }),
  buy: (id) => request(`/api/accounts/${encodeURIComponent(id)}/buy`, { method: "POST" }),
  sell: (id) => request(`/api/accounts/${encodeURIComponent(id)}/sell`, { method: "POST" }),
  closeBuys: (id) => request(`/api/accounts/${encodeURIComponent(id)}/close_buys`, { method: "POST" }),
  closeSells: (id) => request(`/api/accounts/${encodeURIComponent(id)}/close_sells`, { method: "POST" }),
  closeProfitableBuys: (id) => request(`/api/accounts/${encodeURIComponent(id)}/close_profitable_buys`, { method: "POST" }),
  closeProfitableSells: (id) => request(`/api/accounts/${encodeURIComponent(id)}/close_profitable_sells`, { method: "POST" }),
  closeLosingBuys: (id) => request(`/api/accounts/${encodeURIComponent(id)}/close_losing_buys`, { method: "POST" }),
  closeLosingLls: (id) => request(`/api/accounts/${encodeURIComponent(id)}/close_losing_sells`, { method: "POST" }),
  closeProfitableAll: (id) => request(`/api/accounts/${encodeURIComponent(id)}/close_profitable_all`, { method: "POST" }),
  closeLosingAll: (id) => request(`/api/accounts/${encodeURIComponent(id)}/close_losing_all`, { method: "POST" }),
  closeAll: (id) => request(`/api/accounts/${encodeURIComponent(id)}/close_all`, { method: "POST" }),
  removeAllSlTp: (id) => request(`/api/accounts/${encodeURIComponent(id)}/remove_all_sl_tp`, { method: "POST" }),
  modifyPosition: async (id, ticket, options = {}) => {
    try {
      return await request(`/api/accounts/${encodeURIComponent(id)}/modify_position/${encodeURIComponent(ticket)}`, {
        method: "POST",
        body: JSON.stringify(options)
      })
    } catch (error) {
      console.error("Modify position error:", error)
      throw error
    }
  },
  closePosition: (id, ticket) => request(`/api/accounts/${encodeURIComponent(id)}/close_position/${encodeURIComponent(ticket)}`, { method: "POST" }),
  scheduleCloseOnResume: (id, ticket) => request(`/api/accounts/${encodeURIComponent(id)}/schedule_close_on_resume/${encodeURIComponent(ticket)}`, { method: "POST" }),
  cancelScheduleCloseOnResume: (id, ticket) => request(`/api/accounts/${encodeURIComponent(id)}/cancel_schedule_close_on_resume/${encodeURIComponent(ticket)}`, { method: "POST" }),
  silentToggle: (id) => request(`/api/accounts/${encodeURIComponent(id)}/silent_toggle`, { method: "POST" }),
  resetDefaults: (id) => request(`/api/accounts/${encodeURIComponent(id)}/reset_defaults`, { method: "POST" }),
  directionOverride: (payload) =>
    request("/api/direction_override", { method: "POST", body: JSON.stringify(payload) }),
  connectAccount: async (payload) => {
    try {
      return await request("/api/accounts/connect", { method: "POST", body: JSON.stringify(payload) })
    } catch (error) {
      console.error("Connect account error:", error)
      throw error
    }
  },
  deleteAccount: async (accountId) => {
    try {
      return await request(`/api/accounts/${encodeURIComponent(accountId)}`, { method: "DELETE" })
    } catch (error) {
      console.error("Delete account error:", error)
      throw error
    }
  },
  fetchNews: async (tradingPairs = null, userGroqKey = null, userGeminiKey = null) => {
    try {
      return await request("/api/news/fetch", {
        method: "POST",
        body: JSON.stringify({
          trading_pairs: tradingPairs || [], // Empty array means backend will use user's quotes from DB
          user_groq_key: userGroqKey,
          user_gemini_key: userGeminiKey
        })
      })
    } catch (error) {
      // Silently handle authentication errors (user not logged in yet)
      // The newsManager will fall back to mock news
      if (!error.message || !error.message.includes('Not authenticated')) {
        console.error("Fetch news error:", error)
      }
      throw error
    }
  },
  getUserQuotes: async () => {
    try {
      return await request("/api/user/quotes")
    } catch (error) {
      console.error("Get user quotes error:", error)
      throw error
    }
  },
  addUserQuote: async (tradingPair) => {
    try {
      return await request("/api/user/quotes", {
        method: "POST",
        body: JSON.stringify({ trading_pair: tradingPair })
      })
    } catch (error) {
      console.error("Add user quote error:", error)
      throw error
    }
  },
    removeUserQuote: async (tradingPair) => {
      try {
        return await request(`/api/user/quotes/${encodeURIComponent(tradingPair)}`, {
          method: "DELETE"
        })
      } catch (error) {
        console.error("Remove user quote error:", error)
        throw error
      }
    },
     
    // User Preferences API
    getUserCharts: async () => {
      try {
        const response = await request("/api/user/preferences/charts")
        return response.charts || []
      } catch (error) {
        console.error("Get user charts error:", error)
        throw error
      }
    },
    saveUserCharts: async (charts) => {
      try {
        return await request("/api/user/preferences/charts", {
          method: "POST",
          body: JSON.stringify({ charts })
        })
      } catch (error) {
        console.error("Save user charts error:", error)
        throw error
      }
    },
    getChartIndicators: async (chartId) => {
      try {
        const response = await request(`/api/user/preferences/chart-indicators/${encodeURIComponent(chartId)}`)
        return response.indicators || []
      } catch (error) {
        console.error("Get chart indicators error:", error)
        throw error
      }
    },
    getAllChartIndicators: async () => {
      try {
        const response = await request("/api/user/preferences/chart-indicators")
        return response.indicators || {}
      } catch (error) {
        console.error("Get all chart indicators error:", error)
        throw error
      }
    },
    saveChartIndicators: async (chartId, indicatorIds) => {
      try {
        return await request("/api/user/preferences/chart-indicators", {
          method: "POST",
          body: JSON.stringify({ chart_id: chartId, indicator_ids: indicatorIds })
        })
      } catch (error) {
        console.error("Save chart indicators error:", error)
        throw error
      }
    },
    getFloatingCharts: async () => {
      try {
        const response = await request("/api/user/preferences/floating-charts")
        return response.charts || []
      } catch (error) {
        console.error("Get floating charts error:", error)
        throw error
      }
    },
    getUserFloatingCharts: async () => {
      // Alias for getFloatingCharts for backward compatibility
      return api.getFloatingCharts()
    },
    saveFloatingCharts: async (charts) => {
      try {
        return await request("/api/user/preferences/floating-charts", {
          method: "POST",
          body: JSON.stringify({ charts })
        })
      } catch (error) {
        console.error("Save floating charts error:", error)
        throw error
      }
    },
    getTradePageSettings: async () => {
      try {
        const response = await request("/api/user/preferences/trade-page")
        return response.settings || { symbol: 'XAUUSD', indicators: [] }
      } catch (error) {
        console.error("Get trade page settings error:", error)
        throw error
      }
    },
    saveTradePageSettings: async (symbol, indicators) => {
      try {
        return await request("/api/user/preferences/trade-page", {
          method: "POST",
          body: JSON.stringify({ symbol, indicators })
        })
      } catch (error) {
        console.error("Save trade page settings error:", error)
        throw error
      }
    },

    // Cleared trades endpoints
    saveClearedTrades: async (accountId, ticketIds, tradeType) => {
      try {
        return await request("/api/user/preferences/cleared-trades", {
          method: "POST",
          body: JSON.stringify({
            account_id: accountId,
            ticket_ids: ticketIds,
            trade_type: tradeType
          })
        })
      } catch (error) {
        console.error("Save cleared trades error:", error)
        throw error
      }
    },

    getClearedTrades: async (accountId, tradeType) => {
      try {
        return await request(`/api/user/preferences/cleared-trades/${accountId}/${tradeType}`)
      } catch (error) {
        console.error("Get cleared trades error:", error)
        throw error
      }
    },

    restoreClearedTrades: async (accountId, tradeType) => {
      try {
        return await request(`/api/user/preferences/cleared-trades/${accountId}/${tradeType}`, {
          method: "DELETE"
        })
      } catch (error) {
        console.error("Restore cleared trades error:", error)
        throw error
      }
    },
    getUserSettings: async () => {
      try {
        const response = await request("/api/user/settings")
        return response.settings || { default_mt5_path: null }
      } catch (error) {
        console.error("Get user settings error:", error)
        throw error
      }
    },
  saveUserSettings: async (settings) => {
    try {
      return await request("/api/user/settings", {
        method: "POST",
        body: JSON.stringify(settings)
      })
    } catch (error) {
      console.error("Save user settings error:", error)
      throw error
    }
  },
  
  // Chart data endpoints
  getCandles: async (accountId, symbol = "XAUUSD", timeframe = "M1", count = 200) => {
    try {
      const params = new URLSearchParams({ symbol, timeframe, count: count.toString() })
      return await request(`/api/accounts/${accountId}/candles?${params}`)
    } catch (error) {
      console.error("Get candles error:", error)
      throw error
    }
  },

  // Public market data endpoints (no account required)
  getPublicCandles: async (symbol = "XAUUSD", timeframe = "M1", count = 200) => {
    try {
      const params = new URLSearchParams({ timeframe, count: count.toString() })
      return await request(`/api/public/market-data/${symbol}/candles?${params}`)
    } catch (error) {
      console.error("Get public candles error:", error)
      throw error
    }
  },

  getPublicTick: async (symbol = "XAUUSD") => {
    try {
      return await request(`/api/public/market-data/${symbol}/tick`)
    } catch (error) {
      console.error("Get public tick error:", error)
      throw error
    }
  },
  
  // Trade history endpoints
  getTradeHistory: async (accountId, days = 30, forceRefresh = false) => {
    try {
      const params = new URLSearchParams({ days: days.toString() })
      if (forceRefresh) {
        params.append('force_refresh', 'true')
      }
      return await request(`/api/accounts/${accountId}/trades/history?${params}`)
    } catch (error) {
      console.error("Get trade history error:", error)
      throw error
    }
  },
  
  // Messages endpoints
  getBotMessages: async (accountId, limit = 100) => {
    try {
      const params = new URLSearchParams({ limit: limit.toString() })
      return await request(`/api/accounts/${accountId}/messages/bot?${params}`)
    } catch (error) {
      console.error("Get bot messages error:", error)
      throw error
    }
  },
  
  isAuthenticated: isAuthenticated,
  addUserMessage: async (accountId, text, type = 'note') => {
    // If not authenticated, just return success (message shown locally)
    if (!isAuthenticated()) {
      return { ok: true, message: { text, type } }
    }
    try {
      return await request(`/api/accounts/${encodeURIComponent(accountId)}/messages/user`, {
        method: "POST",
        body: JSON.stringify({ text, type })
      })
    } catch (error) {
      // If auth error, still return success (message shown locally)
      if (error.message?.includes('Not authenticated') || error.message?.includes('Authentication failed')) {
        return { ok: true, message: { text, type } }
      }
      console.error('Error adding user message:', error)
      throw error
    }
  },
  getUserMessages: async (accountId, limit = 100) => {
    try {
      const params = new URLSearchParams({ limit: limit.toString() })
      return await request(`/api/accounts/${accountId}/messages/user?${params}`)
    } catch (error) {
      console.error("Get user messages error:", error)
      throw error
    }
  },
  
  markUserMessagesViewed: async (accountId, messageIds) => {
    try {
      return await request(`/api/accounts/${encodeURIComponent(accountId)}/messages/user/mark_viewed`, {
        method: "POST",
        body: JSON.stringify({ ids: messageIds })
      })
    } catch (error) {
      console.error("Mark user messages viewed error:", error)
      throw error
    }
  },
  
  isTradingLive: async (accountId) => {
    try {
      return await request(`/api/accounts/${accountId}/is_trading_live`)
    } catch (error) {
      console.error("Check trading live error:", error)
      throw error
    }
  },
  
  updateScheduledAction: async (accountId, actionId, newParams = {}) => {
    try {
      return await request(`/api/accounts/${accountId}/scheduled_actions/${actionId}`, {
        method: "POST",
        body: JSON.stringify(newParams)
      })
    } catch (error) {
      console.error("Update scheduled action error:", error)
      throw error
    }
  },

  scheduleAction: async (accountId, actionType, params = {}) => {
    try {
      return await request(`/api/accounts/${accountId}/scheduled_actions`, {
        method: "POST",
        body: JSON.stringify({ action_type: actionType, params })
      })
    } catch (error) {
      console.error("Schedule action error:", error)
      throw error
    }
  },

  cancelScheduledAction: async (accountId, actionId) => {
    try {
      return await request(`/api/accounts/${accountId}/cancel_scheduled_action/${actionId}`, {
        method: "POST"
      })
    } catch (error) {
      console.error("Cancel scheduled action error:", error)
      throw error
    }
  },

  updateScheduledAction: async (accountId, actionId, params) => {
    try {
      return await request(`/api/accounts/${accountId}/scheduled_actions/${actionId}`, {
        method: "POST",
        body: JSON.stringify(params)
      })
    } catch (error) {
      console.error("Update scheduled action error:", error)
      throw error
    }
  },

  getScheduledActions: async (accountId) => {
    try {
      return await request(`/api/accounts/${accountId}/scheduled_actions`)
    } catch (error) {
      console.error("Get scheduled actions error:", error)
      throw error
    }
  },

  executeScheduledActions: async (accountId) => {
    try {
      return await request(`/api/accounts/${accountId}/execute_scheduled_actions`, {
        method: "POST"
      })
    } catch (error) {
      console.error("Execute scheduled actions error:", error)
      throw error
    }
  },

  // User settings endpoints
  getUserSettings: async (accountId) => {
    try {
      return await request(`/api/accounts/${accountId}/user_settings`)
    } catch (error) {
      console.error("Get user settings error:", error)
      throw error
    }
  },

  saveUserSetting: async (accountId, settingKey, settingValue) => {
    try {
      return await request(`/api/accounts/${accountId}/user_settings`, {
        method: "POST",
        body: JSON.stringify({
          setting_key: settingKey,
          setting_value: settingValue
        })
      })
    } catch (error) {
      console.error("Save user setting error:", error)
      throw error
    }
  },

  // Orders history endpoint
  getOrdersHistory: async (accountId, days = 30) => {
    try {
      const params = new URLSearchParams({ days: days.toString() })
      return await request(`/api/accounts/${accountId}/orders/history?${params}`)
    } catch (error) {
      console.error("Get orders history error:", error)
      throw error
    }
  },
  
  // Current account info for dropdown
  getCurrentAccount: async () => {
    try {
      return await request("/api/user/current-account")
    } catch (error) {
      console.error("Get current account error:", error)
      throw error
    }
  },

  // Manual Trading API methods (without bot logic)
  manualConnectAccount: async (payload) => {
    try {
      return await request("/api/manual/accounts/connect", { 
        method: "POST", 
        body: JSON.stringify(payload) 
      })
    } catch (error) {
      console.error("Manual connect account error:", error)
      throw error
    }
  },

  manualDisconnectAccount: async (accountId) => {
    try {
      return await request(`/api/manual/accounts/${encodeURIComponent(accountId)}/disconnect`, { 
        method: "DELETE" 
      })
    } catch (error) {
      console.error("Manual disconnect account error:", error)
      throw error
    }
  },

  getManualAccountStatus: async (accountId) => {
    try {
      return await request(`/api/manual/accounts/${encodeURIComponent(accountId)}/status`)
    } catch (error) {
      console.error("Get manual account status error:", error)
      throw error
    }
  },

  getConnectedAccounts: async () => {
    try {
      return await request("/api/manual/accounts/connected")
    } catch (error) {
      console.error("Get connected accounts error:", error)
      throw error
    }
  },

  manualBuy: async (accountId, volume = 0.01, symbol = 'XAUUSD') => {
    try {
      return await request(`/api/manual/accounts/${encodeURIComponent(accountId)}/buy`, {
        method: "POST",
        body: JSON.stringify({ volume, symbol })
      })
    } catch (error) {
      console.error("Manual buy error:", error)
      throw error
    }
  },

  manualSell: async (accountId, volume = 0.01, symbol = 'XAUUSD') => {
    try {
      return await request(`/api/manual/accounts/${encodeURIComponent(accountId)}/sell`, {
        method: "POST",
        body: JSON.stringify({ volume, symbol })
      })
    } catch (error) {
      console.error("Manual sell error:", error)
      throw error
    }
  },

  manualCloseAll: async (accountId) => {
    try {
      return await request(`/api/manual/accounts/${encodeURIComponent(accountId)}/close-all`, {
        method: "POST"
      })
    } catch (error) {
      console.error("Manual close all error:", error)
      throw error
    }
  },

  manualCloseBuys: async (accountId) => {
    try {
      return await request(`/api/manual/accounts/${encodeURIComponent(accountId)}/close-buys`, {
        method: "POST"
      })
    } catch (error) {
      console.error("Manual close buys error:", error)
      throw error
    }
  },

  manualCloseSells: async (accountId) => {
    try {
      return await request(`/api/manual/accounts/${encodeURIComponent(accountId)}/close-sells`, {
        method: "POST"
      })
    } catch (error) {
      console.error("Manual close sells error:", error)
      throw error
    }
  },

  getAccountWithManualStatus: async (accountId) => {
    try {
      // Get both bot status and manual trading status
      const [accountInfo, manualStatus] = await Promise.all([
        request(`/api/accounts/${encodeURIComponent(accountId)}`),
        request(`/api/manual/accounts/${encodeURIComponent(accountId)}/status`).catch(() => null)
      ])

      return {
        ...accountInfo,
        manual_trading: manualStatus,
        is_manual_connected: manualStatus?.connected || false,
        is_bot_running: manualStatus?.bot_running || false,
        manual_trading_available: manualStatus?.manual_trading_available || false
      }
    } catch (error) {
      console.error("Get account with manual status error:", error)
      throw error
    }
  },

  // Public Market Data API (no authentication required)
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

  getMultipleTicks: async (symbols) => {
    try {
      const promises = symbols.map(symbol => 
        api.getPublicMarketTick(symbol).catch(error => ({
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
  },

  // cTrader OAuth API methods
  getOAuthAuthorizationUrl: async (accountId, redirectUri) => {
    try {
      return await request(`/api/accounts/${encodeURIComponent(accountId)}/oauth/authorize-url?redirect_uri=${encodeURIComponent(redirectUri)}`)
    } catch (error) {
      console.error("Get OAuth authorization URL error:", error)
      throw error
    }
  },

  handleOAuthCallback: async (accountId, code, state, redirectUri) => {
    try {
      return await unauthenticatedRequest(`/api/accounts/${encodeURIComponent(accountId)}/oauth/callback`, {
        method: "POST",
        body: JSON.stringify({ code, state, callback_url: redirectUri })
      })
    } catch (error) {
      console.error("Handle OAuth callback error:", error)
      throw error
    }
  },

  getOAuthStatus: async (accountId) => {
    try {
      return await request(`/api/accounts/${encodeURIComponent(accountId)}/oauth/status`)
    } catch (error) {
      console.error("Get OAuth status error:", error)
      throw error
    }
  },

  refreshOAuthToken: async (accountId) => {
    try {
      return await request(`/api/accounts/${encodeURIComponent(accountId)}/oauth/refresh`, {
        method: "POST"
      })
    } catch (error) {
      console.error("Refresh OAuth token error:", error)
      throw error
    }
  },

  disconnectOAuth: async (accountId) => {
    try {
      return await request(`/api/accounts/${encodeURIComponent(accountId)}/oauth/disconnect`, {
        method: "POST"
      })
    } catch (error) {
      console.error("Disconnect OAuth error:", error)
      throw error
    }
  },
};

// Legacy exports for backward compatibility
export const getAccounts = () => api.listAccounts();
export const getAccount = (id) => api.getAccount(id);
export const getTrades = (id) => api.listTrades(id);
export const startBot = (id) => api.start(id);
export const stopBot = (id) => api.stop(id);
export const pauseBot = (id) => api.pause(id);
export const forceTrade = (accountId, direction, volume = null, silent = false) =>
  api.forceTrade({ account_id: accountId, direction, volume, silent });
export const closeBuys = (id) => api.closeBuys(id);
export const closeSells = (id) => api.closeSells(id);
export const closeAll = (id) => api.closeAll(id);
