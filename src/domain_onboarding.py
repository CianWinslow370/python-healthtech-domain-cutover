"""Appointment notifications plus sending-domain setup."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any

import requests


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status
        self.detail = detail


class InfraiClient:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc/v1"):
        self.key = key
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, *, json: dict[str, Any] | None = None,
                params: dict[str, Any] | None = None, idempotency_key: str | None = None) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        for attempt in range(3):
            response = requests.request(method=method, url=f"{self.base_url}{path}",
                                        headers=headers, json=json, params=params, timeout=20)
            envelope = response.json()
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                if response.status_code >= 500:
                    raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, response.status_code)
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, response.status_code)
            if response.status_code == 429 and attempt < 2:
                retry_after = response.headers.get("Retry-After")
                time.sleep(float(retry_after) if retry_after else 2**attempt)
                continue
            return envelope.get("data") or {}
        raise InfraiError("RATE_LIMITED", {"message": "retry budget exhausted"}, 429)


@dataclass(frozen=True)
class Appointment:
    patient_email: str
    patient_name: str
    clinician: str
    starts_at: str
    manage_url: str


def notification_for(appointment: Appointment) -> dict[str, str]:
    """Return only the operational details a patient needs for an appointment."""
    return {
        "to": appointment.patient_email,
        "subject": f"Appointment confirmed with {appointment.clinician}",
        "body": (
            f"Hi {appointment.patient_name}, your appointment with {appointment.clinician} "
            f"is confirmed for {appointment.starts_at}. Manage it here: {appointment.manage_url}"
        ),
    }


def configure_domain(client: InfraiClient, domain: str, zone_id: str) -> dict[str, Any]:
    """Write the three records, then ask the email service to verify the domain."""
    records = [
        {"record_type": "TXT", "name": domain, "content": "v=spf1 include:infrai.cc ~all"},
        {"record_type": "CNAME", "name": f"_dkim.{domain}", "content": "dkim.infrai.cc"},
        {"record_type": "TXT", "name": f"_dmarc.{domain}", "content": "v=DMARC1; p=none"},
    ]
    for record in records:
        client.request("PUT", "/v1/dns/record/upsert", json={"zone_id": zone_id, **record},
                       idempotency_key=f"{domain}:{record['name']}:{record['record_type']}")
    verification = client.request("POST", "/v1/email/domain/verify", json={"domain": domain})
    return {"domain": domain, "verification": verification.get("verification", verification)}


def send_appointment(client: InfraiClient, appointment: Appointment) -> dict[str, Any]:
    payload = notification_for(appointment)
    return client.request("POST", "/v1/email/send", json=payload,
                          idempotency_key=f"appointment-confirmation:{appointment.patient_email}:{appointment.starts_at}")


def main() -> None:
    key = os.environ.get("INFRAI_API_KEY")
    domain = os.environ.get("SENDING_DOMAIN")
    zone_id = os.environ.get("DNS_ZONE_ID")
    recipient = os.environ.get("DEMO_EMAIL_TO")
    if not key or not domain or not zone_id or not recipient:
        raise SystemExit("Set INFRAI_API_KEY, SENDING_DOMAIN, DNS_ZONE_ID, and DEMO_EMAIL_TO")
    client = InfraiClient(key, base_url="https://api.infrai.cc/v1")
    print(configure_domain(client, domain, zone_id))
    appointment = Appointment(recipient, "Alex", "Dr. Chen", "2026-11-04 09:30", "https://clinic.example/manage/abc")
    print(send_appointment(client, appointment))


if __name__ == "__main__":
    main()
