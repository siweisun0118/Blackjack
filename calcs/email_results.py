'''Send email from sniuswie address.'''
import os
from email.message import EmailMessage
import smtplib

from shared import config_ui


def build_email_body(time_taken: int = 0) -> str:
    """Build the email body from the user-selected configuration.

    The body lists each chosen rule and parameter rather than hard-coding the
    rule set, so it stays in sync with what was actually simulated.
    """
    body_lines = ['Calculations completed with the following parameters:', '']
    for entry in config_ui.get_config_summary():
        body_lines.append(f"  - {entry['description']}: {entry['label']}")
    body_lines.append('')
    body_lines.append(f'Total time taken: {time_taken} seconds.')
    return '\n'.join(body_lines) + '\n'


def send_email(time_taken: int = 0, archive_path: str | None = None,
               run_dir: str | None = None):
    '''Send email indicating that calculations are done.'''
    # Email configuration
    smtp_server = 'smtp.gmail.com'
    port = 587  # 587 for STARTTLS
    sender_email = 'sniuswie@gmail.com'
    sender_password = 'hdem slrr atxt ljmf'
    receiver_email = 'siweisun@umich.edu'
    subject = 'Blackjack Calculations Complete'

    body = build_email_body(time_taken)

    # Create the email message
    message = EmailMessage()
    message['Subject'] = subject
    message['From'] = sender_email
    message['To'] = receiver_email
    message.set_content(body)

    # Attach the zipped run directory if available.
    if archive_path and os.path.isfile(archive_path):
        with open(archive_path, 'rb') as fp:
            file_data = fp.read()
        message.add_attachment(file_data,
                               maintype='application',
                               subtype='zip',
                               filename=os.path.basename(archive_path))

    try:
        with smtplib.SMTP(smtp_server, port) as server:
            server.starttls()
            server.login(sender_email, sender_password)
            server.sendmail(sender_email, receiver_email, message.as_string())
        print('Email sent successfully!')
    except smtplib.SMTPException as e:
        print(f'Error sending email: {e}')
    except OSError as e:
        # Network/SMTP-not-reachable: don't crash the calc run for this.
        print(f'Error sending email (network): {e}')


if __name__ == '__main__':
    send_email()
