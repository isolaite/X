import pytest

@pytest.fixture
def adapter():
    """Provide a CTraderAdapter instance for tests, or skip if not available."""
    try:
        import logging
        from core.ctrader_adapter import CTraderAdapter
        adapter = CTraderAdapter('9726908', '', 'cTrader demo', logging.getLogger(__name__))
        return adapter
    except Exception as e:
        pytest.skip(f"CTraderAdapter not available or could not be instantiated: {e}")
