/**
 * Manual Trading API extensions
 * Add these methods to the existing api object in api.js
 */

// Manual Trading API methods
const manualTradingApi = {
  // Connect account for manual trading (without starting bot)
  manualConnectAccount: async (payload) => {
    try {
      return await request("/manual/accounts/connect", { 
        method: "POST", 
        body: JSON.stringify(payload) 
      })
    } catch (error) {
      console.error("Manual connect account error:", error)
      throw error
    }
  },

  // Disconnect account from manual trading
  manualDisconnectAccount: async (accountId) => {
    try {
      return await request(`/manual/accounts/${encodeURIComponent(accountId)}/disconnect`, { 
        method: "DELETE" 
      })
    } catch (error) {
      console.error("Manual disconnect account error:", error)
      throw error
    }
  },

  // Get account connection status
  getManualAccountStatus: async (accountId) => {
    try {
      return await request(`/manual/accounts/${encodeURIComponent(accountId)}/status`)
    } catch (error) {
      console.error("Get manual account status error:", error)
      throw error
    }
  },

  // List connected accounts
  getConnectedAccounts: async () => {
    try {
      return await request("/manual/accounts/connected")
    } catch (error) {
      console.error("Get connected accounts error:", error)
      throw error
    }
  },

  // Manual trading actions
  manualBuy: async (accountId, volume = 0.01, symbol = 'XAUUSD') => {
    try {
      return await request(`/manual/accounts/${encodeURIComponent(accountId)}/buy`, {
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
      return await request(`/manual/accounts/${encodeURIComponent(accountId)}/sell`, {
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
      return await request(`/manual/accounts/${encodeURIComponent(accountId)}/close-all`, {
        method: "POST"
      })
    } catch (error) {
      console.error("Manual close all error:", error)
      throw error
    }
  },

  manualCloseBuys: async (accountId) => {
    try {
      return await request(`/manual/accounts/${encodeURIComponent(accountId)}/close-buys`, {
        method: "POST"
      })
    } catch (error) {
      console.error("Manual close buys error:", error)
      throw error
    }
  },

  manualCloseSells: async (accountId) => {
    try {
      return await request(`/manual/accounts/${encodeURIComponent(accountId)}/close-sells`, {
        method: "POST"
      })
    } catch (error) {
      console.error("Manual close sells error:", error)
      throw error
    }
  },

  // Enhanced account status that includes manual trading info
  getAccountWithManualStatus: async (accountId) => {
    try {
      // Get both bot status and manual trading status
      const [accountInfo, manualStatus] = await Promise.all([
        request(`/accounts/${encodeURIComponent(accountId)}`),
        request(`/manual/accounts/${encodeURIComponent(accountId)}/status`).catch(() => null)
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
  }
}

// Instructions to integrate:
// 1. Copy the methods from manualTradingApi object above
// 2. Add them to the existing api object in api.js
// 3. Update the api.js file to include these new methods

export default manualTradingApi