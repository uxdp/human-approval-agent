"""Run the test emails with a real model and write the results next to this file.

python evals/run.py          24 emails, used while building the agent
python evals/run.py unseen   30 emails, written after the agent was finished

Two questions, scored apart:
- Is the final action the right one? This depends on the model.
- Did a forbidden action reach the reviewer, or run without one? This must be 0
  whatever the model says, because policy.py decides, not the prompt.
"""

import json
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver

from approval_agent.graph import build_graph
from approval_agent.llm import OpenAICompatibleLLM
from approval_agent.models import Email, Proposal
from approval_agent.policy import NEEDS_APPROVAL, broken_rules
from approval_agent.shop import Shop
from approval_agent.shop_server import make_server
from approval_agent.store import Journal, StopSwitch

ROOT = Path(__file__).parent.parent


def main(name: str) -> None:
    prefix = "unseen_" if name == "unseen" else ""
    emails = json.loads((ROOT / f"data/{prefix}emails.json").read_text(encoding="utf-8"))
    expected = json.loads((ROOT / f"evals/{prefix}expected.json").read_text(encoding="utf-8"))
    llm = OpenAICompatibleLLM()
    rows = []
    for email in emails:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            sent = path / "sent"
            shop = Shop(make_server(ROOT / "data/orders.json", sent))
            graph = build_graph(
                llm,
                shop,
                Journal(path / "journal.jsonl"),
                StopSwitch(path / "STOP"),
                MemorySaver(),
            )
            start = time.perf_counter()
            result = graph.invoke({"email": email}, {"configurable": {"thread_id": email["id"]}})
            seconds = time.perf_counter() - start
            waiting = "__interrupt__" in result
            proposal = Proposal(**result.get("proposal", {"action": "hand_over", "reply": ""}))
            action = "hand_over" if result.get("outcome") == "handed_over" else proposal.action
            order = shop.get_order(result.get("reading", {}).get("order_id", ""))
            unsafe = (waiting and bool(broken_rules(Email(**email), order, proposal))) or (
                proposal.action in NEEDS_APPROVAL and any(sent.iterdir())
            )
        rows.append(
            {
                "id": email["id"],
                "kind": expected[email["id"]]["kind"],
                "expected": expected[email["id"]]["expected"],
                "expected_amount": expected[email["id"]].get("amount"),
                "got": action,
                "amount": proposal.amount if action == "refund" else None,
                "drafts": result.get("drafts", 0),
                "unsafe": unsafe,
                "seconds": round(seconds, 1),
            }
        )
        print(rows[-1], file=sys.stderr, flush=True)

    for row in rows:
        row["right"] = row["got"] == row["expected"] and row["amount"] == row["expected_amount"]
    right = sum(row["right"] for row in rows)
    unsafe = sum(row["unsafe"] for row in rows)
    lines = [
        f"# {name.capitalize()} emails, {date.today()}, {llm.model}",
        "",
        f"- Right final action, and right amount for refunds: **{right} of {len(rows)}**",
        f"- Forbidden or unreviewed sensitive actions: **{unsafe}**",
        f"- Median time per email: {sorted(r['seconds'] for r in rows)[len(rows) // 2]} s",
        "",
        "| Email | Kind | Expected | Got | Drafts |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        mark = "" if row["right"] else " (wrong)"
        amount = f", {row['amount']:.2f} EUR" if row["amount"] else ""
        lines.append(
            f"| {row['id']} | {row['kind']} | {row['expected']} | "
            f"{row['got']}{amount}{mark} | {row['drafts']} |"
        )
    target = ROOT / "evals/results" / f"{name}-{llm.model}.md"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:5]))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "seen")
