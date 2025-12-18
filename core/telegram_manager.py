"""
Telegram Integration - Simple alert sender for manipulai.
Provides a lightweight TelegramIntegration class for sending alerts.
"""
import logging
import httpx
from typing import Optional

logger = logging.getLogger(__name__)


class TelegramIntegration:
    """
    Simple Telegram integration for sending alerts.
    Uses HTTP API instead of full bot framework for lightweight operation.
    """
    
    def __init__(self, token: str, chat_id: str, logger: Optional[logging.Logger] = None):
        """
        Initialize Telegram integration.
        
        Args:
            token: Telegram bot token
            chat_id: Telegram chat ID to send messages to
            logger: Optional logger instance
        """
        self.token = token
        self.chat_id = chat_id
        self.logger = logger or logging.getLogger(__name__)
        self.api_url = f"https://api.telegram.org/bot{token}/sendMessage"
        
        if not token or not chat_id:
            self.logger.debug("Telegram token or chat_id not provided - Telegram alerts will be disabled")
        else:
            self.logger.info("TelegramIntegration initialized")
    
    def send_alert(self, message: str, disable_notification: bool = True):
        """
        Send an alert message to Telegram.
        
        Args:
            message: Message text to send
            disable_notification: Whether to disable notification sound (default: True)
        """
        if not self.token or not self.chat_id:
            return
        
        try:
            response = httpx.post(
                self.api_url,
                json={
                    "chat_id": self.chat_id,
                    "text": message,
                    "disable_notification": disable_notification
                },
                timeout=5.0
            )
            response.raise_for_status()
        except Exception as e:
            self.logger.warning(f"Failed to send Telegram alert: {e}")


# For backward compatibility with PRINCESS_LIVE
# The strategy_runner.py might import start_telegram_listener
def start_telegram_listener(token: str, chat_id: str, logic_bot_instance, db_manager):
    """
    Placeholder for Telegram bot listener (not implemented in manipulai).
    In manipulai, we use the web UI instead of Telegram bot commands.
    """
    logger.info("Telegram bot listener not implemented in manipulai - use web UI instead")
    return None

