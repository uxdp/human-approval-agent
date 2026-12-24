# Security audit, 24 December 2026

The code was written with Claude Code, in one session. For the audit I used **another model in a new session** (Claude Sonnet), with read-only access and one instruction: be a strict senior security engineer, look for flaws, exposed keys and infinite loops, and prove what you claim. It had not written the code, so it had nothing to defend.

It found real problems. All 15 tests passed at the time, which is the reason I ask for an audit on top of the tests.

| Found | What could happen | Now | Test |
|---|---|---|---|
| **High.** After a shop failure, "reject" finished the refund | The approved refund was the pending step, so any later answer ran it | Each command works from one step only, and `retry` is a separate command | `test_reject_after_a_failure_cannot_finish_the_refund` |
| **High.** One order could be refunded twice, through two emails | The request number is per email, not per order | The shop counts what was already given back | `test_two_emails_cannot_refund_the_same_order_twice` |
| **High.** The reviewer saw the draft, not the email | You cannot judge a refund without the request | The email, its sender and the order are on screen | `test_the_person_sees_the_email_and_the_order` |
| An amount of `NaN` passed the rules | Every comparison with `NaN` is false, so no rule fired | Refused when the answer is read | `test_an_amount_that_is_not_a_number_is_refused` |
| The shop trusted the program that called it | A forged request number could write outside its folder | The shop checks the request number, the order and the amount again | `test_the_shop_checks_again_by_itself` |
| An empty or broken model answer stopped the program | The email was lost, with nothing in the journal | It goes to a person, with a line in the journal | `test_unreadable_model_answer_becomes_one_known_error`, `test_model_down_hands_the_email_over` |
| A second `run` replaced the draft on screen | You could approve something you never read | Refused while a draft is waiting | `test_reject_after_a_failure_cannot_finish_the_refund` |
| An email could close its own `</email>` tag | Its text could pass for an instruction | The tag is removed | `test_an_email_cannot_close_its_own_tag` |
| A simple reply could promise money | Replies go out without review | A reply that mentions money waits for a person | `test_a_reply_that_talks_about_money_waits_for_a_person` |
| A cut line in the journal | The program crashed when writing | The agent stops before it acts | `test_a_damaged_journal_stops_the_agent_before_it_acts` |

No key was found in the code or in its history. No infinite loop either: three drafts, then a person.

## Known, and not fixed here

- **A sender address can be forged.** A real install must check SPF, DKIM and DMARC before the agent reads the email. This demo reads a file.
- **One worker at a time.** Two programs writing at the same moment could break the journal's chain, or pass the refund check together. The real shop has to do that check inside its own database.
- **The words about money are a list** (euro, refund, remboursement). A promise written in other words would pass.
- **LangSmith receives the emails** if you turn it on. It is off by default.
