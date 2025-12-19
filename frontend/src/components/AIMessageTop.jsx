import React, { useState, useEffect } from 'react'

function AIMessageTop({ accountId, activeTab, tickerSettings }) {
  const [aiMessage, setAiMessage] = useState('')
  const [isTyping, setIsTyping] = useState(false)
  const [isFullscreen, setIsFullscreen] = useState(false)

  // Mock AI messages
  const mockAiMessages = [
    "Hello! Welcome to XADXAI. I'm here to help you with your trading.",
    "Market conditions look stable. No immediate risks detected.",
    "Your account balance is healthy. Ready to trade when you are!",
    "XAUUSD is showing bullish momentum. Consider monitoring closely.",
    "All systems operational. Your trading bot is ready.",
    "Remember to set stop losses for risk management.",
  ]

  // AI typing animation effect
  useEffect(() => {
    if (!accountId) {
      setAiMessage('')
      setIsTyping(false)
      return
    }

    let typingIntervalId = null
    let cycleTimeoutId = null
    let initialTimeoutId = null
    let isMounted = true
    let isTypingMessage = false // Flag to prevent multiple messages typing at once

    const typeMessage = (message, callback) => {
      if (!isMounted || isTypingMessage) return // Prevent if already typing
      
      isTypingMessage = true

      // Clear any existing interval first
      if (typingIntervalId) {
        clearInterval(typingIntervalId)
        typingIntervalId = null
      }

      setIsTyping(true)
      setAiMessage('')
      let currentIndex = 0

      typingIntervalId = setInterval(() => {
        if (!isMounted) {
          if (typingIntervalId) {
            clearInterval(typingIntervalId)
            typingIntervalId = null
          }
          isTypingMessage = false
          return
        }

        if (currentIndex < message.length) {
          setAiMessage(message.substring(0, currentIndex + 1))
          currentIndex++
        } else {
          if (typingIntervalId) {
            clearInterval(typingIntervalId)
            typingIntervalId = null
          }
          isTypingMessage = false
          if (isMounted) {
            setIsTyping(false)
            if (callback) callback()
          }
        }
      }, 80) // Typing speed - 80ms per character
    }

    // Show first message after a short delay
    initialTimeoutId = setTimeout(() => {
      if (!isMounted) return
      typeMessage(mockAiMessages[0], () => {
        if (!isMounted) return
        
        // After first message completes, cycle through messages
        let messageIndex = 1
        const cycleMessages = () => {
          if (!isMounted) return
          
          // Clear any existing cycle timeout
          if (cycleTimeoutId) {
            clearTimeout(cycleTimeoutId)
            cycleTimeoutId = null
          }
          
          cycleTimeoutId = setTimeout(() => {
            if (!isMounted) return
            
            if (messageIndex < mockAiMessages.length) {
              typeMessage(mockAiMessages[messageIndex], () => {
                if (!isMounted) return
                messageIndex = (messageIndex + 1) % mockAiMessages.length
                cycleMessages()
              })
            } else {
              messageIndex = 0
              cycleMessages()
            }
          }, 5000) // Wait 5 seconds before showing next message
        }
        cycleMessages()
      })
    }, 1000) // Initial 1 second delay

    return () => {
      isMounted = false
      isTypingMessage = false
      if (typingIntervalId) {
        clearInterval(typingIntervalId)
        typingIntervalId = null
      }
      if (cycleTimeoutId) {
        clearTimeout(cycleTimeoutId)
        cycleTimeoutId = null
      }
      if (initialTimeoutId) {
        clearTimeout(initialTimeoutId)
        initialTimeoutId = null
      }
    }
  }, [accountId])

  // Check for fullscreen charts when on Charts page
  useEffect(() => {
    if (activeTab !== 'Charts') {
      setIsFullscreen(false)
      return
    }

    const checkFullscreen = () => {
      const fullscreenChart = document.querySelector('.chart-wrapper.fullscreen')
      setIsFullscreen(!!fullscreenChart)
    }

    // Check initially
    checkFullscreen()

    // Listen for fullscreen changes
    const observer = new MutationObserver(checkFullscreen)
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ['class']
    })

    // Also check on window resize
    window.addEventListener('resize', checkFullscreen)

    return () => {
      observer.disconnect()
      window.removeEventListener('resize', checkFullscreen)
    }
  }, [activeTab])

  if (!accountId) return null

  const isFullscreenMode = isFullscreen && activeTab === 'Charts'

  const isSmallScreen = window.innerWidth <= 1400
  
  return (
    <div className={`ai-message-top-container ${isFullscreenMode ? 'fullscreen-overlay' : ''} ${isFullscreenMode && isSmallScreen ? 'fullscreen-chart-small' : ''}`}>
      <div className={`ai-message ${isFullscreenMode ? 'ai-message-white' : ''}`}>
        {aiMessage}
        {isTyping && <span className={`ai-cursor ${isFullscreenMode ? 'ai-cursor-white' : ''}`}>|</span>}
      </div>
    </div>
  )
}

export default AIMessageTop

