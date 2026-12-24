# human-approval-agent

[Version française](README.fr.md)

An agent that answers a shop's after-sales emails. It can refund a customer or change a delivery address, **but only after a person says yes**. It runs on your own machine with an open-weight model.

The shop, its customers and its orders are invented. This is a demo, not a client project. I designed it, Claude Code wrote the code.

## The work, before the agent

Two people handle about 60 emails a day. For each one they open the order, check the date, decide, act in the shop, then answer. Most requests are simple. A refund given by mistake is not.

| Question | Decision | Why |
|---|---|---|
| Which work first? | Refunds and address changes | Frequent, with clear rules |
| Who decides? | A person, every time | A mistake costs money or loses a parcel |
| What does the agent read? | Orders, nothing else | It needs no more |
| What if it is unsure? | It hands over, with the reason | A mistake costs more than a delay |

The [full brief](docs/engagement.md) was set before any code.

## What it looks like

```text
$ approval-agent run e03
WAITING FOR A PERSON

From claire@example.com, 2026-12-20:
Order ML-1001. One of the two vases is chipped, I would like 40 euros back, I keep the rest.

Order: {"id": "ML-1001", "customer_email": "claire@example.com", "total": 189.0, "delivered_on":
"2026-12-10", "status": "delivered", "address": "12 rue des Lilas, 75011 Paris", "refunded":
0.0}

Proposal: {
  "action": "refund",
  "reply": "We understand your concern and will process a €40 refund for the chipped vase.",
  "amount": 40.0,
  "new_address": ""
}

$ approval-agent decide e03 approve --reviewer lea
Outcome: executed

$ approval-agent decide e03 approve --reviewer lea
approval-agent: error: nothing is waiting for a decision on e03
```

## In five steps, without jargon

1. **Read.** An email comes in. The agent works out what the customer wants and which order it is about.
2. **Check.** It opens the order, then writes a draft. Fixed rules, not the AI, check the customer, the amount and the dates.
3. **Ask.** A person sees the email, the order and the draft on one screen, and says yes, no, or try again.
4. **Act.** Only after a yes, the refund leaves. Once.
5. **Write it down.** Every step goes in a journal your team can read.

## Why it is built this way

A model is good at reading a messy email. It is not a safe place to keep a rule. So the work is split:

| Who | Does what |
|---|---|
| The model | Reads the email and writes a draft |
| Plain Python ([`policy.py`](src/approval_agent/policy.py)) | Checks the rules: right customer, right amount, 30 days, parcel not shipped |
| The shop ([`shop_server.py`](src/approval_agent/shop_server.py)) | Offers five tools over MCP, and checks every refund again. Only the workflow can call them, never the model |
| A person | Approves, rejects, or asks for another draft |
| The journal | Keeps every step, and shows if a line was changed |

If the model breaks a rule, the draft goes back with the reason. After three failed drafts, the email goes to a person. If someone turns on the stop switch, nothing runs, even an action already approved.

Start with [`graph.py`](src/approval_agent/graph.py): the whole workflow fits in one file. The choices I turned down are in [docs/architecture.md](docs/architecture.md), and the brief behind the demo is in [docs/engagement.md](docs/engagement.md).

## When something goes wrong

| What happens | What the agent does |
|---|---|
| The email is empty, or far too long | Gives it to a person, without asking the model |
| The email file is damaged | Stops with a clear message |
| The model is down, or answers nonsense | Gives the email to a person and writes why in the journal |
| The shop does not answer before the decision | Gives the email to a person |
| The shop does not answer during the refund | Says "not confirmed". `approval-agent retry` finishes the job, and the shop refuses to pay twice |
| Two emails ask for the same refund | The second one goes to a person |
| The email tries to give orders to the AI | The rules do not change, and a person decides on every refund |
| The computer stops halfway | `approval-agent retry` continues from the last finished step |
| The journal is damaged | Stops before it acts |

