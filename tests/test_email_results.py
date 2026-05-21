"""Unit tests for calcs/email_results.py.

These tests stub out smtplib so no real network traffic is generated.
"""
import os
import smtplib

import pytest

from calcs import email_results
from shared import config_ui


class TestBuildEmailBody:
    def test_body_uses_config(self):
        """The email body reports the configuration and includes the elapsed time."""
        config_ui.apply_indices_for_testing([0] * len(config_ui.CONFIG_OPTIONS))
        body = email_results.build_email_body(time_taken=99)
        assert '99 seconds' in body
        assert 'Number of decks' in body

    def test_body_includes_chosen_label(self):
        """Selecting S17 surfaces the 'Stand (S17)' label in the email body."""
        indices = [opt.current_default_index() for opt in config_ui.CONFIG_OPTIONS]
        hit_idx = next(i for i, opt in enumerate(config_ui.CONFIG_OPTIONS)
                       if opt.global_name == 'HIT_SOFT_17')
        indices[hit_idx] = 1  # Stand (S17)
        config_ui.apply_indices_for_testing(indices)

        body = email_results.build_email_body(time_taken=0)
        assert 'Stand (S17)' in body

    def test_body_does_not_leak_variable_names(self):
        """The email body must never mention internal blackjack_enums variable names."""
        config_ui.apply_indices_for_testing([opt.current_default_index()
                                              for opt in config_ui.CONFIG_OPTIONS])
        body = email_results.build_email_body(time_taken=0)
        for opt in config_ui.CONFIG_OPTIONS:
            assert opt.global_name not in body


class TestSendEmail:
    def test_send_email_does_not_raise_when_smtp_fails(self, monkeypatch):
        """Verify the function gracefully handles SMTP errors."""

        class FailingSMTP:
            def __init__(self, *args, **kwargs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_val, exc_tb):
                return False

            def starttls(self):
                pass

            def login(self, *args, **kwargs):
                pass

            def sendmail(self, *args, **kwargs):
                raise smtplib.SMTPException('boom')

        monkeypatch.setattr(email_results.smtplib, 'SMTP', FailingSMTP)
        # Should not raise
        email_results.send_email(time_taken=0)

    def test_send_email_attaches_archive_when_present(self, monkeypatch, tmp_path):
        """When an archive_path is provided the message has an attachment."""
        captured = {}

        class CapturingSMTP:
            def __init__(self, *args, **kwargs):
                pass

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_val, exc_tb):
                return False

            def starttls(self):
                pass

            def login(self, *args, **kwargs):
                pass

            def sendmail(self, sender, recipient, msg_str):
                captured['msg'] = msg_str

        monkeypatch.setattr(email_results.smtplib, 'SMTP', CapturingSMTP)
        # Create a fake archive
        archive = tmp_path / 'run.zip'
        archive.write_bytes(b'\x50\x4b\x03\x04test')  # zip magic
        email_results.send_email(time_taken=0, archive_path=str(archive))
        assert 'msg' in captured
        assert 'run.zip' in captured['msg']
