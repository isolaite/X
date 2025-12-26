"""
Quick script to POST to close_all endpoint with basic auth and print response.
"""
import requests
from requests.auth import HTTPBasicAuth

url = "http://127.0.0.1:8081/api/accounts/IC_MARKETS_DEMO/close_all?debug=true"
try:
    r = requests.post(url, auth=HTTPBasicAuth('admin','changeme'), timeout=20)
    print('Status:', r.status_code)
    try:
        print('JSON Response:', r.json())
    except Exception:
        print('Text Response:', r.text)
except Exception as e:
    print('Request error:', e)
