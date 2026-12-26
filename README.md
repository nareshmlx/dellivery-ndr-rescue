# Dellivery NDR rescue

When a cash-on-delivery parcel can't be delivered, this agent messages the customer on a web chat, in English, Hinglish, Hindi or Tamil. It agrees a fix (new slot, corrected address, online payment or a return), reads it back, and writes it to Dellivery's TMS exactly once. The NDR desk watches everything on a console and can take over any chat.

- **Watch the 1-minute demo:** [docs/demo.mp4](docs/demo.mp4)
- How it works and why: [ARCHITECTURE.md](ARCHITECTURE.md)
- The client problem and scope: [docs/discovery.md](docs/discovery.md)
- What the TMS really answers: [docs/tms-notes.md](docs/tms-notes.md)

## Run it

You need Python 3.9 or newer. There is nothing to install.

```bash
cp .env.example .env
curl -X POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants \
  -H 'Content-Type: application/json' -d '{"name":"ndr-rescue"}'
# put the api_key from the answer in .env as TMS_API_KEY, and set EVAL_HOOKS_ENABLED=true
python3 -m app.server
```

Open <http://localhost:8000/ops>, press **Start** under "Start a demo", then **Open the customer's chat** and answer as the customer.

## Test it

```bash
python3 -m unittest discover -s tests -t .        # all tests, no network
python3 scripts/eval_samples.py                   # the 300 sample conversations
python3 scripts/eval_samples.py --chaos           # same, with a TMS that fails and loses answers
python3 scripts/live_check.py http://localhost:8000   # a running server against the real sandbox
```

| Check (last run 26 Dec 2026) | Result |
|---|---|
| 300 samples | 300 right |
| 300 samples, 20% errors and 30% lost responses | 300 right, never two writes |
| Live check, 6 cases in 4 languages, real sandbox | 24 of 24 |
| 119 free-form phrasings, first try on 25 Dec, before tuning on them | 100 right (84%) |
| 160 new whole chats, first try on 25 Dec, before fixing the misses | 148 right (92%) |

The samples follow templates, so 100% there says little about real customers. The last two rows are the more honest numbers. Messages the rules miss get a clarifying question, then go to the desk. With an LLM configured, it is tried first.

## Settings

All settings are environment variables; [.env.example](.env.example) lists every one. The main ones:

| Variable | What it does |
|---|---|
| `EVAL_HOOKS_ENABLED` | `true` turns on `/api/eval/*`; otherwise those paths answer 404 |
| `TMS_API_KEY` | Our sandbox key, for the poller and the demo form. Without it the poller is off |
| `DB_PATH` | The SQLite file. On a host, put it on a persistent disk |
| `LOG_LEVEL`, `LOG_FILE` | `INFO` by default. The file is `app.log` next to the database unless you set another |
| `OPS_PASSWORD` | Password for `/ops` (any user name). Empty means no login |
| `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL` | Optional LLM fallback: `openai` (any compatible API) or `anthropic` |
| `LLM_PRICE_IN_PER_M`, `LLM_PRICE_OUT_PER_M` | The model's price, in dollars per million tokens. Without it, cost shows as 0 |
| `REMINDER_AFTER_MINUTES`, `HANDOFF_AFTER_MINUTES` | Silence before the one reminder, then before the desk gets it |
| `POLL_BACKLOG_LIMIT` | How many old NDRs to take on. NDRs under 2 hours old are always contacted |

Tone, languages and allowed actions per brand are in [config/brands.json](config/brands.json).

## Eval hooks

```bash
curl -X POST $URL/api/eval/conversations -H 'Content-Type: application/json' -d '{"awb":"...","tms_api_key":"..."}'
curl -X POST $URL/api/eval/conversations/$ID/messages -H 'Content-Type: application/json' -d '{"text":"kal shaam ko bhej do"}'
```

The second call answers after the TMS write has finished, including retries. Allow a timeout of 60 seconds or more.

## Deploy

The [Dockerfile](Dockerfile) works on Railway, Render or any Docker host. Use an always-on plan, because the poller and reminders run inside the process. Attach a persistent disk at `/data`, set the variables above, and run **one** instance. Then run `scripts/live_check.py` against the live link.

Optional: register the webhook, so new NDRs are picked up sooner. Polling works without it.

```bash
curl -X POST https://d2fx6o52qv8n2b.cloudfront.net/v1/webhooks -H "Authorization: Bearer $TMS_API_KEY" \
  -H 'Content-Type: application/json' -d '{"url":"https://YOUR-APP/api/webhooks/tms"}'
```

## Reading the logs

Every step goes to the screen (Railway and Render show it under Logs) and to `data/app.log`.

```
tail -f data/app.log                      # watch it live
grep "DLVS1234" data/app.log              # everything that happened to one shipment
grep "conv=<chat id>" data/app.log        # one chat; the id is in the /chat/ link
grep -E "WARNING|ERROR" data/app.log      # only problems
```

The logs never hold message text, names, phone numbers, addresses or keys. To read what was said, open the chat in `/ops`.
