"""Command line: run an email, list what waits for a decision, decide, read the journal."""

import argparse
import json
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from .graph import build_graph
from .llm import OpenAICompatibleLLM
from .models import Email
from .store import Journal, Orders, Outbox, StopSwitch

RUNTIME = Path("runtime")


def show(result: dict) -> None:
    waiting = result.get("__interrupt__")
    if waiting:
        proposal = waiting[0].value["proposal"]
        print("WAITING FOR A PERSON")
        print(json.dumps(proposal, indent=2, ensure_ascii=False))
        email_id = result["email"]["id"]
        print(f"\nNext: approval-agent decide {email_id} approve --reviewer YOUR_NAME")
    else:
        print(f"Outcome: {result['outcome']}")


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
    commands.add_parser("journal", help="print the journal and check it was not altered")
    args = parser.parse_args()

    journal = Journal(RUNTIME / "journal.jsonl")
    if args.command == "journal":
        for entry in journal.entries():
            print(entry["at"], entry["email"], entry["step"], json.dumps(entry["details"]))
        print("Journal intact:", journal.is_intact())
        return

    with SqliteSaver.from_conn_string(str(RUNTIME / "state.sqlite")) as checkpointer:
        graph = build_graph(
            OpenAICompatibleLLM(),
            Orders(Path("data/orders.json")),
            Outbox(RUNTIME / "outbox"),
            journal,
            StopSwitch(RUNTIME / "STOP"),
            checkpointer,
        )
        config = {"configurable": {"thread_id": args.email_id}}
        if args.command == "run":
            emails = json.loads(Path("data/emails.json").read_text(encoding="utf-8"))
            email = next((e for e in emails if e["id"] == args.email_id), None)
            if email is None:
                parser.error(f"unknown email: {args.email_id}")
            show(graph.invoke({"email": Email(**email).model_dump(mode="json")}, config))
        else:
            if not graph.get_state(config).next:
                parser.error(f"nothing is waiting for {args.email_id}")
            answer = {"verdict": args.verdict, "comment": args.comment, "reviewer": args.reviewer}
            show(graph.invoke(Command(resume=answer), config))


if __name__ == "__main__":
    main()
