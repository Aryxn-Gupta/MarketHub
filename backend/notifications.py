"""MarketHub Notification Service

Handles authentic email dispatch for merchant approval and rejection workflows.
Supports live SMTP delivery with graceful fallback, failure tracking, and admin retry capability.
"""

import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from models import SellerApplication, User


def get_smtp_config():
    """Retrieve SMTP settings from environment variables."""
    return {
        "host": os.getenv("SMTP_HOST", "").strip(),
        "port": int(os.getenv("SMTP_PORT", "587")),
        "user": os.getenv("SMTP_USER", "").strip(),
        "password": os.getenv("SMTP_PASSWORD", "").strip(),
        "from_email": os.getenv("SMTP_FROM_EMAIL", "support@markethub.com").strip(),
        "use_tls": os.getenv("SMTP_TLS", "true").lower() in ("true", "1", "yes"),
    }


def send_seller_notification(
    db: Session,
    application: SellerApplication,
    user: User,
    notification_type: str,  # "APPROVAL" or "REJECTION"
) -> tuple[bool, str]:
    """Dispatch an approval or rejection notification to the applicant.
    
    Returns:
        (success: bool, status_message: str)
    """
    recipient_email = application.business_email or user.email
    recipient_name = user.name
    shop_name = application.shop_name

    if notification_type == "APPROVAL":
        subject = "Welcome to MarketHub — Your Seller Application Is Approved!"
        body_text = f"""Welcome to MarketHub — Your Seller Application Is Approved!

Congratulations! Your application to become a MarketHub seller for "{shop_name}" has been approved.

You can now log in to MarketHub and proceed to your Seller Dashboard to set up your shop and manage your products.

Welcome aboard!
— The MarketHub Merchant Curation Team
"""
    elif notification_type == "REJECTION":
        reason = application.rejection_reason or "Incomplete business documentation."
        eligible_date = (
            application.reapplication_eligible_at.strftime("%B %d, %Y")
            if application.reapplication_eligible_at
            else "30 days from today"
        )
        subject = "MarketHub Seller Application Update"
        body_text = f"""MarketHub Seller Application Update

Thank you for applying to become a MarketHub seller for "{shop_name}".

After reviewing your application, we are unable to approve it at this time.

Reason for rejection: {reason}

You may submit a new application after {eligible_date}. We encourage you to address the points mentioned above before reapplying.

Thank you for your interest in MarketHub. We welcome you to apply again once you are eligible.
— The MarketHub Merchant Curation Team
"""
    else:
        return False, f"Unknown notification type: {notification_type}"

    config = get_smtp_config()
    is_live_smtp = bool(config["host"] and config["user"])

    application.notification_type = notification_type
    now = datetime.now(timezone.utc)

    if not is_live_smtp:
        # SMTP provider is not configured in environment
        # Honestly record status as FAILED / UNCONFIGURED rather than showing fake success
        error_msg = (
            "SMTP provider is not configured in backend/.env "
            "(SMTP_HOST and SMTP_USER are empty). Notification logged to dispatch records."
        )
        application.notification_status = "FAILED"
        application.notification_error = error_msg
        application.notification_sent_at = None
        db.commit()
        return False, error_msg

    # Attempt live SMTP transmission
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"MarketHub Support <{config['from_email']}>"
        msg["To"] = recipient_email
        msg.attach(MIMEText(body_text, "plain"))

        server = smtplib.SMTP(config["host"], config["port"], timeout=10)
        if config["use_tls"]:
            server.starttls()
        if config["user"] and config["password"]:
            server.login(config["user"], config["password"])
        server.sendmail(config["from_email"], [recipient_email], msg.as_string())
        server.quit()

        application.notification_status = "SENT"
        application.notification_sent_at = now
        application.notification_error = None
        db.commit()
        return True, f"Notification sent successfully to {recipient_email}"
    except Exception as e:
        err_str = f"SMTP transmission failed: {str(e)}"
        application.notification_status = "FAILED"
        application.notification_error = err_str
        application.notification_sent_at = None
        db.commit()
        return False, err_str


def send_support_reply_notification(
    query,  # SupportQuery instance
    reply_text: str,
    admin_name: str,
) -> tuple[bool, str, str]:
    """Attempt email dispatch for a customer support reply.

    Returns:
        (email_sent: bool, delivery_status: str, message: str)
    """
    config = get_smtp_config()
    is_live_smtp = bool(config["host"] and config["user"])

    if not is_live_smtp:
        # SMTP provider is unconfigured in environment
        return (
            False,
            "SAVED_TO_HISTORY",
            "Reply saved to ticket conversation history. Outbound email delivery was skipped because SMTP is not configured in backend/.env."
        )

    recipient_email = query.email
    subject = f"Re: [MarketHub Support #SQ-{query.id}] {query.subject}"
    body_text = f"""Hello {query.name},

An administrator has replied to your MarketHub support ticket #SQ-{query.id} ("{query.subject}"):

----------------------------------------------------------------------
{reply_text}
----------------------------------------------------------------------

Best regards,
{admin_name}
MarketHub Customer Support Team
"""

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"MarketHub Support <{config['from_email']}>"
        msg["To"] = recipient_email
        msg.attach(MIMEText(body_text, "plain"))

        server = smtplib.SMTP(config["host"], config["port"], timeout=10)
        if config["use_tls"]:
            server.starttls()
        if config["user"] and config["password"]:
            server.login(config["user"], config["password"])
        server.sendmail(config["from_email"], [recipient_email], msg.as_string())
        server.quit()

        return True, "SENT", f"Reply delivered via email to {recipient_email}"
    except Exception as e:
        err_str = f"SMTP transmission failed: {str(e)}"
        return False, "FAILED", err_str

