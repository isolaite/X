"""
Economic Events Component
Monitors economic calendar events and provides trade signals based on actual vs forecast data.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple, Dict, Any
import logging


class EconomicEventComponent:
    """
    Monitors economic events and generates trading signals based on:
    - Actual vs Forecast data deviations
    - Event impact level (high/medium/low)
    - Time since event release
    """
    
    # Configuration
    POST_EVENT_WINDOW_MINUTES = 30  # How long after release to consider event "active"
    PRE_EVENT_PAUSE_MINUTES = 5     # Pause trading X minutes before high-impact events
    
    # Confidence thresholds for volume scaling
    CONFIDENCE_THRESHOLDS = {
        'extreme': 80,   # 80%+ confidence = 3x volume
        'high': 60,      # 60-80% confidence = 2x volume
        'medium': 40,    # 40-60% confidence = 1.5x volume
        'low': 20,       # 20-40% confidence = 1x volume (normal)
    }
    
    # Impact weights for scoring
    IMPACT_WEIGHTS = {
        'high': 3,
        'medium': 2,
        'low': 1
    }
    
    def __init__(self, db_manager, logger: logging.Logger):
        self.db = db_manager
        self.logger = logger
        self.enabled = True
        
        # Cache
        self._last_event_check = None
        self._cached_events = []
        self._cached_rules = {}
        self._cache_duration = timedelta(minutes=1)  # Refresh cache every minute
        
    def set_enabled(self, enabled: bool):
        """Enable or disable this component."""
        self.enabled = enabled
    
    def is_enabled(self) -> bool:
        """Check if component is enabled."""
        return self.enabled
        
    def _fetch_recent_events(self) -> list:
        """Fetch economic events from the last hour and next hour."""
        try:
            now = datetime.now(timezone.utc)
            from_time = (now - timedelta(hours=1)).isoformat()
            to_time = (now + timedelta(hours=1)).isoformat()
            
            response = self.db.table('economic_events') \
                .select('*') \
                .gte('event_time', from_time) \
                .lte('event_time', to_time) \
                .execute()
            
            return response.data if response.data else []
        except Exception as e:
            self.logger.error(f"Error fetching economic events: {e}")
            return []
    
    def _fetch_event_rules(self) -> dict:
        """Fetch event rules that define impact direction."""
        try:
            response = self.db.table('event_rules').select('*').execute()
            
            if not response.data:
                return {}
            
            rules = {}
            for rule in response.data:
                if rule and isinstance(rule, dict):
                    event_name = rule.get('event_name')
                    impact_direction = rule.get('impact_direction')
                    if event_name and impact_direction is not None:
                        rules[event_name] = {
                            'direction': impact_direction,
                            'country': rule.get('country'),
                            'description': rule.get('description')
                        }
            return rules
        except Exception as e:
            self.logger.error(f"Error fetching event rules: {e}")
            return {}
    
    def _refresh_cache(self):
        """Refresh the event cache if needed."""
        now = datetime.now(timezone.utc)
        if self._last_event_check and (now - self._last_event_check) < self._cache_duration:
            return
        
        self._cached_events = self._fetch_recent_events()
        self._cached_rules = self._fetch_event_rules()
        self._last_event_check = now
        
    def _parse_numeric_value(self, value) -> Optional[float]:
        """Parse a value like '150K', '2.5%', '-0.3' into a float."""
        if value is None:
            return None
        
        try:
            if isinstance(value, (int, float)):
                return float(value)
            
            # Handle string values
            value_str = str(value).strip()
            if not value_str or value_str.lower() in ('', 'nan', 'none', 'null'):
                return None
            
            # Remove % and other common suffixes
            value_str = value_str.replace('%', '').replace(',', '')
            
            # Handle K (thousands), M (millions), B (billions)
            multiplier = 1
            if value_str.endswith('K'):
                multiplier = 1000
                value_str = value_str[:-1]
            elif value_str.endswith('M'):
                multiplier = 1000000
                value_str = value_str[:-1]
            elif value_str.endswith('B'):
                multiplier = 1000000000
                value_str = value_str[:-1]
            
            return float(value_str) * multiplier
        except (ValueError, TypeError):
            return None
    
    def get_economic_signal(self) -> Optional[Dict[str, Any]]:
        """
        Analyze recent economic events and return a trade signal.
        
        Returns:
            Dict with keys:
            - direction: 'BUY' or 'SELL' or None
            - confidence: 0-100 score
            - volume_multiplier: 1.0-3.0 based on confidence
            - events: list of event names that contributed
            - reason: human-readable explanation
        """
        if not self.enabled:
            return None
        
        self._refresh_cache()
        
        if not self._cached_events or not self._cached_rules:
            return None
        
        now = datetime.now(timezone.utc)
        
        # Find "live" events (released within the window)
        live_events = []
        for event in self._cached_events:
            event_time_str = event.get('event_time')
            if not event_time_str:
                continue
            
            try:
                # Parse the event time
                if isinstance(event_time_str, str):
                    event_time = datetime.fromisoformat(event_time_str.replace('Z', '+00:00'))
                else:
                    event_time = event_time_str
                
                if event_time.tzinfo is None:
                    event_time = event_time.replace(tzinfo=timezone.utc)
                
                # Check if event is within the active window
                minutes_since_event = (now - event_time).total_seconds() / 60
                
                # Only consider events that have been released (actual data exists)
                actual = event.get('actual')
                if actual and 0 <= minutes_since_event <= self.POST_EVENT_WINDOW_MINUTES:
                    event['minutes_since'] = minutes_since_event
                    event['event_time_dt'] = event_time
                    live_events.append(event)
                    
            except Exception as e:
                self.logger.debug(f"Error parsing event time: {e}")
                continue
        
        if not live_events:
            return None
        
        # Score the events
        total_bullish_score = 0.0
        total_bearish_score = 0.0
        max_possible_score = 0.0
        event_details = []
        
        for event in live_events:
            event_name = event.get('event_name', '')
            impact = event.get('impact', 'medium').lower()
            actual = self._parse_numeric_value(event.get('actual'))
            forecast = self._parse_numeric_value(event.get('forecast'))
            previous = self._parse_numeric_value(event.get('previous'))
            
            # Get rule for this event
            rule = self._cached_rules.get(event_name)
            if not rule:
                # Try partial match
                for rule_name, rule_data in self._cached_rules.items():
                    if rule_name.lower() in event_name.lower() or event_name.lower() in rule_name.lower():
                        rule = rule_data
                        break
            
            if not rule or actual is None:
                continue
            
            # Calculate surprise factor
            reference = forecast if forecast is not None else previous
            if reference is None or reference == 0:
                continue
            
            surprise = (actual - reference) / abs(reference)
            weight = self.IMPACT_WEIGHTS.get(impact, 1)
            impact_direction = rule.get('direction', 1)  # 1 = positive surprise is bullish for USD
            
            # Time decay - more recent events have stronger impact
            minutes_since = event.get('minutes_since', 0)
            time_decay = max(0.3, 1 - (minutes_since / self.POST_EVENT_WINDOW_MINUTES))
            
            # Calculate score contribution
            score_contribution = abs(surprise) * weight * time_decay * 100
            
            # Determine direction
            # For XAUUSD: USD strength = Gold bearish, USD weakness = Gold bullish
            # impact_direction: +1 means higher actual is good for USD (bearish gold)
            #                   -1 means higher actual is bad for USD (bullish gold)
            if surprise > 0:
                # Actual better than expected
                if impact_direction > 0:
                    # Good for USD = bearish for gold
                    total_bearish_score += score_contribution
                else:
                    # Bad for USD = bullish for gold
                    total_bullish_score += score_contribution
            else:
                # Actual worse than expected
                if impact_direction > 0:
                    # Bad for USD = bullish for gold
                    total_bullish_score += score_contribution
                else:
                    # Good for USD = bearish for gold
                    total_bearish_score += score_contribution
            
            max_possible_score += weight * 100
            
            direction_str = "BULLISH" if (surprise > 0 and impact_direction < 0) or (surprise < 0 and impact_direction > 0) else "BEARISH"
            event_details.append({
                'name': event_name,
                'actual': actual,
                'forecast': forecast,
                'surprise': f"{surprise:+.2%}",
                'direction': direction_str,
                'weight': weight
            })
            
            self.logger.info(
                f"📊 Economic Event: {event_name} | Actual: {actual} vs Forecast: {forecast} | "
                f"Surprise: {surprise:+.2%} | Impact: {impact} | Signal: {direction_str} Gold"
            )
        
        if max_possible_score == 0:
            return None
        
        # Calculate final direction and confidence
        net_score = total_bullish_score - total_bearish_score
        confidence = min(100, (abs(net_score) / max_possible_score) * 100)
        
        # Determine direction
        if abs(net_score) < 10:  # Neutral zone
            return None
        
        direction = 'BUY' if net_score > 0 else 'SELL'
        
        # Calculate volume multiplier based on confidence
        if confidence >= self.CONFIDENCE_THRESHOLDS['extreme']:
            volume_multiplier = 3.0
        elif confidence >= self.CONFIDENCE_THRESHOLDS['high']:
            volume_multiplier = 2.0
        elif confidence >= self.CONFIDENCE_THRESHOLDS['medium']:
            volume_multiplier = 1.5
        else:
            volume_multiplier = 1.0
        
        result = {
            'direction': direction,
            'confidence': round(confidence, 1),
            'volume_multiplier': volume_multiplier,
            'events': event_details,
            'reason': f"Economic events signal {direction} with {confidence:.1f}% confidence",
            'bullish_score': total_bullish_score,
            'bearish_score': total_bearish_score
        }
        
        self.logger.critical(
            f"🌍 ECONOMIC EVENT SIGNAL: {direction} GOLD | "
            f"Confidence: {confidence:.1f}% | Volume Mult: {volume_multiplier}x | "
            f"Events: {[e['name'] for e in event_details]}"
        )
        
        return result
    
    def is_high_impact_event_pending(self) -> Tuple[bool, Optional[str]]:
        """
        Check if a high-impact event is about to be released.
        Used to pause normal trading before major releases.
        
        Returns:
            (should_pause: bool, event_name: str or None)
        """
        if not self.enabled:
            return False, None
        
        self._refresh_cache()
        
        now = datetime.now(timezone.utc)
        
        for event in self._cached_events:
            impact = event.get('impact', '').lower()
            if impact != 'high':
                continue
            
            event_time_str = event.get('event_time')
            actual = event.get('actual')
            
            # Only check events that haven't been released yet
            if actual:
                continue
            
            try:
                if isinstance(event_time_str, str):
                    event_time = datetime.fromisoformat(event_time_str.replace('Z', '+00:00'))
                else:
                    event_time = event_time_str
                
                if event_time.tzinfo is None:
                    event_time = event_time.replace(tzinfo=timezone.utc)
                
                minutes_until = (event_time - now).total_seconds() / 60
                
                if 0 <= minutes_until <= self.PRE_EVENT_PAUSE_MINUTES:
                    event_name = event.get('event_name', 'Unknown Event')
                    self.logger.warning(
                        f"⏸️ HIGH-IMPACT EVENT PENDING: '{event_name}' in {minutes_until:.0f} minutes. "
                        f"Pausing normal trading."
                    )
                    return True, event_name
                    
            except Exception as e:
                continue
        
        return False, None
    
    def get_status(self) -> Dict[str, Any]:
        """Get current status of economic events."""
        self._refresh_cache()
        
        now = datetime.now(timezone.utc)
        upcoming = []
        recent = []
        
        for event in self._cached_events:
            event_time_str = event.get('event_time')
            if not event_time_str:
                continue
            
            try:
                if isinstance(event_time_str, str):
                    event_time = datetime.fromisoformat(event_time_str.replace('Z', '+00:00'))
                else:
                    event_time = event_time_str
                
                if event_time > now:
                    upcoming.append({
                        'name': event.get('event_name'),
                        'time': event_time.isoformat(),
                        'impact': event.get('impact'),
                        'forecast': event.get('forecast')
                    })
                else:
                    recent.append({
                        'name': event.get('event_name'),
                        'time': event_time.isoformat(),
                        'impact': event.get('impact'),
                        'actual': event.get('actual'),
                        'forecast': event.get('forecast')
                    })
            except:
                continue
        
        return {
            'enabled': self.enabled,
            'upcoming_events': upcoming[:5],
            'recent_events': recent[:5],
            'rules_loaded': len(self._cached_rules)
        }

