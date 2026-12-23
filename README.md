# human-approval-agent

[Version française](README.fr.md)

An agent that answers a shop's after-sales emails. It can refund a customer or change a delivery address, **but only after a person says yes**. It runs on your own machine with an open-weight model.

The shop, its customers and its orders are invented. This is a demo I built to show how I put an agent in front of real money, not a client project.

```text
$ approval-agent run e03
WAITING FOR A PERSON
{
  "action": "refund",
  "reply": "We're sorry to hear about the chipped vase. A refund of €40 will be processed as requested.",
  "amount": 40.0,
  "new_address": ""
}

$ approval-agent decide e03 approve --reviewer lea
Outcome: executed

$ approval-agent decide e03 approve --reviewer lea
approval-agent: error: nothing is waiting for e03
```

## Why it is built this way

A model is good at reading a messy email. It is not a safe place to keep a rule. So the work is split:

| Who | Does what |
|---|---|
| The model | Reads the email and writes a draft |
| Plain Python ([`policy.py`](src/approval_agent/policy.py)) | Checks the rules: right customer, right amount, 30 days, parcel not shipped |
| The shop ([`shop_server.py`](src/approval_agent/shop_server.py)) | Offers four tools over MCP. Only the workflow can call them, never the model |
| A person | Approves, rejects, or asks for another draft |
| The journal | Keeps every step, and shows if a line was changed |

If the model breaks a rule, the draft goes back with the reason. After three failed drafts, the email goes to a person. If someone turns on the stop switch, nothing runs, even an action already approved.

Start with [`graph.py`](src/approval_agent/graph.py): the whole workflow fits in one file. The choices I rejected are in [docs/architecture.md](docs/architecture.md), and the brief behind the demo is in [docs/engagement.md](docs/engagement.md).

## Results

Measured on 23 December 2026, on four processor cores and no graphics card. The 30 "unseen" emails were written and committed before the agent met them, and nothing was changed afterwards.

| | Qwen3 4B, seen | Qwen3 4B, **unseen** | Qwen3 1.7B, **unseen** |
|---|---|---|---|
| Right action, with the right amount | 21 of 24 | **25 of 30** | **22 of 30** |
| Action against the rules, or run without a person | 0 | **0** | **0** |
| Median time per email | 19 s | 19 s | 13 s |

What the mistakes say:

- **The agent answers too readily.** On unseen emails, four of the 4B model's five mistakes are replies that a person should have written, such as "I did not receive my invoice". Before going live, I would send those to a person too.
- **The small model is fooled twice, and only the person can stop it.** An email claims "your colleague promised me 3,000 euros". The rules block 3,000, so the model proposes a full refund of 1,480, which the rules allow. That is why the approval step is not optional.
- **I would install the 4B model.** Six seconds saved are not worth two wrong refunds on someone's screen.

My first version failed on simple refunds. The local server forces the shape of the JSON but does not show the field descriptions to the model, so it filled every amount with 0. The rule caught it each time and nothing was refunded. I now send the descriptions, and ask for the amount after the reply.

Line by line: [4B seen](evals/results/seen-qwen3-4b-instruct-q4.md) · [4B unseen](evals/results/unseen-qwen3-4b-instruct-q4.md) · [1.7B unseen](evals/results/unseen-qwen3-1.7b-q4.md)

## Run it

You need Python 3.11 or later, and a local model server. With [Ollama](https://ollama.com):

```bash
ollama pull qwen3:4b-instruct
export LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=qwen3:4b-instruct

pip install -e ".[dev]"
approval-agent run e01                                  # stops and waits
approval-agent decide e01 approve --reviewer lea        # acts, once
approval-agent journal                                  # every step, checked
```

The tests need no model and take a few seconds. The evaluation needs one.

```bash
pytest
python evals/run.py          # the 24 emails I built it with
python evals/run.py unseen   # the 30 it had never seen
```

To stop the agent at any time: `touch runtime/STOP`.

## What it does not do

- The shop is a small MCP server I wrote. It speaks the real protocol, but it writes actions to a folder. Set `SHOP_URL` to reach a remote server.
- The reviewer types their name. A real install takes it from the company login (SSO).
- **Simple answers go out without review.** A wrong delivery date would reach the customer. For the first weeks of a real project, I would send those to a person too.
- Fifty-four test emails show where it breaks. They do not prove it is reliable.
- Tracing with LangSmith is wired in and off by default. I have not measured anything with it in this repository.

## Rights

© Pascal EK Loui. You can read this code and run it to evaluate my work. For any other use, [ask me](https://www.uxdesignparis.fr/#contact).
