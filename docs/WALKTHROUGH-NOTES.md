# Walkthrough notes

Study notes for the 20-minute walkthrough. One section per stage, growing as the project grows.

## Stage 1: the TMS client (`app/tms_client.py`)

### What it does
Every call to Dellivery's TMS goes through one class, `TMSClient`. Nothing else in the app talks to the TMS directly, so all the rules the TMS team gave on the kick-off call live in one file.

| Rule from the kick-off call | Where it lives |
|---|---|
| 30 requests a minute per key | `TokenBucket`, one per API key (`bucket_for`), set to 25/min for headroom |
| It returns 500s, retry | `request()` retries 500/502/503/504, timeouts and dropped connections with backoff 1s, 2s, 4s, 8s plus jitter, up to 5 tries |
| 429 means slow down | waits the `Retry-After` the TMS sends, then retries |
| Paginated, 50 a page | `iter_ndrs()` follows `next_page` until it is null |
| Send an Idempotency-Key or we double-book | `write()` sends the same key on every retry of one write |
| Use the pincode endpoint before writing an address | `pincode_serviceable()` |

### The idempotent write, step by step (the most important part)
1. The caller picks a fixed key for the write, for example `tenant:NDR123:reattempt`. The same intended write always gets the same key.
2. `write()` POSTs with that key in the `Idempotency-Key` header.
3. If the TMS answers 200 and the answer shows our change, done. (Stage 2 corrected this step: we first thought 409 meant "already seen this key". It means the customer opted out, so it is a rejection.)
4. If the response is lost (timeout, connection reset) or it's a 500, the write may or may not have happened. Before trying again, `write()` reads the shipment back (`get_shipment`). If the change is already there, it stops and reports "confirmed by read-back".
5. Otherwise it retries with the **same** key, so even if the read-back missed it, the TMS dedupes.
6. After the last try it reads back once more, because the last try may have worked too.
7. A 400 or 404 is never retried: the request itself is wrong, so retrying can't help.

Two layers of protection: the TMS dedupes on the key, and we check before we resend. Either one alone prevents a double booking. The stress test proves it with the TMS dedupe switched off.

### Why the read-back check is strict
`write_applied()` only says "yes, it's there" when it is sure (the exact date and slot, the exact pincode). A wrong "yes" would skip a real write; a wrong "no" is harmless because the retry reuses the key.

### Why the rate limiter is per key
The graders call the eval hooks with their own TMS key. Each key has its own 30/min budget at the TMS, so each key gets its own bucket in our app. Our poller's key and a grader's key never slow each other down.

### The fake TMS (`tests/fake_tms.py`)
An in-memory copy of the TMS that misbehaves on purpose: random 500s, "lost responses" (applies the write, then times out), 429s, and dedupe that can be switched off. Tests use a fake clock, so minutes of backoff run in milliseconds.

Key test: `test_stress_never_double_books` runs 2,000 writes (20 seeds, 50 shipments, dedupe on and off) at 25% errors and 35% lost responses, with and without TMS dedupe, and checks two things for every shipment: never more than one write, and when we say "done" it really happened.

### Questions the walkthrough may ask
1. **"The TMS applied a reschedule but the response was lost. Walk me through what your code does."** Read back the shipment; if the date and slot are there, stop. If not, resend with the same Idempotency-Key, and the TMS dedupes. Then one last read-back if every try failed.
2. **"Why 25 requests a minute and not 30?"** Headroom: clock drift between us and the TMS, and more than one process could share a key. A 429 costs more time than running a little under the limit.
3. **"Why not retry a 400?"** A 400 means the request is wrong (bad date, bad pincode). Sending it again gets the same answer and burns rate limit. We log it and show it to the desk instead.
4. **"What does jitter do?"** Spreads retries out so many failed calls don't all hit the TMS again at the same instant.

### Known gap (closed in stage 2)
The client was first written without knowing the sandbox's response shapes. Stage 2 fixed that.

## Stage 2: the real sandbox (`docs/tms-notes.md`)

