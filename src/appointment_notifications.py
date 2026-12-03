"""Generate patient-safe appointment notifications through Infrai routing."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any, Callable

import httpx
from openai import OpenAI

INFRAI_BASE_URL = "https://api.infrai.cc/v1"


class InfraiError(RuntimeError):
    """An API envelope reported a business error."""

    def __init__(self, code: str, detail: Any, status_code: int) -> None:
        super().__init__(f"Infrai request failed: {code}")
        self.code = code
        self.detail = detail
        self.status_code = status_code


@dataclass(frozen=True)
class AppointmentRequest:
    patient_first_name: str
    appointment_day: str
    appointment_time: str
    clinic_name: str
    channel: str = "sms"


@dataclass(frozen=True)
class NotificationDraft:
    subject: str
    body: str


def _envelope(response: httpx.Response) -> dict[str, Any]:
    """Decode the application envelope before considering HTTP status."""
    payload = response.json()
    if not payload.get("ok"):
        error = payload.get("error") or {}
        raise InfraiError(
            str(error.get("code", "REQUEST_REJECTED")),
            error,
            response.status_code,
        )
    return payload


def set_chat_routing(
    key: str,
    exclude: list[str] | None = None,
    transport: Callable[..., httpx.Response] | None = None,
) -> dict[str, Any]:
    """Choose account routing for chat without changing the application client."""
    body: dict[str, Any] = {"capability": "chat.completions"}
    if exclude:
        body["exclude"] = exclude
    headers = {"Authorization": f"Bearer {key}"}
    request = transport or httpx.request
    for attempt in range(3):
        response = request(
            method="PUT",
            url=f"{INFRAI_BASE_URL}/account/routing/set",
            headers=headers,
            json=body,
            timeout=15.0,
        )
        if response.status_code != 429:
            return _envelope(response)
        delay = response.headers.get("Retry-After")
        time.sleep(float(delay) if delay else 2**attempt)
    return _envelope(response)


def draft_notification(
    request: AppointmentRequest,
    client: OpenAI | None = None,
) -> NotificationDraft:
    """Turn an appointment record into a concise, patient-safe message."""
    if request.channel not in {"sms", "email"}:
        raise ValueError("channel must be sms or email")
    ai = client or OpenAI(
        base_url="https://api.infrai.cc/v1",
        api_key=os.environ["INFRAI_API_KEY"],
    )
    completion = ai.chat.completions.create(
        model="auto",
        messages=[
            {
                "role": "system",
                "content": (
                    "Write patient-safe operational appointment reminders. "
                    "Do not diagnose, infer medical conditions, or include sensitive details. "
                    "Return exactly two lines: Subject: ... and Message: ..."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Patient first name: {request.patient_first_name}\n"
                    f"Appointment date: {request.appointment_day}\n"
                    f"Appointment time: {request.appointment_time}\n"
                    f"Clinic: {request.clinic_name}\n"
                    f"Channel: {request.channel}"
                ),
            },
        ],
    )
    text = completion.choices[0].message.content or ""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 2 or not lines[0].startswith("Subject:") or not lines[1].startswith("Message:"):
        raise ValueError("model response must contain Subject and Message lines")
    return NotificationDraft(subject=lines[0][len("Subject:") :].strip(), body=lines[1][len("Message:") :].strip())


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    set_chat_routing(key)
    draft = draft_notification(
        AppointmentRequest("Mina", "2026-11-04", "09:30", "Harbor Health")
    )
    print(draft.subject)
    print(draft.body)


if __name__ == "__main__":
    main()
