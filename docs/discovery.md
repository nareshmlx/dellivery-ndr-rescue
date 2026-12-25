# Discovery note: NDR rescue pilot

**For:** Ritu Malhotra, Head of Last-Mile Operations, Dellivery

## The problem

About 18% of cash-on-delivery parcels fail on the first attempt. The 40-person NDR desk calls customers from a spreadsheet and reaches about 35% of them, usually after the courier has already marked the parcel for return. Each return costs the brand ₹150 to ₹200, and brands are leaving over it.

Most failures are fixable if someone reaches the customer in time. In the 2,000 sample events, 38% were "not reachable", 23% an address problem, 14% asked for a later date and 12% had no cash ready. Only 13% were refusals.

## Who is involved

| Who | What they need |
|---|---|
| Customer | A quick message in their own language, and a fix without a phone call |
| NDR desk (Fatima's team) | To see every conversation, take over, and get only the cases that need a person |
| Ops head (Ritu) | Fewer returns, no double bookings, a cost per rescue to show finance |
| Brand | Lower return rate, and nobody promising discounts in its name |
| TMS team (Karan) | No overload of a slow system, and no repeated writes |
| Legal | STOP respected, no customer details in third-party AI logs |

## Today and with the pilot

**Today:** attempt fails → spreadsheet → a call, often too late → 35% reached → many returns.

**Pilot:** attempt fails → picked up within minutes → chat in the customer's language → the fix is confirmed and written to the TMS → the courier app shows it on the next run. The desk gets the silent, unclear and failed cases.

## What success looks like after 4 weeks

| Measure | Today | Target |
|---|---|---|
| Return rate, pilot brands | 31% | under 24% |
| Success of re-attempts | not measured yet | above 70% |
| Median time to resolve | not measured yet | under 2 hours |
| Customers contacted within 30 minutes | not measured yet | every one |
| Customers reached | about 35% | to be agreed after week 1 |
| Cost per rescued shipment | not measured yet | under ₹10 |

Week 1 should record the missing baselines, ideally with some brands left on the old process for comparison.

## In scope

- All five failure reasons, in English, Hinglish, Hindi and Tamil
- New slot (today to 3 days ahead, no Sundays), corrected address with a pincode check, switch to prepaid, confirmed return
- One reminder, then the desk. STOP at any time
- Console with filters, timeline, takeover and metrics

## Out of scope, and why

- **WhatsApp itself:** the Business API needs approval that takes longer than this placement. The pilot uses a web chat; the channel can be swapped later.
- **Voice calls:** useful for people who don't reply, but only once chat reply rates are known.
- **Taking payments:** the TMS sends the payment link. We never create one.
- **Discounts, refunds, free delivery:** never offered, by the bot or the desk.

## Risks

| Risk | What we do about it |
|---|---|
| Double-booked courier | A fixed key per write, a check before each retry, tested against a TMS that loses answers |
| Wrong day or address booked | Read-back and a clear yes before every write; the desk samples chats daily |
| Customers write in ways we don't expect | A clarifying question, then the desk; unclear messages are reviewed weekly |
| Customers don't open a chat link | Measured from day 1 as reply rate; voice is the next step if it's low |
| Message sent after STOP | Checked before every send, including reminders and the desk's own messages |
| TMS down | Retries, then the desk sees the failed write; the customer is never told "done" |

## Questions for the client

1. After an address fix or a switch to prepaid, the TMS leaves the NDR open. Does the courier re-attempt by itself, or must a slot always be booked? For now, the bot offers one.
2. The TMS accepts a re-attempt after a confirmed return. Is that intended?
3. Should messages stop at night? None of the rules we were given mention quiet hours.
4. Does ₹10 per rescue include message fees and desk time, or only AI cost? The console shows AI cost only.
