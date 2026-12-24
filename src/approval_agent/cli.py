"""Command line: run an email, list what waits for a decision, decide, read the journal."""

import argparse
import json
import os
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from pydantic import ValidationError

from .graph import build_graph
from .llm import OpenAICompatibleLLM
from .models import Email
from .shop import LOCAL_SHOP, Shop, ShopError
from .store import Journal, JournalDamaged, StopSwitch

RUNTIME = Path("runtime")


def show(result: dict) -> None:
    waiting = result.get("__interrupt__")
    if waiting:
        email, order, proposal = (waiting[0].value[k] for k in ("email", "order", "proposal"))
        print("WAITING FOR A PERSON")
        print(f"\nFrom {email['sender']}, {email['received']}:\n{email['body']}")
        print(f"\nOrder: {json.dumps(order, ensure_ascii=False)}")
        print(f"\nProposal: {json.dumps(proposal, indent=2, ensure_ascii=False)}")
        email_id = email["id"]
        print(f"\nNext: approval-agent decide {email_id} approve --reviewer YOUR_NAME")
    else:
        print(f"Outcome: {result['outcome']}")


def load_email(path: Path, email_id: str) -> dict:
    """Raise ValueError when the file is empty or damaged, or when a field is missing."""
    try:
        emails = json.loads(path.read_text(encoding="utf-8"))
        email = next((e for e in emails if e["id"] == email_id), None)
        if email is None:
            raise ValueError(f"unknown email: {email_id}")
        return Email(**email).model_dump(mode="json")
    except (OSError, json.JSONDecodeError, ValidationError, KeyError, TypeError) as error:
        raise ValueError(f"{path} cannot be read: {type(error).__name__}") from error


def main() -> None:
    parser = argparse.ArgumentParser(prog="approval-agent")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="process one email from data/emails.json")
    run.add_argument("email_id")
    decide = commands.add_parser("decide", help="approve, reject or ask for another draft")
    decide.add_argument("email_id")
    decide.add_argument("verdict", choices=["approve", "reject", "redo"])
    decide.add_argument("--comment", default="")
    decide.add_argument("--reviewer", required=True)
    retry = commands.add_parser("retry", help="continue after a failure or a power cut")
    retry.add_argument("email_id")
    commands.add_parser("journal", help="print the journal and check it was not altered")
    args = parser.parse_args()

    journal = Journal(RUNTIME / "journal.jsonl")
    if args.command == "journal":
        try:
            for entry in journal.entries():
                print(entry["at"], entry["email"], entry["step"], json.dumps(entry["details"]))
        except JournalDamaged as error:
            parser.error(str(error))
        print("Journal intact:", journal.is_intact())
        return

    with SqliteSaver.from_conn_string(str(RUNTIME / "state.sqlite")) as checkpointer:
        graph = build_graph(
            OpenAICompatibleLLM(),
            Shop(os.getenv("SHOP_URL") or LOCAL_SHOP),
            journal,
            StopSwitch(RUNTIME / "STOP"),
            checkpointer,
        )
        config = {"configurable": {"thread_id": args.email_id}}
        # Each command is allowed from one step only. Without this, "reject" typed after a
        # failure would resume the approved refund, and "run" would replace a draft on screen.
        step = graph.get_state(config).next
        if args.command == "run":
            if step:
                parser.error(f"{args.email_id} is already open, at step: {step[0]}")
            try:
                step_input = {"email": load_email(Path("data/emails.json"), args.email_id)}
            except ValueError as error:
                parser.error(str(error))
        elif args.command == "decide":
            if step != ("approve",):
                parser.error(f"nothing is waiting for a decision on {args.email_id}")
            answer = {"verdict": args.verdict, "comment": args.comment, "reviewer": args.reviewer}
            step_input = Command(resume=answer)
        else:
            if step in ((), ("approve",)):
                parser.error(f"nothing to finish for {args.email_id}")
            step_input = None
        try:
            show(graph.invoke(step_input, config))
        except ShopError as error:
            parser.exit(1, f"{error}. Not confirmed. Next: approval-agent retry {args.email_id}\n")
        except JournalDamaged as error:
            parser.exit(1, f"{error}. The agent stops here.\n")


if __name__ == "__main__":
    main()
