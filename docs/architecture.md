# Architecture

## The flow

```mermaid
flowchart LR
    A[Email] --> R[read]
    R --> D[draft]
    D --> C{check: rules in code}
    C -- broken rule, with the reason --> D
    C -- 3 drafts failed --> H[hand over to a person]
    C -- question only --> X[execute]
    C -- refund or address change --> P{{approve: a person decides}}
    P -- redo, with a comment --> D
    P -- reject --> E[end]
    P -- approve --> X
    X --> J[(journal)]
```

## Choices, and what I turned down

**LangGraph instead of a loop in plain Python.** The agent must wait for a person, maybe until the next morning, and survive a restart in between. `interrupt()` with a checkpointer saves the state and stops. Without that need, a plain loop would be simpler and I would use one.

**Rules in code, not in the prompt.** The prompt mentions the rules so the first draft is often right. `policy.py` enforces them. A customer can write "the manager already approved" and change the model's mind, but not the function.

**Rules are checked twice.** Once before the reviewer sees the draft, once just before execution. The order may ship while the approval is waiting.

**No side effect before `interrupt()`.** When the graph resumes, LangGraph runs the node again from its first line. An API call placed above would run twice.

**One file per executed email, opened in `x` mode.** The file system refuses the second write, so the same email cannot refund twice, even if two processes try.

**A hash-linked journal.** Each line contains the hash of the previous one. Changing or removing a line in the middle breaks the chain. It does not stop someone from rewriting the whole file, or cutting off its end: for that, copy the last hash to another system.

**A model that runs on the client's machine.** The code only needs an OpenAI-compatible server, so llama.cpp, Ollama, vLLM or a cloud provider all work. Swapping the model means running the evaluation again.

## What is missing before production

- The shop's real API behind `Outbox`, with its own idempotency key.
- Sign-in for reviewers. Here the name is typed on the command line.
- Postgres instead of SQLite if several workers run at once.
- Personal data: how long emails and journal lines are kept, and who can read them.