**What was done.** Created a key, called every endpoint, wrote down the real answers, then made the client and the fake TMS match them.

**What it changed.** Three wrong guesses in the client:
- 409 means `OPTED_OUT`. We had treated it as success and would have said "booked" when nothing was.
- Reusing a key with different details gives a 200 with the *old* answer. So `write()` now checks the answer with `write_applied()`.
- The return status is `RTO_CONFIRMED`; our check looked for the word "rto" and would never have matched.

**Questions**
1. *"Your tests passed before this. Why weren't they enough?"* The fake TMS shared my wrong guesses. Tests only prove the code matches the fake, so the fake has to be copied from the real system.
2. *"Is a 200 enough to say done?"* No. The answer must show the date and slot we asked for.

## Stages 3 and 4: settings, database, masking (`config.py`, `storage.py`, `masking.py`)

**What it does.** `Config` has one field per environment variable. `Store` holds all SQL. `begin_write()` saves a write before the TMS is called; `idempotency_key` is the primary key, so the database refuses a second row.

**Questions**
1. *"Why SQLite?"* One process and small data. Nothing to run. To use more than one instance I'd move to Postgres, and only `storage.py` would change.
2. *"Where is the TMS key kept?"* In the environment for ours, and in the conversation row for a grader's key, because later writes need it. Never in logs or in console answers.

## Stage 5: understanding the customer (`understand.py`, `words.py`, `dates.py`)

**What it does.** Turns a message into an intent plus details. The order of checks is the design:
1. STOP first. Only the word alone or a clear phrase, so "stop wasting my time" is anger, not an opt-out.
2. Address, so its numbers aren't read as dates.
3. Abuse and off-topic, unless there is something useful: "you idiots, come tomorrow evening" is a booking.
4. Return, prepaid, day and slot, money, yes and no.

`dates.py` holds the booking rule. A Sunday asked for on a Friday becomes Monday. Asked for on a Thursday it becomes **Saturday**, because Monday is 4 days away and the TMS refuses it.

**Questions**
1. *"What does 'parso' said on a Friday do?"* It means Sunday. `problem_with()` says "sunday", `nearest_allowed()` gives Monday, and the customer sees that in the read-back before anything is written.
2. *"Why rules and not an LLM?"* Free, fast, the same answer each time, and I can test every phrase. The cost is new wording: about 84% on phrasings I hadn't seen, against 100% on the samples.
3. *"Why does Hindi need its own word matching?"* Python's `\b` treats Hindi and Tamil vowel signs as word breaks. Tamil also glues endings onto words, so there only the start must match.

## Stage 6: the agent and write-back (`agent.py`, `templates.py`)

**What it does.** `handle_message()` → `_react()` (opt-out, takeover, language, finished chats) → `_decide()` (one intent, one next step) → `_next_step()` (ask or read back) → `_commit()` and `_write()` after a yes. `_send()` is the only way a bot message leaves, so the opt-out and money checks can't be skipped.

**Questions**
1. *"How is STOP enforced everywhere?"* It is the first check on every message, `_send()` checks the list again, the reminder checks it, and the desk is refused too. We save the opt-out before calling the TMS, so it holds even if the TMS is down, and we keep retrying the TMS call.
2. *"The customer changes their mind after the booking. What happens?"* No second write. It goes to the desk as `changed_after_booking`.
3. *"The server crashes after the TMS accepted the write but before you saved it."* The row is still `pending`. At startup `finish_interrupted_writes()` sends it again with the same key, the TMS replays its answer, and the customer gets "done". One booking.

## Stage 7: the web server and eval hooks (`server.py`)

**What it does.** A table of routes, each a short function. The eval hooks call the same agent as the chat. The second hook answers only after the write has finished.

**Question:** *"What if the grader starts the same AWB twice?"* If the customer hasn't answered yet, they get the same conversation, not a second opener. Otherwise a new one starts, but the write key is per NDR, so it still can't book twice.

## Stage 8: the eval (`scripts/eval_samples.py`)

**What it does.** Plays all 300 samples and looks at what reached the fake TMS, not at what the bot said. `--chaos` adds failures.

