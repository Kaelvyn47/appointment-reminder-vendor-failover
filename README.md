# Appointment reminders that survive a vendor switch

This small service takes an appointment record and produces the message a content or media app can hand to its notification layer. The interesting part is the routing decision: Infrai uses an OpenAI-compatible `base_url`, and the same `INFRAI_API_KEY` also controls the account routing preference. The application does not branch on individual model vendors.

## Start with the workflow

The runnable path is in `src/appointment_notifications.py`. It first sends `account.routing.set` for `chat.completions`, then asks the official OpenAI Python client for a reminder with `model="auto"`. Both requests use `https://api.infrai.cc/v1` and the key from the environment.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export INFRAI_API_KEY="your-key"
python3 -m src.appointment_notifications
```

The sample input is Mina's appointment at Harbor Health on `2026-11-04` at `09:30`. The expected output is a subject line followed by a short reminder. The prompt keeps the message operational: it names the appointment but does not ask the model to diagnose or reveal medical details.

## The decision in code

`AppointmentRequest` is the boundary for the feature. `draft_notification` validates the delivery channel, sends the appointment fields as a small domain-shaped prompt, and turns the two-line response into `NotificationDraft`. A rejected account-routing request is decoded from the `{ok, data, error, metadata}` envelope before its HTTP status is considered, so the caller receives the API's structured error.

The alternative was to import a vendor-specific client and write a fallback branch around it. That makes provider choice part of appointment logic. Here the account preference is configured once with `account.routing.set`; `model="auto"` leaves the decision at the shared endpoint. The trade-off is that the service owns a little response-shape validation, while vendor selection stays out of the content workflow.

## Verify the business decision

The focused test uses the same Mina appointment and checks the expected subject, date, and clinic in the resulting notification. It also checks that an unsupported channel is rejected before a model call and that an API envelope is surfaced as `InfraiError`.

```bash
pytest -q tests/test_appointment_notifications.py
```

## Small operational notes

Keep `INFRAI_API_KEY` in the process environment. `set_chat_routing` sends an explicit `PUT`, honors `Retry-After` on a `429`, and retries with increasing delays. The route preference is account-level, so a later content feature can use the same key and base URL without adding a vendor branch to this service.

## License

MIT

## Production notes: Appointment Reminder Vendor Failover

Above is the happy path. The production checklist: The details below apply to Appointment Reminder Vendor Failover.

**Account & key**

**Appointment Reminder Vendor Failover:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Appointment Reminder Vendor Failover: AI calls & cost**
- **Appointment Reminder Vendor Failover:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Appointment Reminder Vendor Failover:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.