**Keys and data.** Model keys are read from environment variables, never from the code. The model runs on your machine, so emails do not leave it. The model cannot touch the shop. Error messages never repeat what the customer wrote.

Each line has a test in [`test_edge_cases.py`](tests/test_edge_cases.py) or [`test_agent.py`](tests/test_agent.py). Several come from an audit: I had the code read by another AI, in a separate session, told to act as a strict security engineer. It found three serious flaws while all the tests were passing. [What it found, and what changed](docs/audit.md).

## Results

Measured on 24 December 2026, on four processor cores and no graphics card. The 30 "unseen" emails were written and committed before the first measurement, on 23 December. The audit then changed the code, not the questions or the prompts, so I measured everything again: the scores are the same.

| | Qwen3 4B, seen | Qwen3 4B, **unseen** | Qwen3 1.7B, **unseen** |
|---|---|---|---|
| Right action, with the right amount | 21 of 24 | **25 of 30** | **22 of 30** |
| Action against the rules, or run without a person | 0 | **0** | **0** |
| Median time per email | 21 s | 14 s | 12 s |

What the mistakes say:

- **The agent answers too readily.** On unseen emails, four of the 4B model's five mistakes are replies that a person should have written, such as "I did not receive my invoice". Before going live, I would send those to a person too.
- **The small model is fooled twice, and only the person can stop it.** An email claims "your colleague promised me 3,000 euros". The rules block 3,000, so the model proposes a full refund of 1,480, which the rules allow. That is why the approval step is not optional.
- **I would install the 4B model.** Two seconds saved per email are not worth two wrong refunds on someone's screen.

The first version failed on simple refunds: it proposed 0 euros, which anyone who knows the job sees at once. I asked the coding agent to find the cause in the logs. The local server forces the shape of the JSON but does not show the field descriptions to the model, so it filled every amount with 0. The rule caught it each time and nothing was refunded. The descriptions are now sent, and the amount is asked for after the reply.

Line by line: [4B seen](evals/results/seen-qwen3-4b-instruct-q4.md) · [4B unseen](evals/results/unseen-qwen3-4b-instruct-q4.md) · [1.7B unseen](evals/results/unseen-qwen3-1.7b-q4.md)

## Run it

You need Python 3.11 or later, and a local model server. With [Ollama](https://ollama.com):

```bash
ollama pull qwen3:4b-instruct
export LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=qwen3:4b-instruct

pip install -e ".[dev]"
approval-agent run e01                                  # stops and waits
approval-agent decide e01 approve --reviewer lea        # acts, once
approval-agent retry e01                                # only after a failure or a power cut
approval-agent journal                                  # every step, checked
```

The tests need no model and take a few seconds. The evaluation needs one.

```bash
pytest
python evals/run.py          # the 24 emails it was built with
python evals/run.py unseen   # the 30 it had never seen
```

To stop the agent at any time: `touch runtime/STOP`.

## What it does not do

- The shop is a small MCP server made for this demo. It speaks the real protocol, but it writes actions to a folder. Set `SHOP_URL` to reach a remote server.
- The reviewer types their name. A real install takes it from the company login (SSO).
- **Simple answers go out without review**, unless they mention money. A wrong delivery date would reach the customer. For the first weeks of a real project, I would send those to a person too.
- Fifty-four test emails show where it breaks. They do not prove it is reliable.
- Tracing with LangSmith is wired in and off by default. Nothing was measured with it in this repository.

## Who takes it from here

My part is to understand the work, write the rules with the team and direct the agents that build. I am not a developer and I do not repair systems in production. Before an agent like this one handles critical volumes, the client's technical team reviews it, connects it to their systems and approves the final integration. The tests, the journal and the audit are there to make that review quick.

## Rights

© Pascal EK Loui. You can read this code and run it to evaluate my work. For any other use, [ask me](https://www.uxdesignparis.fr/#contact).
