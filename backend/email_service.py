"""
Email service for sending verification emails and notifications.
Supports SMTP (Gmail, Outlook, custom) and can be extended to use SendGrid, AWS SES, etc.
"""
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional
import logging
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


class EmailService:
    """Email service for sending emails via SMTP."""
    
    def __init__(self):
        """Initialize email service with SMTP settings from environment."""
        self.smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_user = os.getenv("SMTP_USER", "")
        self.smtp_password = os.getenv("SMTP_PASSWORD", "")
        self.smtp_from = os.getenv("SMTP_FROM", self.smtp_user)
        self.smtp_from_name = os.getenv("SMTP_FROM_NAME", "XADXAI")
        self.use_tls = os.getenv("SMTP_USE_TLS", "true").lower() == "true"
        self.enabled = os.getenv("EMAIL_ENABLED", "false").lower() == "true"
        
        if not self.enabled:
            logger.info("Email service is disabled. Set EMAIL_ENABLED=true to enable.")
    
    def send_email(
        self,
        to_email: str,
        subject: str,
        html_body: str,
        text_body: Optional[str] = None
    ) -> bool:
        """
        Send an email.
        
        Args:
            to_email: Recipient email address
            subject: Email subject
            html_body: HTML email body
            text_body: Plain text email body (optional, auto-generated from HTML if not provided)
            
        Returns:
            True if email sent successfully, False otherwise
        """
        if not self.enabled:
            logger.debug(f"Email service disabled. Would send to {to_email}: {subject}")
            return False
        
        if not self.smtp_user or not self.smtp_password:
            logger.warning("SMTP credentials not configured. Email not sent.")
            return False
        
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = f"{self.smtp_from_name} <{self.smtp_from}>"
            msg['To'] = to_email
            
            # Create text version if not provided
            if not text_body:
                # Simple HTML to text conversion
                import re
                text_body = re.sub(r'<[^>]+>', '', html_body)
                text_body = text_body.replace('&nbsp;', ' ')
                text_body = text_body.replace('&amp;', '&')
                text_body = text_body.replace('&lt;', '<')
                text_body = text_body.replace('&gt;', '>')
            
            # Add both text and HTML parts
            part1 = MIMEText(text_body, 'plain')
            part2 = MIMEText(html_body, 'html')
            
            msg.attach(part1)
            msg.attach(part2)
            
            # Send email
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                if self.use_tls:
                    server.starttls()
                server.login(self.smtp_user, self.smtp_password)
                server.send_message(msg)
            
            logger.info(f"Email sent successfully to {to_email}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {e}")
            return False
    
    def send_verification_email(self, to_email: str, username: str, verification_token: str) -> bool:
        """
        Send email verification email.
        
        Args:
            to_email: Recipient email address
            username: Username
            verification_token: Verification token
            
        Returns:
            True if email sent successfully
        """
        verification_url = os.getenv(
            "VERIFICATION_URL",
            f"http://localhost:5173/verify-email?token={verification_token}"
        )
        
        # If URL doesn't include token, append it
        if verification_token not in verification_url:
            separator = "&" if "?" in verification_url else "?"
            verification_url = f"{verification_url}{separator}token={verification_token}"
        
        subject = "Verify your XADXAI account"
        
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background-color: #0b1220; color: white; padding: 20px; text-align: center; }}
                .content {{ background-color: #f9f9f9; padding: 30px; }}
                .button {{ display: inline-block; padding: 12px 30px; background-color: #0b1220; color: white; text-decoration: none; border-radius: 5px; margin: 20px 0; }}
                .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>XADXAI</h1>
                </div>
                <div class="content">
                    <h2>Welcome to XADXAI, {username}!</h2>
                    <p>Thank you for creating an account. Please verify your email address by clicking the button below:</p>
                    <p style="text-align: center;">
                        <a href="{verification_url}" class="button">Verify Email Address</a>
                    </p>
                    <p>Or copy and paste this link into your browser:</p>
                    <p style="word-break: break-all; color: #666;">{verification_url}</p>
                    <p>This verification link will expire in 7 days.</p>
                    <p>If you didn't create an account, please ignore this email.</p>
                </div>
                <div class="footer">
                    <p>© 2024 XADXAI. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        text_body = f"""
        Welcome to XADXAI, {username}!
        
        Thank you for creating an account. Please verify your email address by visiting:
        
        {verification_url}
        
        This verification link will expire in 7 days.
        
        If you didn't create an account, please ignore this email.
        
        © 2024 XADXAI. All rights reserved.
        """
        
        return self.send_email(to_email, subject, html_body, text_body)
    
    def send_password_reset_email(self, to_email: str, username: str, reset_token: str) -> bool:
        """
        Send password reset email.
        
        Args:
            to_email: Recipient email address
            username: Username
            reset_token: Password reset token
            
        Returns:
            True if email sent successfully
        """
        reset_url = os.getenv(
            "PASSWORD_RESET_URL",
            f"http://localhost:5173/reset-password?token={reset_token}"
        )
        
        if reset_token not in reset_url:
            separator = "&" if "?" in reset_url else "?"
            reset_url = f"{reset_url}{separator}token={reset_token}"
        
        subject = "Reset your XADXAI password"
        
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background-color: #0b1220; color: white; padding: 20px; text-align: center; }}
                .content {{ background-color: #f9f9f9; padding: 30px; }}
                .button {{ display: inline-block; padding: 12px 30px; background-color: #0b1220; color: white; text-decoration: none; border-radius: 5px; margin: 20px 0; }}
                .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
                .warning {{ background-color: #fff3cd; border-left: 4px solid #ffc107; padding: 15px; margin: 20px 0; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>XADXAI</h1>
                </div>
                <div class="content">
                    <h2>Password Reset Request</h2>
                    <p>Hello {username},</p>
                    <p>We received a request to reset your password. Click the button below to reset it:</p>
                    <p style="text-align: center;">
                        <a href="{reset_url}" class="button">Reset Password</a>
                    </p>
                    <p>Or copy and paste this link into your browser:</p>
                    <p style="word-break: break-all; color: #666;">{reset_url}</p>
                    <div class="warning">
                        <strong>Security Notice:</strong> This link will expire in 1 hour. If you didn't request a password reset, please ignore this email and your password will remain unchanged.
                    </div>
                </div>
                <div class="footer">
                    <p>© 2024 XADXAI. All rights reserved.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        text_body = f"""
        Password Reset Request
        
        Hello {username},
        
        We received a request to reset your password. Visit this link to reset it:
        
        {reset_url}
        
        This link will expire in 1 hour.
        
        If you didn't request a password reset, please ignore this email and your password will remain unchanged.
        
        © 2024 XADXAI. All rights reserved.
        """
        
        return self.send_email(to_email, subject, html_body, text_body)


# Global email service instance
_email_service = None

def get_email_service() -> EmailService:
    """Get the global email service instance."""
    global _email_service
    if _email_service is None:
        _email_service = EmailService()
    return _email_service

