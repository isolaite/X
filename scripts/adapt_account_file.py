"""
Script to help adapt account files from PRINCESS_LIVE to manipulai.
This script performs automated replacements for common MT5 → BrokerAdapter patterns.
"""
import re
import sys
from pathlib import Path


def adapt_account_file(source_path: Path, target_path: Path):
    """Adapt an account file from MT5 to BrokerAdapter."""
    print(f"Adapting {source_path} → {target_path}")
    
    with open(source_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    original_content = content
    
    # 1. Update imports
    content = re.sub(
        r'import MetaTrader5 as mt5',
        'from core.broker_adapter import BrokerAdapter, OrderDirection',
        content
    )
    
    # 2. Update constructor signature
    content = re.sub(
        r'def __init__\(self, mt5_connection,',
        'def __init__(self, broker_adapter: BrokerAdapter,',
        content
    )
    
    # 3. Replace self.mt5 = mt5_connection
    content = re.sub(
        r'self\.mt5 = mt5_connection',
        'self.broker = broker_adapter',
        content
    )
    
    # 4. Replace DEFAULT_CONFIG timeframe constants
    timeframe_replacements = [
        (r'mt5\.TIMEFRAME_M1', '"M1"'),
        (r'mt5\.TIMEFRAME_M5', '"M5"'),
        (r'mt5\.TIMEFRAME_M15', '"M15"'),
        (r'mt5\.TIMEFRAME_M30', '"M30"'),
        (r'mt5\.TIMEFRAME_H1', '"H1"'),
        (r'mt5\.TIMEFRAME_H4', '"H4"'),
        (r'mt5\.TIMEFRAME_D1', '"D1"'),
        (r'mt5\.TIMEFRAME_W1', '"W1"'),
        (r'mt5\.TIMEFRAME_MN1', '"MN1"'),
    ]
    for pattern, replacement in timeframe_replacements:
        content = re.sub(pattern, replacement, content)
    
    # 5. Replace MT5 method calls
    method_replacements = [
        (r'self\.mt5\.account_info\(\)', 'self.broker.get_account_info()'),
        (r'self\.mt5\.symbol_info\(([^)]+)\)', r'self.broker.get_symbol_info(\1)'),
        (r'self\.mt5\.symbol_info_tick\(([^)]+)\)', r'self.broker.get_tick(\1)'),
        (r'self\.mt5\.copy_rates_from_pos\(([^)]+)\)', r'self.broker.get_rates(\1)'),
        (r'self\.mt5\.positions_get\(([^)]*)\)', r'self.broker.get_positions(\1)'),
        (r'self\.mt5\.order_send\(([^)]+)\)', r'self.broker.place_order(\1)'),
    ]
    for pattern, replacement in method_replacements:
        content = re.sub(pattern, replacement, content)
    
    # 6. Replace position type constants
    content = re.sub(r'mt5\.POSITION_TYPE_BUY', '0', content)
    content = re.sub(r'mt5\.POSITION_TYPE_SELL', '1', content)
    content = re.sub(r'mt5\.ORDER_TYPE_BUY', 'OrderDirection.BUY', content)
    content = re.sub(r'mt5\.ORDER_TYPE_SELL', 'OrderDirection.SELL', content)
    
    # 7. Update RiskManager and PositionManager initialization
    content = re.sub(
        r'RiskManager\(mt5_connection,',
        'RiskManager(broker_adapter,',
        content
    )
    content = re.sub(
        r'PositionManager\(mt5_connection,',
        'PositionManager(broker_adapter,',
        content
    )
    content = re.sub(
        r'StrategyComponentManager\(mt5_connection,',
        'StrategyComponentManager(broker_adapter,',
        content
    )
    
    # 8. Update path imports (if needed)
    # The path setup should work as-is, but we can adjust if needed
    
    # 9. Add comment at top
    header_comment = """# ADAPTED FOR MANIPULAI - Uses BrokerAdapter instead of direct MT5
# Original file adapted from PRINCESS_LIVE
# Key changes:
# - Uses broker_adapter: BrokerAdapter instead of mt5_connection
# - Replaced all MT5 calls with broker adapter methods
# - Updated DEFAULT_CONFIG timeframe constants to strings
# - Updated position type checks (0=BUY, 1=SELL)

"""
    
    # Only add header if not already present
    if "# ADAPTED FOR MANIPULAI" not in content:
        # Find first non-comment line
        lines = content.split('\n')
        insert_pos = 0
        for i, line in enumerate(lines):
            if line.strip() and not line.strip().startswith('#'):
                insert_pos = i
                break
        lines.insert(insert_pos, header_comment.strip())
        content = '\n'.join(lines)
    
    # Write adapted file
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with open(target_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    # Count changes
    changes = sum(1 for a, b in zip(original_content.split('\n'), content.split('\n')) if a != b)
    print(f"✓ Adapted file written to {target_path}")
    print(f"  {changes} lines changed")
    
    # Print manual review checklist
    print("\n⚠️  MANUAL REVIEW REQUIRED:")
    print("  1. Check all self.mt5.* calls were replaced")
    print("  2. Verify timeframe strings in DEFAULT_CONFIG")
    print("  3. Check position type comparisons (0=BUY, 1=SELL)")
    print("  4. Verify order placement logic (may need manual adjustment)")
    print("  5. Check any remaining mt5.* references")
    print("  6. Test with: python strategy_runner.py --logic accounts/52635956/52635956 --env .env --symbol XAUUSD")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python adapt_account_file.py <source_file> <target_file>")
        print("Example: python adapt_account_file.py ../PRINCESS_LIVE/accounts/52635956/52635956.py accounts/52635956/52635956.py")
        sys.exit(1)
    
    source = Path(sys.argv[1])
    target = Path(sys.argv[2])
    
    if not source.exists():
        print(f"Error: Source file not found: {source}")
        sys.exit(1)
    
    adapt_account_file(source, target)

