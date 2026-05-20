'''Send email from sniuswie address.'''
from email.message import EmailMessage
import smtplib

from shared.blackjack_enums import CALCULATIONS_DIRECTORY, HANDS_TO_SIMULATE, \
    NUM_DECKS, TARGET_DIRECTORY

def send_email(time_taken=0):
    '''Send email indicating that calculations are done.'''
    # Email configuration
    smtp_server = 'smtp.gmail.com'  # e.g., 'smtp.gmail.com'
    port = 587  # or 465 for SSL
    sender_email = 'sniuswie@gmail.com'
    sender_password = 'hdem slrr atxt ljmf'
    receiver_email = 'siweisun@umich.edu'
    subject = 'Blackjack Calculations Complete'

    # Message body
    body = 'Calculations completed with the following parameters:\n'
    body += 'Number of decks: ' + str(NUM_DECKS) + '\n'
    body += 'Number of simulated hands: ' + str(HANDS_TO_SIMULATE) + '\n'
    body += 'Dealer hits soft 17\n'
    body += 'Dealer peaks for Blackjack\n'
    body += 'Blackjack pays 3:2\n'
    body += 'Player does not bet spread\n'
    body += 'Double after split is allowed\n'
    body += 'Split aces as many times as possible\n'
    body += 'Only one card after ace\n'
    body += 'Total time taken: ' + str(time_taken) + ' seconds.\n'

    # Create the email message
    message = EmailMessage()
    message['Subject'] = subject
    message['From'] = sender_email
    message['To'] = receiver_email
    message.set_content(body)

    basic_strategy = TARGET_DIRECTORY + CALCULATIONS_DIRECTORY + 'calculations.txt'
    with open(basic_strategy, 'rb') as fp:
        file_data = fp.read()
        maintype, _, subtype = ('application/octet-stream').partition('/')
        message.add_attachment(file_data, maintype=maintype, subtype=subtype,
                               filename=basic_strategy)

    dealer_bust = TARGET_DIRECTORY + CALCULATIONS_DIRECTORY + 'dealer_bust.txt'
    with open(dealer_bust, 'rb') as fp:
        file_data = fp.read()
        maintype, _, subtype = ('application/octet-stream').partition('/')
        message.add_attachment(file_data, maintype=maintype, subtype=subtype,
                               filename=dealer_bust)

    try:
        # Connect to the SMTP server
        with smtplib.SMTP(smtp_server, port) as server:
            server.starttls()  # Use TLS for encryption (if using port 587)
            server.login(sender_email, sender_password)
            server.sendmail(sender_email, receiver_email, message.as_string())
        print('Email sent successfully!')
    except smtplib.SMTPResponseException as e:
        print(f'Error sending email: {e}')

if __name__ == '__main__':
    send_email()
