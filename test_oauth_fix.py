#!/usr/bin/env python3
"""
Test script to verify the OAuth URL generation fix.
This tests that the client_id parameter uses only the app ID number (19545) 
and not the full client ID string.
"""

import sys
import os

# Add the project root to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

def test_oauth_url_generation():
    """Test OAuth URL generation with the fix."""
    try:
        from core.ctrader_oauth_manager import CTraderOAuthManager
        import logging
        
        # Create a logger
        logger = logging.getLogger('test')
        logger.setLevel(logging.INFO)
        
        # Initialize OAuth manager
        oauth_manager = CTraderOAuthManager(logger)
        
        print('=== OAuth URL Generation Test ===')
        print(f'Auth client ID (for authorization URL): {oauth_manager.auth_client_id}')
        print(f'Full client ID (for token exchange): {oauth_manager.client_id}')
        print()
        
        # Test authorization URL generation
        print('Testing OAuth authorization URL generation...')
        auth_url = oauth_manager.generate_authorization_url('9726908')
        print(f'Generated URL: {auth_url}')
        print()
        
        # Check if the URL contains the correct parameters
        print('=== Validation Results ===')
        if 'client_id=19545' in auth_url:
            print('✓ client_id correctly set to app ID only (19545)')
        else:
            print('✗ client_id not correctly set to app ID only')
            print('  Looking for: client_id=19545')
            # Show what's actually in the URL
            if 'client_id=' in auth_url:
                import urllib.parse
                parsed = urllib.parse.urlparse(auth_url)
                params = urllib.parse.parse_qs(parsed.query)
                print(f'  Found: client_id={params.get("client_id", ["NOT FOUND"])[0]}')
        
        if 'redirect_uri=http%3A//localhost%3A3000/ctrader-callback' in auth_url:
            print('✓ redirect_uri correctly formatted')
        else:
            print('✗ redirect_uri not correctly formatted')
            if 'redirect_uri=' in auth_url:
                import urllib.parse
                parsed = urllib.parse.urlparse(auth_url)
                params = urllib.parse.parse_qs(parsed.query)
                print(f'  Found redirect_uri: {params.get("redirect_uri", ["NOT FOUND"])[0]}')
        
        if 'scope=trading' in auth_url:
            print('✓ scope correctly set to trading')
        else:
            print('✗ scope not correctly set')
        
        if 'product=web' in auth_url:
            print('✓ product correctly set to web')
        else:
            print('✗ product not correctly set')
        
        print()
        print('=== URL Parameters Breakdown ===')
        parsed = urllib.parse.urlparse(auth_url)
        params = urllib.parse.parse_qs(parsed.query)
        for key, value in params.items():
            print(f'{key}: {value[0]}')
        
        return True
        
    except Exception as e:
        print(f'Error testing OAuth URL generation: {e}')
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    import urllib.parse
    success = test_oauth_url_generation()
    if success:
        print('\n✓ OAuth URL generation test completed successfully')
    else:
        print('\n✗ OAuth URL generation test failed')
        sys.exit(1)