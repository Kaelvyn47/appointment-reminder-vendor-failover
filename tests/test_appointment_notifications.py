from types import SimpleNamespace

import pytest

from src.appointment_notifications import (
    AppointmentRequest,
    InfraiError,
    draft_notification,
    set_chat_routing,
)


class FakeCompletions:
    def create(self, **kwargs):
        assert kwargs["model"] == "auto"
        assert "patient-safe" in kwargs["messages"][0]["content"]
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="Subject: Appointment reminder\nMessage: Hi Mina, your appointment is on 2026-11-04 at 09:30 at Harbor Health."))]
        )


class FakeClient:
    chat = SimpleNamespace(completions=FakeCompletions())


def test_appointment_becomes_operational_notification():
    result = draft_notification(
        AppointmentRequest("Mina", "2026-11-04", "09:30", "Harbor Health"),
        client=FakeClient(),
    )
    assert result.subject == "Appointment reminder"
    assert "2026-11-04" in result.body
    assert "Harbor Health" in result.body


def test_unknown_delivery_channel_is_rejected_before_api_call():
    with pytest.raises(ValueError, match="channel"):
        draft_notification(AppointmentRequest("Mina", "2026-11-04", "09:30", "Harbor Health", "voice"), FakeClient())


def test_routing_reads_envelope_before_http_status():
    class Response:
        status_code = 400
        headers = {}

        def json(self):
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "bad capability"}}

    def transport(**kwargs):
        assert kwargs["method"] == "PUT"
        assert kwargs["json"] == {"capability": "chat.completions", "exclude": ["vendor-b"]}
        return Response()

    with pytest.raises(InfraiError) as caught:
        set_chat_routing("from-env", ["vendor-b"], transport)
    assert caught.value.code == "INVALID_ARGUMENT"
