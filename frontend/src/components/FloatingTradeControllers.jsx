import React, { useState, useEffect, useCallback } from 'react'
import FloatingTradeController from './FloatingTradeController'

function FloatingTradeControllers({ accountId, accountInfo, currentPrice, trades, activeTab, onRefresh }) {
  const [controllers, setControllers] = useState(() => {
    const saved = localStorage.getItem('floatingTradeControllers')
    if (saved) {
      try {
        const parsed = JSON.parse(saved)
        return parsed.length > 0 ? parsed : [{ id: 'default', attachedChartId: null }]
      } catch (e) {
        return [{ id: 'default', attachedChartId: null }]
      }
    }
    return [{ id: 'default', attachedChartId: null }]
  })

  // Save controllers to localStorage
  useEffect(() => {
    localStorage.setItem('floatingTradeControllers', JSON.stringify(controllers))
  }, [controllers])

  // Handle duplication
  const duplicateController = useCallback((config) => {
    const newId = `controller_${Date.now()}`
    
    // If isStuck is true, calculate position that doesn't overlap with existing stuck controllers
    let position = config.position || { x: 100, y: 100 }
    if (config.isStuck) {
      const existingControllers = document.querySelectorAll('.floating-trade-controller.stuck')
      const controllerWidth = 300
      const controllerHeight = 400
      const spacing = 20
      
      // Start from default position (bottom right)
      let newX = window.innerWidth - 350
      let newY = 100
      
      // Find a position that doesn't overlap
      if (existingControllers.length > 0) {
        let foundPosition = false
        // Try positions from right to left, top to bottom
        for (let xOffset = 0; xOffset < 500 && !foundPosition; xOffset += controllerWidth + spacing) {
          for (let yOffset = 0; yOffset < window.innerHeight - 200 && !foundPosition; yOffset += controllerHeight + spacing) {
            const testX = window.innerWidth - 350 - xOffset
            const testY = 100 + yOffset
            
            // Check if this position overlaps with any existing stuck controller
            let overlaps = false
            existingControllers.forEach(controller => {
              const rect = controller.getBoundingClientRect()
              if (testX < rect.right && testX + controllerWidth > rect.left &&
                  testY < rect.bottom && testY + controllerHeight > rect.top) {
                overlaps = true
              }
            })
            
            if (!overlaps) {
              newX = testX
              newY = testY
              foundPosition = true
            }
          }
        }
      }
      position = { x: newX, y: newY }
    }
    
    const newController = {
      id: newId,
      attachedChartId: config.attachedChartId || null,
      position: position,
      symbol: config.symbol || '',
      volume: config.volume || 0.01,
      isStuck: config.isStuck || false
    }
    
    // Save the controller state to localStorage immediately, including the symbol
    localStorage.setItem(`floatingTradeController_${newId}`, JSON.stringify({
      visible: true,
      collapsed: false,
      position: position,
      stuck: config.isStuck || false,
      symbol: config.symbol || '',
      volume: config.volume || 0.01
    }))
    
    setControllers(prev => [...prev, newController])
  }, [])

  // Handle close individual controller
  const closeController = useCallback((controllerId) => {
    setControllers(prev => {
      const filtered = prev.filter(c => c.id !== controllerId)
      // Don't allow closing the last controller if it's the default one
      if (filtered.length === 0) {
        return prev
      }
      // Remove localStorage entry for closed controller
      localStorage.removeItem(`floatingTradeController_${controllerId}`)
      return filtered
    })
  }, [])

  // Handle close all controllers
  const closeAllControllers = useCallback(() => {
    controllers.forEach(controller => {
      localStorage.removeItem(`floatingTradeController_${controller.id}`)
    })
    // Keep at least one default controller
    setControllers([{ id: 'default', attachedChartId: null }])
  }, [controllers])

  // Expose functions globally
  useEffect(() => {
    window.duplicateTradeController = duplicateController
    window.closeTradeController = closeController
    window.closeAllTradeControllers = closeAllControllers
    return () => {
      delete window.duplicateTradeController
      delete window.closeTradeController
      delete window.closeAllTradeControllers
    }
  }, [duplicateController, closeController, closeAllControllers])

  return (
    <>
      {controllers.map(controller => {
        // Load controller state from localStorage to get isStuck and symbol
        const savedState = localStorage.getItem(`floatingTradeController_${controller.id}`)
        let isStuck = controller.isStuck || false
        let initialSymbol = controller.symbol || ''
        if (savedState) {
          try {
            const parsed = JSON.parse(savedState)
            isStuck = parsed.stuck === true || controller.isStuck || false
            // Use symbol from localStorage if available, otherwise use from controller config
            initialSymbol = parsed.symbol || controller.symbol || ''
          } catch (e) {
            // Ignore parse errors
          }
        }
        
        return (
          <FloatingTradeController
            key={controller.id}
            accountId={accountId}
            accountInfo={accountInfo}
            currentPrice={currentPrice}
            trades={trades}
            activeTab={activeTab}
            controllerId={controller.id}
            attachedChartId={controller.attachedChartId}
            isStuck={isStuck}
            initialSymbol={initialSymbol}
            onRefresh={onRefresh}
            onClose={() => closeController(controller.id)}
          />
        )
      })}
    </>
  )
}

export default FloatingTradeControllers

