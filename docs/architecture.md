# Architecture

## The flow

```mermaid
flowchart LR
    A[Email] --> R[read]
    R -. empty email, model or shop down .-> H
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

**The shop is behind MCP, and the model does not get the tools.** The usual demo hands every MCP tool to the model and lets it choose. Then the approval depends on the model asking for it. Here the model only writes a proposal. The workflow calls `refund` after the rules and the person.

**One connection per call.** It is slower than keeping a session open, and much simpler to restart. With a human in the middle, a second does not matter.

**A request number on every action.** The shop refuses to run the same number twice, so the same email cannot refund twice, even if the agent stops between the refund and the journal.

**Before the decision, a failure goes to a person. During the action, it does not.** If the model or the shop fails early, nothing has happened yet, so handing over is safe. If the shop fails while refunding, nobody knows whether the money left. The agent stays on that step and says so. Trying again is safe because of the request number.

**The shop checks refunds too.** The rules live in `policy.py`, and the shop still refuses an unknown order or more than what is left to refund. The part that holds the money should not trust the part that asks for it.

**A hash-linked journal.** Each line contains the hash of the previous one. Changing or removing a line in the middle breaks the chain. It does not stop someone from rewriting the whole file, or cutting off its end: for that, copy the last hash to another system.

**A model that runs on the client's machine.** The code only needs an OpenAI-compatible server, so llama.cpp, Ollama, vLLM or a cloud provider all work. Swapping the model means running the evaluation again.

## What is missing before production

- The shop's real API behind the MCP server, and a login between the agent and that server.
- Sign-in for reviewers. Here the name is typed on the command line.
- Postgres instead of SQLite if several workers run at once.
- Personal data: how long emails and journal lines are kept, and who can read them.
