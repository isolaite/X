#!/usr/bin/env python3

# Read OAuth callback section from app.py
with open('backend/app.py', 'r') as f:
    lines = f.readlines()

# Print lines around OAuth callback (around line 2606)
start_line = 2595
end_line = 2650

for i in range(start_line, min(end_line, len(lines))):
    if i < len(lines):
        print(f"{i+1:4d}: {lines[i]}", end='')