**Question:** *"100%. Do you believe it?"* On these samples, yes, but they come from templates. I wrote 119 other phrasings first and tested after: 84%. That is closer to what real customers will give us.

## Stage 9: poller and reminders (`loops.py`)

**What it does.** Each cycle reads the **last** page first, because new NDRs are added at the end, then continues the sweep from a saved page. If a cycle is full it stays on the same page, so nothing is skipped.

**Question:** *"Why not start at page 1 each time?"* With 40 pages and 5 per cycle, a new NDR could wait 16 minutes. The last page is one extra request.

## Stages 10 and 11: chat and console (`static/`, `metrics.py`)

**What it does.** Two plain HTML pages that poll JSON. Text is always added with `textContent`, so a customer can't inject code into the desk's screen. Every metric is defined at the top of `metrics.py`.

**Questions**
1. *"Why does 'median attempt to first message' show many hours in the demo?"* The sandbox events were 1 to 5 days old when we picked them up. New NDRs show the real number.
2. *"What happens on takeover?"* The bot stores messages but stays silent. STOP still works. The desk can't promise discounts either.

## Stage 12: LLM fallback (`llm.py`)

**What it does.** Runs only if the rules return `unknown` and nothing looks like an address. It returns JSON; the code checks every field; the result is still read back to the customer.

**Questions**
1. *"What exactly do you send?"* The masked message, the weekday, and what we're waiting for. An early draft sent the bot's last question too, which can contain the address. I changed that to a fixed description, and a test checks the real request.
2. *"How is cost per rescue worked out?"* Tokens × price × exchange rate for each call, added up and divided by rescued shipments. It covers AI cost only, not message fees or desk time.

## Stage 15: brand settings (`config/brands.json`)

Tone, languages and allowed actions per brand. If a brand doesn't allow an action, the chat goes to the desk. Left out: voice calls.

## Wording pass: making the chat sound human (`templates.py`, `chat.html`)

**What changed.** The first version was correct but read like a form. Now the bot says hello and asks its question in two short messages, says "tomorrow evening (Saturday, 26 December)" instead of only a date, uses a different closing question for each action ("Shall I book it?", "Is that right?"), and reminds cash customers of the amount. The chat page shows "typing…" before each reply. The replies are still fixed templates.

**Questions**
1. *"Does it pretend to be a person?"* No. It introduces itself as Dellivery's delivery assistant. "Are you a bot?" gets "I'm Dellivery's automated assistant", and it offers a real person.
2. *"Why keep the date next to 'tomorrow'?"* A customer may read the message after midnight. The date removes the doubt.
3. *"Is the typing pause slowing the tests or the eval hooks?"* No. It is only in the chat page. The hooks answer as soon as the write is done.
4. *"How does a chat end?"* The bot says goodbye once. After that, "okay" and "thanks" get no reply. "When will it come?" repeats the booking. A question the bot can't answer goes to the desk as `question_after_booking`, so nobody is ignored. STOP still works at any time.

## Logging (`masking.py`, `storage.py`)

**What it does.** Writes one line per step: web request, TMS call with its time, what the bot understood, every state change and every timeline event. Most of it comes from three places everything already passes through (`Store.add_event`, `Store.update`, `TMSClient._send_once`), so a new feature is logged without extra work.

**Questions**
1. *"A customer says the wrong day was booked. How do you find out why?"* Search the log for the AWB, take the chat id from there, and search for that. It shows what the bot understood, the read-back, the yes and the TMS answer. The words themselves are in the desk screen.
2. *"Is there personal data in the logs?"* No message text at all. Only a fixed list of event fields is logged, and a filter masks numbers and keys as a second safety net. A test plays an address chat and checks the file.

## Trying to break it (`tests/test_new_chats.py`)

**What it does.** 160 whole chats written after the agent was finished, run once normally and once with a TMS that fails and loses answers. First-try scores: 56 of 60, 45 of 50, 47 of 50 (148 of 160, 92%). Two misses were wrong bookings: "Monday before noon" became the afternoon, and "refused by mistake, please bring tomorrow afternoon" became a return. Both are fixed.

