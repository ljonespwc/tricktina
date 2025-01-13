from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail, Email, Asm
import os
import json
from flask import current_app

def add_to_sendgrid_list(email: str, name: str = None):
    """Add a new user to SendGrid marketing list"""
    sg = SendGridAPIClient(os.getenv('SENDGRID_API_KEY'))
    
    data = {
        "contacts": [{
            "email": email,
            "first_name": name if name else "",
        }],
        "list_ids": ["8d959a63-9176-48da-93f2-a5d4b9f8c4dc"]  # Tricky Tina Players list
    }
    
    try:
        response = sg.client.marketing.contacts.put(request_body=data)
        current_app.logger.info(f"Added {email} to SendGrid list")
        return response.status_code
    except Exception as e:
        current_app.logger.error(f"SendGrid error adding {email}: {str(e)}")
        if hasattr(e, 'body'):
            error_body = json.loads(e.body)
            current_app.logger.error(f"SendGrid error details: {json.dumps(error_body, indent=2)}")
        return None

def send_email(to_email: str, subject: str, html_content: str, from_name: str = "Tricky Tina Trivia"):
    """Send an email using SendGrid"""
    from_email = os.getenv('SENDGRID_FROM_EMAIL')
    
    message = Mail(
        from_email=Email(from_email, from_name),
        to_emails=to_email,
        subject=subject,
        html_content=html_content
    )

    # Add ASM using proper SendGrid object
    asm = Asm(group_id=95940, groups_to_display=[95940])
    message.asm = asm

    try:
        sg = SendGridAPIClient(os.getenv('SENDGRID_API_KEY'))
        response = sg.send(message)
        current_app.logger.info(f"Email sent to {to_email}. Status: {response.status_code}")
        return response.status_code
    except Exception as e:
        current_app.logger.error(f"Failed to send email to {to_email}: {str(e)}")
        raise