# The brief behind this demo

Maison Lune is a made-up furniture shop. The brief is invented too, but it is written the way I scope a real job: before any code.

## The work today

Two people handle about 60 after-sales emails a day. For each one they open the order, check the date, decide, act in the shop's back office, then answer. Most requests are simple. A wrong refund is not.

## What was decided

| Question | Decision | Why |
|---|---|---|
| Which task first? | Refunds and address changes | Frequent, with clear rules |
| Who decides? | A person, for every refund and every address change | These two cost money or lose a parcel |
| What does the agent read? | Orders, read-only | It needs nothing else |
| What if it is unsure? | It hands the email over, with the reason | A wrong action costs more than a delay |
| How do we stop it? | A stop switch the team controls | No need to call me |

## How we would know it works

- No forbidden action reaches the reviewer.
- The proposed action is the right one on the team's own past emails.
- Reviewers approve without editing more often than they correct.

## Left out on purpose

Exchanges, suppliers, phone calls, and automatic refunds under a small amount. The last one is a decision for the client once they trust the journal, not for me.