**Questions**
1. *"So how accurate is it on real customers?"* About 92% on chats it had not seen, and I wrote those myself, so real customers could be lower. The 300 samples score 100%, but they come from templates.
2. *"What limits the damage when it misunderstands?"* The read-back. The customer sees the exact day or "send it back" before anything is written, and has to say yes.
3. *"What if the app crashes in the middle of a booking?"* I killed it while the TMS was answering. After the restart it read the shipment, saw the booking and told the customer. One booking, not two.

## Asking for a language, and "what?" (`understand.py`, `agent.py`)

**What changed.** A customer typed "what?" and then "tamil", and the chat went to the desk. Now "tamil", "hindi mein baat karo" or "reply in English" switches the chat, repeats the last question in that language and stays in it. "What?" or "samajh nahi aaya" gets a short explanation once; after that it counts as unclear.

**Questions**
1. *"How is this different from detecting the language?"* Normally the bot answers in the language of the latest message. Once a customer asks for a language, that choice wins, even if they type "tomorrow evening" in English. The choice is a `language_chosen` event in the timeline, so the desk sees it too.
2. *"Could 'Tamil Nadu' in an address switch the language?"* No. State names are left out, and inside an address message the language rule isn't used.
3. *"What about 'don't message me in Hindi'?"* It used to count as STOP, which would have blocked the customer for good. Now it only changes the language. "Don't message me" is still a STOP.

## Hindi and Tamil typed in English letters (`words.py`, `test_spellings.py`)

**What changed.** The bot knew "madhiyam" (afternoon) but not "mathiyam". There is no fixed spelling, so `words.py` now has patterns that cover the usual variants, and `fix_spelling()` repairs typos such as "mornig", but only in days and slots. Of 226 everyday spellings, 84 worked before. On 122 new ones tried after the fix, 108 worked (89%); the misses were then fixed.

**Questions**
1. *"Why repair typos only in days and slots?"* Those are read back before anything is booked, so a bad guess is caught. Guessing at "stop" or "return" is riskier.
2. *"What was the worst miss?"* "mat bhejo" (don't send it) was read as "I want it", and "message vendam" (don't message me) as a return. Both are now tests.

**Clock times.** "2 maniku", "do baje", "2:30 pm" and "18:00" now pick a slot: before 12 is the morning, 12 to 4 the afternoon, later the evening. The TMS only accepts the three slots, so the read-back says "afternoon", not "2 pm", and nobody is promised an exact time. A bare "2" counts as a time only right after the bot asks for one; anywhere else it could be a house number.

## Simple questions, and questions we can't answer (`agent.py`)

**What changed.** "399 ah?" after a booking went to the desk, although the order holds the answer. Now "how much?" and "which order?" are answered from the order, before or after the booking. The answer depends on what was done: cash, payment link, or nothing to pay for a return. For any other question after a booking the bot says it can't answer, that the team will contact them in this chat, and that the delivery is still booked. Then it stays quiet.

**Questions**
1. *"Could a question about the price count as a yes?"* No. It gets an answer and the same read-back again; nothing is written.
2. *"Why doesn't it say when the team will reply?"* We don't know, so it doesn't promise. The console shows the chat as "Needs the desk".

## Everyday language (`templates.py`, `words.py`)

**What changed.** The Hindi and Tamil replies were correct but bookish. They now read like a text message and use the English words people use anyway: "புக் பண்ணிடவா?", "कैश रेडी रखिएगा", "மெசேஜ்". Customers answer in the same style, so the word lists learned spoken Hindi and Tamil too: 81 of 123 phrases worked before, and 59 of 61 new ones after.

**Questions**
1. *"What did you find while testing that?"* "रिटर्न कर दो" (return it) was read as a yes because of "कर दो" (do it), so it could have confirmed a delivery. "Do it" is now a yes only when nothing else is in the message.
2. *"Has a native speaker checked the wording?"* Say honestly who checked it. The tests check the meaning, not whether it sounds natural.
