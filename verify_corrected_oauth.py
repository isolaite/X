#!/usr/bin/env python3
"""
Verify the corrected OAuth implementation uses full Client ID
"""

from core.ctrader_oauth_manager import CTraderOAuthManager
import logging

# Test the corrected OAuth manager
logger = logging.getLogger('test')
logger.setLevel(logging.INFO)

manager = CTraderOAuthManager(logger)

# Test authorization URL generation with full Client ID
auth_url = manager.generate_authorization_url('9726908', redirect_uri='http://localhost:3000/ctrader-callback')
print('Generated Authorization URL (with full Client ID):')
print(auth_url)
print()

# Verify it contains the full Client ID
full_client_id = "19545_2Yaa6scVOi9kgl94DejmeDBqNwlmCAennphWB3KBJZsjKXvGvQ"
if full_client_id in auth_url:
    print('✅ Correct: Using full Client ID')
else:
    print('❌ Error: Not using full Client ID')

# Show the client_id parameter specifically
import urllib.parse
parsed_url = urllib.parse.urlparse(auth_url)
query_params = urllib.parse.parse_qs(parsed_url.query)
client_id_param = query_params.get('client_id', [''])[0]
print(f"\nClient ID parameter in URL: {client_id_param}")

if client_id_param == full_client_id:
    print("✅ Perfect! Client ID matches the expected full value")
else:
    print(f"❌ Mismatch! Expected: {full_client_id}, Got: {client_id_param}")