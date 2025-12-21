#!/usr/bin/env python3
"""
Simple test to verify OAuth fix without Unicode characters.
"""

import sys
import os

# Add the project root to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

from core.ctrader_oauth_manager import CTraderOAuthManager
import logging
import urllib.parse

def test_oauth_fix():
    logger = logging.getLogger('test')
    logger.setLevel(logging.INFO)
    oauth_manager = CTraderOAuthManager(logger)

    auth_url = oauth_manager.generate_authorization_url('9726908')
    print('Generated URL:', auth_url)

    # Check parameters
    parsed = urllib.parse.urlparse(auth_url)
    params = urllib.parse.parse_qs(parsed.query)

    print('client_id:', params.get('client_id', ['NOT FOUND'])[0])
    print('redirect_uri:', params.get('redirect_uri', ['NOT FOUND'])[0])
    print('scope:', params.get('scope', ['NOT FOUND'])[0])
    print('product:', params.get('product', ['NOT FOUND'])[0])

    # Validate the fix
    client_id_ok = params.get('client_id', [''])[0] == '19545'
    redirect_uri_ok = params.get('redirect_uri', [''])[0] == 'http://localhost:3000/ctrader-callback'

    print()
    print('VALIDATION RESULTS:')
    print('client_id correct (19545 only):', 'PASS' if client_id_ok else 'FAIL')
    print('redirect_uri correct (HTTP, no account_id):', 'PASS' if redirect_uri_ok else 'FAIL')
    print()
    if client_id_ok and redirect_uri_ok:
        print('OAuth fix is WORKING correctly!')
        return True
    else:
        print('OAuth fix FAILED!')
        return False

if __name__ == '__main__':
    success = test_oauth_fix()
    sys.exit(0 if success else 1)