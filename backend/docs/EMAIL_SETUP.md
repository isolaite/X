# Email Service Setup

The email service uses SMTP to send verification emails and notifications. It supports any SMTP provider (Gmail, Outlook, custom SMTP servers, etc.).

## Configuration

Add these environment variables to your `.env` file:

```env
# Email Service Configuration
EMAIL_ENABLED=true
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_app_password
SMTP_FROM=your_email@gmail.com
SMTP_FROM_NAME=XADXAI
SMTP_USE_TLS=true

# Frontend URLs (for email links)
VERIFICATION_URL=http://localhost:5173/verify-email
PASSWORD_RESET_URL=http://localhost:5173/reset-password
```

## Gmail Setup

### 1. Enable 2-Step Verification
1. Go to your Google Account settings
2. Security → 2-Step Verification → Turn on

### 2. Generate App Password
1. Go to Google Account → Security
2. Under "2-Step Verification", click "App passwords"
3. Select "Mail" and "Other (Custom name)"
4. Enter "XADXAI" as the name
5. Click "Generate"
6. Copy the 16-character password
7. Use this password in `SMTP_PASSWORD`

### 3. Update .env
```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=xxxx xxxx xxxx xxxx  # App password (16 chars, no spaces)
SMTP_FROM=your_email@gmail.com
SMTP_USE_TLS=true
```

## Outlook/Hotmail Setup

```env
SMTP_HOST=smtp-mail.outlook.com
SMTP_PORT=587
SMTP_USER=your_email@outlook.com
SMTP_PASSWORD=your_password
SMTP_FROM=your_email@outlook.com
SMTP_USE_TLS=true
```

## Custom SMTP Server

```env
SMTP_HOST=mail.yourdomain.com
SMTP_PORT=587
SMTP_USER=noreply@yourdomain.com
SMTP_PASSWORD=your_password
SMTP_FROM=noreply@yourdomain.com
SMTP_USE_TLS=true
```

## Alternative Email Services

### SendGrid (Recommended for Production)
1. Sign up at https://sendgrid.com
2. Create API key
3. Update `email_service.py` to use SendGrid API instead of SMTP

### AWS SES
1. Set up AWS SES
2. Verify your email/domain
3. Create SMTP credentials
4. Use AWS SES SMTP settings

### Mailgun
1. Sign up at https://mailgun.com
2. Verify your domain
3. Use Mailgun SMTP settings

## Testing

### Test Email Service
```python
from backend.email_service import get_email_service

email_service = get_email_service()
success = email_service.send_verification_email(
    to_email="test@example.com",
    username="testuser",
    verification_token="test_token_123"
)
print(f"Email sent: {success}")
```

### Disable Email Service (Development)
Set `EMAIL_ENABLED=false` in `.env` to disable email sending. Verification tokens will be returned in API responses for testing.

## Production Checklist

- [ ] Use a dedicated email service (SendGrid, AWS SES, Mailgun)
- [ ] Set up SPF, DKIM, and DMARC records for your domain
- [ ] Use environment-specific URLs (production vs development)
- [ ] Monitor email delivery rates
- [ ] Set up email bounce handling
- [ ] Remove verification tokens from API responses
- [ ] Use secure password storage for SMTP credentials

## Troubleshooting

### "Authentication failed"
- Check SMTP credentials are correct
- For Gmail, ensure you're using an App Password, not your regular password
- Verify 2-Step Verification is enabled (Gmail)

### "Connection refused"
- Check firewall allows SMTP port (587 or 465)
- Verify SMTP host and port are correct
- Try port 465 with SSL instead of 587 with TLS

### Emails not received
- Check spam folder
- Verify email address is correct
- Check email service logs
- Ensure `EMAIL_ENABLED=true` is set

