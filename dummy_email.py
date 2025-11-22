"""Send email from sniuswie address."""
from email.message import EmailMessage
import smtplib

from blackjack_enums import CALCULATIONS_DIRECTORY, TARGET_DIRECTORY

def send_email():
    """Send email indicating that calculations are done."""
    # Email configuration
    smtp_server = "smtp.gmail.com"  # e.g., "smtp.gmail.com"
    port = 587  # or 465 for SSL
    sender_email = "sniuswie@gmail.com"
    sender_password = "hdem slrr atxt ljmf"
    receiver_email = "siweisun@umich.edu"
    subject = "Python Email Test"
    body = "This is a test email sent from Python."

    # Create the email message
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender_email
    message["To"] = receiver_email
    message.set_content(body)

    filename = TARGET_DIRECTORY + CALCULATIONS_DIRECTORY + 'calculations.txt'
    with open(filename, 'rb') as fp:
        file_data = fp.read()
        maintype, _, subtype = ('application/octet-stream').partition('/')
        message.add_attachment(file_data, maintype=maintype, subtype=subtype, filename=filename)

    try:
        # Connect to the SMTP server
        with smtplib.SMTP(smtp_server, port) as server:
            server.starttls()  # Use TLS for encryption (if using port 587)
            server.login(sender_email, sender_password)
            server.sendmail(sender_email, receiver_email, message.as_string())
        print("Email sent successfully!")
    except smtplib.SMTPResponseException as e:
        print(f"Error sending email: {e}")

if __name__ == '__main__':
    send_email()
