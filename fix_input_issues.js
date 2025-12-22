// Fixed handleSlTpEdit function for Home.jsx
// This should replace the existing handleSlTpEdit function (around line 161-350)

const handleSlTpEdit = async (trade, field, newValue, isTradingLive, skipDuplicateCheck = false) => {
  const ticket = trade.ticket
  const currentValue = getSlTpValue(trade, field)
  
  console.log(`handleSlTpEdit called: field=${field}, newValue=${newValue}, currentValue=${currentValue}, displayMode=${slTpDisplayMode}`)
  
  // Parse the new value based on display mode
  let newPrice = null
  if (newValue && newValue.trim() !== '') {
    const trimmedValue = newValue.trim()
    
    if (slTpDisplayMode === 'currency') {
      // In currency mode: interpret as profit/loss amount
      // +5 or 5 means +$5 profit, -5 means -$5 (loss)
      const currencyValue = parseFloat(trimmedValue)
      if (!isNaN(currencyValue)) {
        // Convert currency to price
        // For BUY: higher price = more profit, so price = entry + (currency / (volume * contract_size))
        // For SELL: lower price = more profit, so price = entry - (currency / (volume * contract_size))
        const contractSize = 100 // Standard contract size
        const priceDiff = currencyValue / ((trade.volume || 0.01) * contractSize)
        
        if (trade.direction === 'BUY') {
          newPrice = trade.price_open + priceDiff
        } else {
          newPrice = trade.price_open - priceDiff
        }
        console.log(`Currency mode: currencyValue=${currencyValue}, priceDiff=${priceDiff}, newPrice=${newPrice}`)
      }
    } else {
      // In price mode: interpret as absolute price level
      const absolutePrice = parseFloat(trimmedValue)
      if (!isNaN(absolutePrice)) {
        newPrice = absolutePrice
        console.log(`Price mode: absolutePrice=${absolutePrice}`)
      }
    }
  }
  
  // If no valid price was parsed, exit
  if (newPrice === null) {
    console.log('No valid price parsed, exiting')
    setEditingSlTp(prev => {
      const newState = { ...prev }
      delete newState[ticket]
      return newState
    })
    return
  }
  
  // If value didn't change, just exit edit mode
  if (newPrice === currentValue) {
    setEditingSlTp(prev => {
      const newState = { ...prev }
      delete newState[ticket]
      return newState
    })
    return
  }
  
  try {
    const sl = field === 'sl' ? newPrice : (getSlTpValue(trade, 'sl') || null)
    const tp = field === 'tp' ? newPrice : (getSlTpValue(trade, 'tp') || null)
    await api.modifyPosition(accountId, ticket, { sl, tp })
    
    // Update local cache
    setLocalSlTpCache(prev => {
      const updated = {
        ...prev,
        [ticket]: {
          ...prev[ticket],
          [field]: newPrice
        }
      }
      window.__localSlTpCache = updated
      window.dispatchEvent(new CustomEvent('slTpCacheUpdated'))
      return updated
    })
    
    if (window.addUserMessage) {
      const statusMsg = !isTradingLive ? ' (scheduled for when trading resumes)' : ''
      await window.addUserMessage(`${field.toUpperCase()} updated for trade #${ticket}${statusMsg}.`, 'success')
    }
    
    setTimeout(() => {
      if (onRefresh) onRefresh()
    }, 500)
    
    // Exit edit mode
    setEditingSlTp(prev => {
      const newState = { ...prev }
      delete newState[ticket]
      return newState
    })
  } catch (error) {
    console.error(`Error modifying ${field}:`, error)
    // ... error handling remains the same ...
  }
}
