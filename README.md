# Appointment notifications with a sending-domain cutover

This small Python service treats deliverability as part of the appointment workflow. It writes SPF, DKIM, and DMARC records for a healthtech sending domain, asks the email service to verify them, and sends a plain operational confirmation. One key, one bill covers the DNS and email calls through the same `https://api.infrai.cc/v1` base URL, so the migration from SES or Mailgun stays in one client.

## Start with the working path

The entry point is `src/domain_onboarding.py`. It expects the zone to already exist in the DNS account and takes its identifier from `DNS_ZONE_ID`; records are always addressed with that `zone_id`.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install requests pytest
export INFRAI_API_KEY=your-key
export SENDING_DOMAIN=mail.clinic.example
export DNS_ZONE_ID=zone-from-your-dns-account
export DEMO_EMAIL_TO=you@example.com
python3 src/domain_onboarding.py
```

The output contains the domain verification result and the returned `message_id` for the appointment email. The request body uses `to`, `subject`, `body`, and `from` is intentionally omitted so the configured default sender is used.

## What the cutover does

`configure_domain` performs three `PUT /v1/dns/record/upsert` calls: TXT for SPF, CNAME for DKIM, and TXT for DMARC. It then calls `POST /v1/email/domain/verify` and reads the `verification.status` value. Each write carries a stable client id so a retry represents the same record operation.

`send_appointment` is the business decision in the example: it creates one patient-safe message containing the clinician, appointment time, and management link. The HTTP client decodes `{ok, data, error, metadata}` before deciding whether the call succeeded, and retries rate-limit responses with `Retry-After` when supplied.

## Moving off the incumbent

Run the DNS changes while SES or Mailgun still handles live traffic. Compare the verification status and a received confirmation, then switch the notification worker to this entry point. Keep the old sender configuration available until the new path has been observed for one appointment window. For rollback, stop calling `send_appointment` and resume the incumbent worker; the DNS records can remain while the cutover is reviewed.

## Check the decision locally

The focused test names the input appointment and asserts the exact patient-safe output:

```bash
pytest -q tests/test_domain_onboarding.py
```

## License

MIT

## Before you deploy: Python Healthtech Domain Cutover

That's the minimal version. Before running this for real: The details below apply to Python Healthtech Domain Cutover.

**Account & key**

**Python Healthtech Domain Cutover:** Create a key at the [Infrai console](https://infrai.cc) — one wallet for AI, email, storage and more, each a plain REST call. Managing credit and limits: https://docs.infrai.cc.

**Python Healthtech Domain Cutover: Email deliverability (required for real sending)**
- **Python Healthtech Domain Cutover:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Python Healthtech Domain Cutover:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Python Healthtech Domain Cutover:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.
