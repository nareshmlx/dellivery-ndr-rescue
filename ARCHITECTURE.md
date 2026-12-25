# Architecture

One Python process with no dependencies. A web server, a poller and a reminder timer share one agent and one SQLite file.

```mermaid
flowchart LR
  TMS[Dellivery TMS] -->|poll NDR feed| P[Poller]
  G[Eval hooks] --> A
  P --> A[Agent]
  C[Customer web chat] <--> A
  R[Reminder timer] --> A
  A --> U[Rules, then optional LLM]
  A -->|one write per action| T[TMS client]
  T --> TMS
  A <--> D[(SQLite)]
  D --> O[Ops console]
  O -->|take over, reply| A
```

| File | Job |
|---|---|
| `app/server.py` | HTTP routes. No business rules |
| `app/agent.py` | Every decision: what to say, when to write, when to stop |
| `app/understand.py`, `app/words.py` | Customer message to intent, day, slot and address, by rules |
| `app/llm.py` | Optional fallback when the rules find nothing |
| `app/templates.py` | Every sentence the bot can say, in 4 languages |
| `app/dates.py` | Which days can be booked, in IST |
| `app/tms_client.py` | Retries, rate limit, paging, idempotent writes |
| `app/storage.py`, `app/metrics.py` | The database, and the numbers on the console |
| `app/loops.py` | Poller and reminder timer |
| `app/masking.py`, `app/config.py` | Hiding personal data; settings |

## A conversation

Opener → the customer answers → draft → read-back → the customer says yes → TMS write → "done".

Nothing is written before the yes, and "done" is only sent once the TMS shows the change. Details that arrive with a yes ("yes, tomorrow evening") make a new draft instead of a write.

States: `awaiting_reply`, `draft_pending`, `resolved`, `closed` (abuse), `opted_out`, `needs_ops`, `human`.

## Writing exactly once

The TMS sometimes applies a write and loses the answer, so a simple retry would book the courier twice. Five things prevent that:

1. **A fixed key.** `{tenant}:{ndr_id}:{action}` is the same for every try and after a restart. The TMS dedupes on it.
2. **A row before the call.** The write is saved as `pending` under that key, which is the table's primary key. A confirmed row is never sent again.
3. **Read before retry.** After an unclear answer (timeout or 5xx), we read the shipment and stop if the change is there.
4. **Check the answer.** A reused key makes the TMS replay its old answer with a 200, so we check that the shipment shows what we asked for.
5. **One message at a time.** A lock per conversation means a double tap on "yes" can't start two writes.

If every try fails, the chat goes to the desk with the error. If the process dies mid-write, the pending write is finished at startup with the same key.

Tested with 25% errors and 35% lost responses, and with the TMS's own dedupe switched off.

## Personal data

- The LLM gets a masked message only: name, address, phone, pincode and email are replaced. Messages that look like an address, and all address conversations, never go to it.
- Our logs show every step (web requests, TMS calls, what the bot understood, state changes, writes) but never message text. A filter also masks long numbers and API keys. They go to the screen and to a file next to the database, 5 MB each, last 5 kept.
- Opt-outs are stored as a hash of the phone number and checked before every send.
- The TMS key given to the eval hook is stored in the database, because later writes need it. It is never logged or shown. In production it would go in a secret store.

## Promises

Replies come only from templates, and none mentions discounts, refunds or free delivery. A guard checks each bot message anyway, and also blocks the desk's own messages, because a desk agent once offered 10% off.

## Trade-offs

| Choice | Gain | Cost |
|---|---|---|
| Web chat, not WhatsApp | Works now; WhatsApp Business needs approval | Customers must open a link |
| Rules first, LLM as fallback | Most messages cost ₹0, same answer every time | New wording needs a word-list entry or the LLM |
| Templates, not free text | No wrong promises | Less natural, so they are written short, like text messages |
| Polling, with the webhook only as a nudge | Never misses an event | Up to 2 minutes slower |
| SQLite and one process | Nothing to run or install | One instance only; more would need Postgres |
| No second write after a change of mind | No double booking | The desk handles it |

## Known limits

- Names the customer types that aren't on the order are masked only after "my name is" and similar phrases.
- A customer who opted out elsewhere is noticed when the TMS refuses the write, not before the first message.
- There are no quiet hours: a failed attempt at 9 PM gets a message at 9 PM.
