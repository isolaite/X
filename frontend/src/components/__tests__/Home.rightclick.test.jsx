import React from 'react'
import { render, fireEvent } from '@testing-library/react'
import { describe, it, expect, beforeEach, vi } from 'vitest'
import Home from '../Home'

describe('Home S/L & T/P quick-click behavior', () => {
  beforeEach(() => {
    // Reset local storage and global cache
    localStorage.removeItem('slTpDisplayMode')
    localStorage.removeItem('slTpIncrement')
    window.__localSlTpCache = {}
  })

  it('right-click TP in currency mode uses current profit + increment to compute price', async () => {
    localStorage.setItem('slTpDisplayMode', 'currency')
    localStorage.setItem('slTpIncrement', '5')

    const trade = {
      ticket: 12345,
      volume: 0.01,
      direction: 'BUY',
      price_open: 100.0,
      profit: 10.0,
      sl: null,
      tp: null
    }

    const { findByText } = render(<Home trades={[trade]} accountId={'test'} />)

    const tpButton = await findByText('Set TP')

    // Simulate right-click / context menu
    fireEvent.contextMenu(tpButton)

    // Expected: profitToPrice(trade, profit + increment)
    const desiredProfit = (parseFloat(trade.profit) || 0) + 5
    const priceDiff = desiredProfit / ((trade.volume || 0.01) * 100)
    const expectedPrice = trade.price_open + priceDiff
    const expectedRounded = parseFloat(expectedPrice.toFixed(2))

    const cached = window.__localSlTpCache[trade.ticket]
    expect(cached).toBeDefined()
    expect(cached.tp).toBe(expectedRounded)
  })

  it('right-click SL in currency mode uses current profit - increment to compute price', async () => {
    localStorage.setItem('slTpDisplayMode', 'currency')
    localStorage.setItem('slTpIncrement', '5')

    const trade = {
      ticket: 54321,
      volume: 0.01,
      direction: 'BUY',
      price_open: 100.0,
      profit: 10.0,
      sl: null,
      tp: null
    }

    const { findByText } = render(<Home trades={[trade]} accountId={'test'} />)

    const slButton = await findByText((content, node) => node && node.textContent && node.textContent.includes('SL:'))

    // The SL button is adjacent to a label; find the actual button by text 'Set SL'
    const setSlButton = await findByText('Set SL')

    fireEvent.contextMenu(setSlButton)

    const desiredProfit = (parseFloat(trade.profit) || 0) - 5
    const priceDiff = desiredProfit / ((trade.volume || 0.01) * 100)
    const expectedPrice = trade.price_open - priceDiff
    const expectedRounded = parseFloat(expectedPrice.toFixed(2))

    const cached = window.__localSlTpCache[trade.ticket]
    expect(cached).toBeDefined()
    expect(cached.sl).toBe(expectedRounded)
  })
})