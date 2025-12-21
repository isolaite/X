#!/usr/bin/env python3

# Read API section for handleOAuthCallback
with open('frontend/src/api.js', 'r') as f:
    lines = f.readlines()

# Find handleOAuthCallback method
for i, line in enumerate(lines):
    if 'handleOAuthCallback' in line and 'accountId' in line:
        # Print surrounding lines for context
        start = max(0, i-3)
        end = min(len(lines), i+15)
        for j in range(start, end):
            print(f"{j+1:4d}: {lines[j]}", end='')
        print('\n' + '='*50 + '\n')
        break