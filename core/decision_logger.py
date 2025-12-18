# core/decision_logger.py
from datetime import datetime, timezone
from typing import Optional
from core.postgres_manager import PostgresManager

class DecisionLogger:
    """
    A helper class to standardize and log trading decisions to a PostgreSQL table.
    Also saves user-friendly messages to bot_messages table.
    """
    def __init__(self, db_manager: PostgresManager, logger, account_id: Optional[str] = None):
        self.db = db_manager
        self.logger = logger
        self.table_name = 'bot_decision_log'
        self.account_id = account_id

    def log(self, symbol: str, decision: str, reason: str, context: dict, related_trade_ticket: Optional[int] = None):
        """
        Logs a single trading decision to the PostgreSQL 'bot_decision_log' table.
        Also saves a user-friendly message to bot_messages table.

        Args:
            symbol (str): The trading symbol (e.g., 'XAUUSD').
            decision (str): The action taken (e.g., 'BUY', 'SELL', 'HOLD', 'REJECT_BUY').
            reason (str): A short explanation for the decision.
            context (dict): A dictionary containing all market data at the time of the decision.
            related_trade_ticket (int, optional): The resulting trade ticket if a trade was placed.
        """
        try:
            log_entry = {
                "timestamp": datetime.now(timezone.utc),
                "symbol": symbol,
                "decision": decision,
                "reason": reason,
                "context": context,
                "related_trade_ticket": related_trade_ticket
            }

            response = self.db.table(self.table_name).insert(log_entry)

            if response.data and len(response.data) > 0:
                self.logger.debug(f"Successfully logged decision: {decision} - {reason}")
            else:
                self.logger.warning(f"Failed to log decision to PostgreSQL. Response: {response}")
            
            # Also save a user-friendly message to bot_messages
            self._save_bot_message(decision, symbol, reason, related_trade_ticket)
        except Exception as e:
            # Gracefully handle missing table - schema may not exist yet
            error_str = str(e)
            if 'does not exist' in error_str or 'relation' in error_str.lower():
                self.logger.debug(f"Decision log table not found (schema may need migration). Decision not logged: {decision} - {reason}")
                return
            self.logger.error(f"Error logging decision to PostgreSQL: {e}", exc_info=True)
    
    def _save_bot_message(self, decision: str, symbol: str, reason: str, trade_ticket: Optional[int] = None):
        """Save a user-friendly message to bot_messages table."""
        if not self.account_id:
            return
        
        try:
            # Create user-friendly message
            if decision in ['BUY', 'SELL']:
                message = f"{decision} signal for {symbol}: {reason}"
                if trade_ticket:
                    message += f" (Ticket: {trade_ticket})"
                message_type = 'success'
                level = 'INFO'
            elif decision in ['HOLD', 'REJECT_BUY', 'REJECT_SELL']:
                message = f"{decision} for {symbol}: {reason}"
                message_type = 'info'
                level = 'INFO'
            elif decision in ['CLOSE', 'CLOSE_ALL']:
                message = f"Closed {symbol} position: {reason}"
                if trade_ticket:
                    message += f" (Ticket: {trade_ticket})"
                message_type = 'info'
                level = 'INFO'
            else:
                message = f"{decision} for {symbol}: {reason}"
                message_type = 'info'
                level = 'INFO'
            
            # Save to bot_messages table
            message_entry = {
                "account_id": self.account_id,
                "message": message,
                "message_type": message_type,
                "level": level
            }
            
            # Use direct SQL since bot_messages is in trade_control schema
            try:
                from backend.db_pool import get_db_connection, USE_POOL
                if USE_POOL:
                    with get_db_connection() as conn:
                        with conn.cursor() as cur:
                            cur.execute("""
                                INSERT INTO trade_control.bot_messages (account_id, message, message_type, level, created_at)
                                VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                            """, (self.account_id, message, message_type, level))
                            conn.commit()
            except Exception as e:
                # Don't fail if bot_messages table doesn't exist
                self.logger.debug(f"Could not save bot message: {e}")
        except Exception as e:
            self.logger.debug(f"Error saving bot message: {e}")
