# OAuth Timezone-Aware Datetime Fix

## Issue
The OAuth token expiration checks were failing due to timezone-aware vs timezone-naive datetime comparisons. When `token_expires_at` comes from the database, it might be timezone-naive, but we were comparing it with timezone-aware `datetime.now(timezone.utc)`.

## Root Cause
Python raises a `TypeError` when trying to perform arithmetic operations between timezone-aware and timezone-naive datetimes:
- `datetime.now(timezone.utc)` returns timezone-aware datetime
- `token_expires_at` from database might be timezone-naive
- `token_expires_at - buffer_time` and `token_expires_at - now` operations would fail

## Files Fixed

### 1. `core/ctrader_oauth_manager.py`
**Location:** `is_token_expired()` method (lines 346-369)

**Problem:** Direct comparison between timezone-aware `current_time` and potentially naive `token_expires_at`

**Solution:** Added timezone-aware check before comparison:
```python
# Make token_expires_at timezone-aware if it's naive
if token_expires_at.tzinfo is None:
    token_expires_at = token_expires_at.replace(tzinfo=timezone.utc)
```

### 2. `backend/app.py`
**Location:** OAuth status endpoint (lines 2674-2689)

**Problem:** Time calculation between timezone-aware `now` and potentially naive `token_expires_at`

**Solution:** Added timezone-aware check before time calculation:
```python
# Ensure token_expires_at is timezone-aware if it's naive
if hasattr(token_expires_at, 'tzinfo') and token_expires_at.tzinfo is None:
    token_expires_at = token_expires_at.replace(tzinfo=timezone.utc)
```

## Code Changes Summary

### Before (Broken):
```python
def is_token_expired(self, token_expires_at: Optional[datetime], buffer_minutes: int = 5) -> bool:
    if not token_expires_at:
        return True
    
    buffer_time = timedelta(minutes=buffer_minutes)
    expiry_with_buffer = token_expires_at - buffer_time  # ❌ Fails if token_expires_at is naive
    
    current_time = datetime.now(timezone.utc)  # Timezone-aware
    return current_time >= expiry_with_buffer  # ❌ TypeError: can't compare naive and aware
```

### After (Fixed):
```python
def is_token_expired(self, token_expires_at: Optional[datetime], buffer_minutes: int = 5) -> bool:
    if not token_expires_at:
        return True
    
    # Ensure both datetimes are timezone-aware for comparison
    buffer_time = timedelta(minutes=buffer_minutes)
    
    # Make token_expires_at timezone-aware if it's naive
    if token_expires_at.tzinfo is None:
        token_expires_at = token_expires_at.replace(tzinfo=timezone.utc)
    
    expiry_with_buffer = token_expires_at - buffer_time  # ✅ Both are timezone-aware
    
    # Use timezone-aware datetime for comparison
    current_time = datetime.now(timezone.utc)  # Timezone-aware
    return current_time >= expiry_with_buffer  # ✅ Both are timezone-aware
```

## Impact
- ✅ OAuth token expiration checks now work correctly regardless of database timezone format
- ✅ Time calculations for token status are accurate
- ✅ No more `TypeError` exceptions in OAuth status checks
- ✅ Backward compatibility maintained - handles both naive and aware datetimes from database

## Testing
The fix handles both scenarios:
1. **Database returns timezone-aware datetime**: Uses as-is
2. **Database returns timezone-naive datetime**: Converts to UTC timezone-aware before comparison

This ensures consistent behavior regardless of how the database stores timestamps.