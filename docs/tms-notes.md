# TMS sandbox: what it really answers

Recorded on 25 Dec 2026 by calling the real sandbox. The TMS docs don't show response shapes, so `app/tms_client.py` and `tests/fake_tms.py` are built from this page.

## Reads

| Call | Answer |
|---|---|
| `GET /v1/ndr?status=open&page=1` | `{"data": [ndr, ...], "page": 1, "per_page": 50, "total": 2000, "next_page": 2}`; `next_page` is `null` on the last page |
| `GET /v1/ndr?awb=X` | Same shape with 0 or 1 items. **`status` is ignored** when `awb` is given, and the event carries an extra `"status": "open"` or `"closed"` |
| `GET /v1/shipments/{awb}` | `{"awb", "brand", "status", "payment_mode", "cod_amount", "address", "next_attempt", "opted_out", "timeline"}` |
| `GET /v1/pincodes/411021` | `{"pincode": "411021", "valid": true, "serviceable": true}`. Always 200, even for `41102` (`valid: false`) and `999999` (`serviceable: false`) |

New NDRs are added at the **end** of the feed (the last page), not the front. `total` tells us which page that is.

## Writes

Every write answers 200 with the shipment as it now is.

| Write | What changes on the shipment | TMS timeline event |
|---|---|---|
| reattempt | `status: REATTEMPT_SCHEDULED`, `next_attempt: {"date", "slot"}`; the NDR becomes closed | `REATTEMPT_SCHEDULED` |
| address | `address: {line1, landmark, city, pincode}`; status stays `NDR`, so the NDR stays **open** | `ADDRESS_UPDATED` |
| payment-mode | `payment_mode: PREPAID_PENDING` plus a `payment_link`; the NDR stays **open** | `PAYMENT_LINK_SENT` |
| rto | `status: RTO_CONFIRMED` | `RTO_CONFIRMED` |
| opt-out | `opted_out: true` | `CUSTOMER_OPTED_OUT` |

## Errors

Shape: `{"error": {"code": "...", "message": "..."}}`

| Status | Code | When |
|---|---|---|
| 401 | `UNAUTHORIZED` | Missing or wrong key |
| 404 | `NOT_FOUND` | Unknown shipment |
| 409 | `OPTED_OUT` | Any write after the customer opted out |
| 422 | `SUNDAY`, `BAD_DATE`, `BAD_SLOT` | Bad re-attempt |
| 422 | `BAD_PINCODE`, `NOT_SERVICEABLE` | Bad address |
| 429 | | Over 30 a minute; has `Retry-After` |
| 500 | `INTERNAL` | Random |

## Surprises that changed our code

1. **409 is not "duplicate key".** It means the customer opted out. The first version of the client treated 409 as success and would have reported a booking that never happened.
2. **A reused Idempotency-Key replays the old answer, even if the new request asks for something else.** It answers 200 with the first slot. So we check that the answer shows our change before we call it done.
3. **A rejected write (422) does not use up the key.** The corrected request can use the same key.
4. **A second reattempt with a new key is accepted**, and so is a reattempt after an RTO. The TMS won't stop a double booking for us; only the key does.
5. **Every NDR made with `POST /v1/sandbox/ndr` has the same phone number.** Opt-outs are remembered per customer phone, so for these test NDRs we use the AWB instead. Otherwise one STOP would silence every other test chat.
