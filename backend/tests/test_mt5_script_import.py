def test_mt5_script_has_main_callable():
    # Ensure the MT5 diagnostic script can be imported and exposes a callable main() function
    import importlib
    mod = importlib.import_module('backend.scripts.test_mt5_connection')
    assert hasattr(mod, 'main') and callable(mod.main)
