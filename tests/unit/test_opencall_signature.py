from __future__ import annotations

from integrations.opencall.client import compute_signature, verify_signature


def test_signature_roundtrip():
    secret = "dev-secret"
    body = b'{"event":"call.started","call_id":"x"}'
    sig = compute_signature(body, secret)
    assert sig.startswith("sha256=")
    assert verify_signature(body, sig, secret) is True


def test_signature_tamper_rejects():
    secret = "dev-secret"
    body = b'{"event":"call.started","call_id":"x"}'
    sig = compute_signature(body, secret)
    assert verify_signature(body + b" ", sig, secret) is False
    assert verify_signature(body, "sha256=wrong", secret) is False


def test_missing_signature_rejects():
    assert verify_signature(b"x", "", "s") is False
