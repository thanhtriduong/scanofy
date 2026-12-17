"""Transport regressions: Qwen instruct mode, timeout diagnosis and one shared deadline."""
import json

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.services import text_generation as transport
from tests.test_node_summary import response


def settings(**changes):
    return Settings(_env_file=None, summary_enabled=True,
                    summary_api_key=SecretStr("private-secret"),
                    summary_base_url="https://text.example/v1",
                    summary_model="qwen/qwen3.8-27b", **changes)


def mock_client(monkeypatch, handler):
    real = httpx.Client
    monkeypatch.setattr(transport.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))


def test_qwen_instruct_mode_keeps_strict_schema(monkeypatch):
    def provider(req):
        payload = json.loads(req.content)
        assert payload["reasoning"] == {"effort": "none"}
        assert payload["model"] == "qwen/qwen3.8-27b"
        assert payload["text"]["format"]["strict"] is True
        return response({"points": [{"text": "Ý chính", "evidence": [
            {"chunk_id": "c", "block_id": "b", "quote": "Nội dung"}]}]})
    mock_client(monkeypatch, provider)
    draft, meta = transport.generate_summary(settings(summary_reasoning_effort="none"), [])
    assert draft.points[0].text == "Ý chính" and meta["input_tokens"] == 80


@pytest.mark.parametrize("error", [httpx.ConnectTimeout, httpx.ReadTimeout])
def test_timeouts_are_distinct_from_network_and_credentials(monkeypatch, error):
    def provider(req):
        raise error("private-secret", request=req)
    mock_client(monkeypatch, provider)
    with pytest.raises(transport.GenerationError, match="quá thời gian chờ") as exc:
        transport.generate_summary(settings(), [])
    assert "private-secret" not in str(exc.value)


@pytest.mark.parametrize("status,code,expected", [
    (400, "json_validate_failed", "JSON đúng cấu trúc"),
    (401, "", "từ chối khóa"),
    (504, "", "hết thời gian xử lý"),
    (429, "", "giới hạn tần suất"),
])
def test_provider_failures_are_not_blindly_retried(monkeypatch, status, code, expected):
    calls = []
    def provider(req):
        calls.append(req)
        return httpx.Response(status, json={"error": {"code": code, "message": "private-secret"}})
    mock_client(monkeypatch, provider)
    with pytest.raises(transport.GenerationError, match=expected) as exc:
        transport.generate_summary(settings(), [])
    assert len(calls) == 1 and "private-secret" not in str(exc.value)


def test_size_retry_cannot_reset_expired_deadline(monkeypatch):
    clock = iter([0, 0, 91])
    monkeypatch.setattr(transport.time, "monotonic", lambda: next(clock))
    calls = []
    def provider(req):
        calls.append(req)
        return httpx.Response(413, json={"error": {"message": "Request too large (TPM): Limit 6000, Requested 7000"}})
    mock_client(monkeypatch, provider)
    with pytest.raises(transport.GenerationError, match="quá thời gian chờ"):
        transport.generate_summary(settings(), [])
    assert len(calls) == 1


@pytest.mark.parametrize("daily,wait,expected", [(False, "4", 2), (True, "4", 1), (False, "65", 1)])
def test_only_short_minute_limits_retry_once(monkeypatch, daily, wait, expected):
    calls, sleeps = [], []
    monkeypatch.setattr(transport.time, "sleep", sleeps.append)
    def provider(req):
        calls.append(req)
        kind = "tokens per day" if daily else "tokens per minute"
        return httpx.Response(429, headers={"retry-after": wait}, json={
            "error": {"message": f"Rate limit reached on {kind}. private-secret"}})
    mock_client(monkeypatch, provider)
    with pytest.raises(transport.GenerationError) as exc:
        transport.generate_summary(settings(), [])
    assert len(calls) == expected
    assert len(sleeps) == expected - 1
    assert "private-secret" not in str(exc.value)


def test_short_limit_can_recover_without_changing_request(monkeypatch):
    calls, sleeps = [], []
    monkeypatch.setattr(transport.time, "sleep", sleeps.append)
    def provider(req):
        calls.append(json.loads(req.content))
        if len(calls) == 1:
            return httpx.Response(429, headers={"retry-after": "2"}, json={
                "error": {"message": "Rate limit on tokens per minute"}})
        return response({"points": [{"text": "Ý chính", "evidence": [
            {"chunk_id": "c", "block_id": "b", "quote": "Nội dung"}]}]})
    mock_client(monkeypatch, provider)
    draft, _ = transport.generate_summary(settings(), [])
    assert draft.points[0].text == "Ý chính"
    assert calls[0] == calls[1] and sleeps == [2.25]
