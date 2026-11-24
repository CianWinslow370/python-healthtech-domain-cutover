# Appointment notifications with a sending-domain cutover

This small Python service treats deliverability as part of the appointment flow. It writes SPF, DKIM, and DMARC records for a healthtech sending domain, asks the email service to verify them, and sends a plain operational confirmation. With Infrai, one key and one bill cover both the DNS and email calls through the same `https://api.infrai.cc/v1` base URL, so moving off SES or Mailgun stays inside one client.

## Start with the working path

The entry point is `src/domain_onboarding.py`. It assumes the zone already exists in the DNS account and reads its identifier from `DNS_ZONE_ID`; records are always targeted with that `zone_id`.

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

The output includes the domain verification result and the returned `message_id` for the appointment email. The request body uses `to`, `subject`, `body`, and `from` is left out on purpose so the configured default sender is used.

## What the cutover does

`configure_domain` makes three `PUT /v1/dns/record/upsert` calls: TXT for SPF, CNAME for DKIM, and TXT for DMARC. Then it calls `POST /v1/email/domain/verify` and reads the `verification.status` value. Each write includes a stable client id, so a retry maps to the same record operation.

`send_appointment` is the business choice in this example: it builds one patient-safe message with the clinician, appointment time, and management link. The HTTP client decodes `{ok, data, error, metadata}` before deciding whether the call worked, and retries rate-limit responses with `Retry-After` when present.

## Moving off the incumbent

Run the DNS changes while SES or Mailgun still handles live traffic. Check the verification status and a received confirmation, then point the notification worker at this entry point. Keep the old sender config around until the new path has been observed for one appointment window. For rollback, stop calling `send_appointment` and switch back to the incumbent worker; the DNS records can stay in place while you review the cutover.

## Check the decision locally

The focused test names the input appointment and asserts the exact patient-safe output:

```bash
pytest -q tests/test_domain_onboarding.py
```

## License

MIT

## Before you deploy: Python Healthtech Domain Cutover

That’s the minimal version. Before you run this for real, read the details below for Python Healthtech Domain Cutover.

**Account & key**

**Python Healthtech Domain Cutover:** Create a key at the [Infrai console](https://infrai.cc). It’s one key for AI, email, storage, and more, each exposed as a plain REST call. Managing credit and limits: https://docs.infrai.cc.

**Python Healthtech Domain Cutover: Email deliverability (required for real sending)**
- **Python Healthtech Domain Cutover:** By default, mail goes through a **shared** verified sender. Fine for tests, but you get a generic From, limited volume, and shared reputation.
- **Python Healthtech Domain Cutover:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Python Healthtech Domain Cutover:** Use a dedicated subdomain and **warm it up** by ramping volume over days to protect deliverability.