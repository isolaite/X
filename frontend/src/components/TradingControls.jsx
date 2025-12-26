import React, { useState } from 'react';
import { api } from '../api';

function TradingControls({ accountId, currentPrice, onTrade }) {
  const [volume, setVolume] = useState(0.01);

  const handleBuy = async () => {
    try {
      await api.manualBuy(accountId, volume);
      if (onTrade) onTrade();
    } catch (error) {
      console.error('Failed to place BUY order:', error);
    }
  };

  const handleSell = async () => {
    try {
      await api.manualSell(accountId, volume);
      if (onTrade) onTrade();
    } catch (error) {
      console.error('Failed to place SELL order:', error);
    }
  };

  const handleCloseBuys = async () => {
    try {
      await api.manualCloseBuys(accountId);
      if (onTrade) onTrade();
    } catch (error) {
      console.error('Failed to close buys:', error);
    }
  };

  const handleCloseSells = async () => {
    try {
      await api.manualCloseSells(accountId);
      if (onTrade) onTrade();
    } catch (error) {
      console.error('Failed to close sells:', error);
    }
  };

  const handleCloseAll = async () => {
    try {
      await api.manualCloseAll(accountId);
      if (onTrade) onTrade();
    } catch (error) {
      console.error('Failed to close all:', error);
    }
  };

  const bidPrice = currentPrice ? (currentPrice - 0.1).toFixed(2) : '4299.72';
  const askPrice = currentPrice ? (currentPrice + 0.1).toFixed(2) : '4300.12';

  return (
    <div className="trading-controls-bar">
      <div className="trading-price sell-price">
        <div className="price-label">SELL</div>
        <div className="price-value">{bidPrice}</div>
      </div>
      
      <div className="trading-volume">
        <button 
          className="volume-btn" 
          onClick={() => setVolume(Math.max(0.01, volume - 0.01))}
        >
          ▼
        </button>
        <div className="volume-display">{volume.toFixed(2)}</div>
        <button 
          className="volume-btn" 
          onClick={() => setVolume(Math.min(50, volume + 0.01))}
        >
          ▲
        </button>
      </div>

      <div className="trading-actions">
        <button className="trade-btn buy-btn" onClick={handleBuy}>
          BUY
        </button>
        <div className="trading-price buy-price">
          <div className="price-value">{askPrice}</div>
        </div>
      </div>

      <div className="trade-actions">
        <button className="action-btn close-sells trade-action-large" onClick={handleCloseSells}>
          Close Sells
        </button>
        <div className="trade-actions-middle">
          <button className="action-btn use-step trade-action-small">Use Step</button>
          <button className="action-btn close-all trade-action-small" onClick={handleCloseAll}>
            Close ALL
          </button>
        </div>
        <button className="action-btn close-buys trade-action-large" onClick={handleCloseBuys}>
          Close Buys
        </button>
      </div>
    </div>
  );
}

export default TradingControls;
