"""Synthetic provider-response classification; no network or credentials."""
import httpx
import pytest
from fastapi import HTTPException
from backend import provider

@pytest.mark.parametrize("code",["invalid_credentials","otp_expired","email_not_confirmed"])
def test_recognized_unauthorized_is_login_denial(monkeypatch,code):
    monkeypatch.setenv("FC2_PUBLISHABLE_KEY","sb_publishable_example")
    cls=httpx.Client
    monkeypatch.setattr(provider.httpx,"Client",lambda **kw:cls(transport=httpx.MockTransport(lambda req:httpx.Response(401,json={"error_code":code})),**kw))
    assert provider.authenticate("owner@example.org","fictional-password")==None

@pytest.mark.parametrize("payload",[{"message":"Invalid API key"},{"error_code":"no_authorization"},{}])
def test_unrecognized_unauthorized_remains_service_error(monkeypatch,payload):
    monkeypatch.setenv("FC2_PUBLISHABLE_KEY","sb_publishable_example")
    cls=httpx.Client
    monkeypatch.setattr(provider.httpx,"Client",lambda **kw:cls(transport=httpx.MockTransport(lambda req:httpx.Response(401,json=payload)),**kw))
    with pytest.raises(HTTPException) as err:
        provider.authenticate("owner@example.org","fictional-password")
    assert err.value.status_code==503
