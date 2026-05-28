"""Unit tests for calcs/email_results.py (SMTP is fully mocked)."""
from calcs import email_results


class _FakeSMTP:
    """Records SMTP interactions instead of touching the network."""
    instances = []

    def __init__(self, server, port):
        self.server = server
        self.port = port
        self.started_tls = False
        self.logged_in = None
        self.sent = []
        _FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        """Record that TLS was started."""
        self.started_tls = True

    def login(self, user, password):
        """Record the login user."""
        self.logged_in = user

    def sendmail(self, sender, receiver, message):
        """Record an outgoing message."""
        self.sent.append((sender, receiver, message))


def _patch_smtp(monkeypatch):
    """Replace smtplib.SMTP with the recording fake and reset its instances."""
    _FakeSMTP.instances = []
    monkeypatch.setattr(email_results.smtplib, 'SMTP', _FakeSMTP)


def test_send_email_uses_given_body(monkeypatch):
    """send_email logs in, starts TLS, and sends the provided body."""
    _patch_smtp(monkeypatch)
    email_results.send_email(body='HELLO BODY', attachments=[])
    assert len(_FakeSMTP.instances) == 1
    smtp = _FakeSMTP.instances[0]
    assert smtp.started_tls is True
    assert smtp.logged_in is not None
    assert 'HELLO BODY' in smtp.sent[0][2]


def test_send_email_default_body_from_config(monkeypatch):
    """With no body, send_email builds one from config (time, no CHARLIE)."""
    _patch_smtp(monkeypatch)
    email_results.send_email(body=None, time_taken=99)
    message = _FakeSMTP.instances[0].sent[0][2]
    assert '99 seconds' in message
    assert 'CHARLIE' not in message


def test_send_email_attaches_file(monkeypatch, tmp_path):
    """An attachment's basename appears in the sent MIME message."""
    _patch_smtp(monkeypatch)
    attach = tmp_path / 'run.zip'
    attach.write_bytes(b'PK\x03\x04 fake zip bytes')
    email_results.send_email(body='b', attachments=[str(attach)])
    message = _FakeSMTP.instances[0].sent[0][2]
    # The attachment filename (basename) should appear in the MIME message.
    assert 'run.zip' in message


def test_send_email_missing_attachment_does_not_crash(monkeypatch, capsys):
    """A missing attachment is reported but the email is still sent."""
    _patch_smtp(monkeypatch)
    email_results.send_email(body='b', attachments=['/no/such/file.zip'])
    out = capsys.readouterr().out
    assert 'Could not attach' in out
    # The email is still sent despite the missing attachment.
    assert _FakeSMTP.instances[0].sent


def test_send_email_survives_smtp_failure(monkeypatch, capsys):
    """An SMTP failure is swallowed and reported, never propagated."""
    def boom(*_a, **_k):
        raise OSError('connection refused')
    monkeypatch.setattr(email_results.smtplib, 'SMTP', boom)
    # Should swallow the error rather than propagate it.
    email_results.send_email(body='b', attachments=[])
    assert 'Error sending email' in capsys.readouterr().out
