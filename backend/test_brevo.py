
import os
import asyncio
import aiosmtplib

from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()

async def test_email():
    message = EmailMessage()

    message["From"] = (
        f'MarketHub <{os.getenv("BREVO_SENDER_EMAIL")}>'
    )
    message["To"] = os.getenv("BREVO_SENDER_EMAIL")
    message["Subject"] = "MarketHub SMTP Test"

    message.set_content(
        "Congratulations! Brevo SMTP is working."
    )

    try:
        await aiosmtplib.send(
            message,
            hostname=os.getenv("BREVO_SMTP_HOST"),
            port=int(os.getenv("BREVO_SMTP_PORT")),
            username=os.getenv("BREVO_SMTP_LOGIN"),
            password=os.getenv("BREVO_SMTP_KEY"),
            start_tls=True,
            timeout=20
        )

        print("SUCCESS: Email sent through Brevo!")

    except Exception as error:
        print(f"FAILED: {error}")

asyncio.run(test_email())
