"""
Bot bridge for Manipulai.
Registry that allows backend to access running bot instances.
"""
from typing import Dict, Any, List, Optional

registry: Dict[str, Any] = {}
_controller: Optional[Any] = None


def register_bot(account_id: str, bot: Any):
    """Register a bot instance."""
    registry[account_id] = bot


def register_controller(controller: Any):
    """Register the controller instance."""
    global _controller
    _controller = controller


def get_controller() -> Optional[Any]:
    """Get the controller instance."""
    return _controller


def list_accounts() -> List[str]:
    """List all registered account IDs."""
    return list(registry.keys())


def get_bot(account_id: str) -> Optional[Any]:
    """Get bot instance by account ID."""
    return registry.get(account_id)

