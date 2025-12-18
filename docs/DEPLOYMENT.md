# Manipulai Deployment Guide

This guide explains how to deploy the Manipulai Trade Control web application to `https://app.manipulai.com`.

## Prerequisites

- Linux server with public IP `204.12.245.193`
- Cloudflare DNS management for `manipulai.com`
- Nginx installed
- Node.js and npm installed
- Python 3.11+ installed

## Quick Steps

### 1. Create .env File Locally

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
# Edit .env with your actual credentials
```

### 2. Deploy to Server

```bash
# Copy project to server (adjust path as needed)
scp -r manipulai/ user@204.12.245.193:/opt/manipulai
```

### 3. On Server - Setup Backend

```bash
ssh user@204.12.245.193
cd /opt/manipulai/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Copy .env to server
# Edit /opt/manipulai/.env with your credentials
```

### 4. On Server - Create Systemd Service

Create `/etc/systemd/system/manipulai-backend.service`:

```ini
[Unit]
Description=Manipulai Backend API
After=network.target

[Service]
WorkingDirectory=/opt/manipulai/backend
EnvironmentFile=/opt/manipulai/.env
ExecStart=/opt/manipulai/backend/.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8080
Restart=always
RestartSec=10
User=www-data
Group=www-data

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now manipulai-backend
```

### 5. On Server - Build Frontend

```bash
cd /opt/manipulai/frontend
npm install
npm install vite-plugin-pwa --save-dev

# Set production API URL
export VITE_API_URL=https://api.manipulai.com

# Build
npm run build
```

### 6. On Server - Configure Nginx

Create `/etc/nginx/sites-available/manipulai.conf`:

```nginx
# HTTP to HTTPS redirect
server {
    listen 80;
    server_name app.manipulai.com api.manipulai.com;
    return 301 https://$host$request_uri;
}

# Frontend (app.manipulai.com)
server {
    listen 443 ssl http2;
    server_name app.manipulai.com;

    ssl_certificate     /etc/ssl/certs/manipulai.crt;
    ssl_certificate_key /etc/ssl/private/manipulai.key;

    root /opt/manipulai/frontend/dist;
    index index.html;

    location /api/ {
        proxy_pass http://127.0.0.1:8080/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}

# Backend API (api.manipulai.com)
server {
    listen 443 ssl http2;
    server_name api.manipulai.com;

    ssl_certificate     /etc/ssl/certs/manipulai.crt;
    ssl_certificate_key /etc/ssl/private/manipulai.key;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable and reload:

```bash
sudo ln -s /etc/nginx/sites-available/manipulai.conf /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### 7. Setup SSL (Let's Encrypt)

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d app.manipulai.com -d api.manipulai.com
```

### 8. Verify

1. Check backend: `curl https://api.manipulai.com/health`
2. Open browser: `https://app.manipulai.com`
3. Login with credentials from `.env`

## Updating

### Update Frontend

```bash
cd /opt/manipulai/frontend
git pull  # or copy new files
npm install
export VITE_API_URL=https://api.manipulai.com
npm run build
sudo systemctl reload nginx
```

### Update Backend

```bash
cd /opt/manipulai/backend
git pull  # or copy new files
source .venv/bin/activate
pip install -r requirements.txt
sudo systemctl restart manipulai-backend
```

## Troubleshooting

- **Backend not starting**: `sudo journalctl -u manipulai-backend -f`
- **Frontend not loading**: Check nginx logs: `sudo tail -f /var/log/nginx/error.log`
- **SSL issues**: `sudo certbot renew`

## DNS Configuration (Cloudflare)

Ensure these DNS records exist in Cloudflare:

- **A record**: `app.manipulai.com` → `204.12.245.193` (proxied/orange)
- **A record**: `api.manipulai.com` → `204.12.245.193` (proxied/orange)

