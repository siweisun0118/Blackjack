'''Send email from sniuswie address.'''
from email.message import EmailMessage
import os
import smtplib

from shared.config import build_email_body


def send_email(body=None, attachments=None, subject='Blackjack Calculations Complete',
               choices=None, time_taken=0):
    '''Send email indicating that calculations are done.

    The message body is built from the selected configuration (see
    shared/config.build_email_body) rather than hard-coded rules. ``attachments``
    is a list of file paths to attach (e.g. a zip of the completed run).
    '''
    # Email configuration
    smtp_server = 'smtp.gmail.com'  # e.g., 'smtp.gmail.com'
    port = 587  # or 465 for SSL
    sender_email = 'sniuswie@gmail.com'
    sender_password = 'hdem slrr atxt ljmf'
    receiver_email = 'siweisun@umich.edu'

    # Build the message body from the selected configuration if not provided.
    if body is None:
        body = build_email_body(choices, time_taken)

    # Create the email message
    message = EmailMessage()
    message['Subject'] = subject
    message['From'] = sender_email
    message['To'] = receiver_email
    message.set_content(body)

    for path in (attachments or []):
        try:
            with open(path, 'rb') as fp:
                file_data = fp.read()
            maintype, _, subtype = ('application/octet-stream').partition('/')
            message.add_attachment(file_data, maintype=maintype, subtype=subtype,
                                   filename=os.path.basename(path))
        except OSError as e:
            print(f'Could not attach {path}: {e}')

    try:
        # Connect to the SMTP server
        with smtplib.SMTP(smtp_server, port) as server:
            server.starttls()  # Use TLS for encryption (if using port 587)
            server.login(sender_email, sender_password)
            server.sendmail(sender_email, receiver_email, message.as_string())
        print('Email sent successfully!')
    except Exception as e:  # pylint: disable=broad-except
        # A failed email should never discard a long calculation run.
        print(f'Error sending email: {e}')

if __name__ == '__main__':
    send_email()
