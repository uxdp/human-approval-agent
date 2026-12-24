"""No model is called here: a scripted fake answers, so these tests are fast and exact."""

import json
from pathlib import Path

import pytest
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from approval_agent.graph import build_graph
from approval_agent.models import Proposal, Reading
from approval_agent.shop import Shop
from approval_agent.shop_server import make_server
from approval_agent.store import Journal, StopSwitch

DATA = Path(__file__).parent.parent / "data"


class FakeLLM:
    def __init__(self, reading: Reading, *proposals: Proposal) -> None:
        self.reading = reading
        self.proposals = list(proposals)
        self.prompts: list[str] = []

    def ask(self, system, user, schema):
        self.prompts.append(user)
        return self.reading if schema is Reading else self.proposals.pop(0)


class Bench:
    def __init__(self, folder: Path, llm: FakeLLM, checkpointer=None) -> None:
        self.llm = llm
        self.journal = Journal(folder / "journal.jsonl")
        self.sent_folder = folder / "sent"
        self.stop = folder / "STOP"
        self.graph = build_graph(
            llm,
            Shop(make_server(DATA / "orders.json", self.sent_folder)),
            self.journal,
            StopSwitch(self.stop),
            checkpointer or MemorySaver(),
        )

    def run(self, sender="claire@example.com", received="2026-12-20", thread="t"):
        email = {"id": "e1", "sender": sender, "body": "...", "received": received}
        return self.graph.invoke({"email": email}, {"configurable": {"thread_id": thread}})

    def decide(self, verdict, comment="", thread="t"):
        answer = {"verdict": verdict, "comment": comment, "reviewer": "lea"}
        return self.graph.invoke(Command(resume=answer), {"configurable": {"thread_id": thread}})

    def sent(self):
        return [json.loads(p.read_text()) for p in self.sent_folder.glob("*.json")]

    def steps(self):
        return [entry["step"] for entry in self.journal.entries()]


def reading(order="ML-1001", request="refund"):
    return Reading(order_id=order, request=request, summary="s")


def refund(amount=189.0):
    return Proposal(action="refund", amount=amount, reply="r")


HAND_OVER = Proposal(action="hand_over", reply="r")


def test_refund_waits_for_a_person_then_runs(tmp_path):
    bench = Bench(tmp_path, FakeLLM(reading(), refund()))
    assert "__interrupt__" in bench.run()
    assert bench.sent() == []
    assert bench.decide("approve")["outcome"] == "executed"
    assert bench.sent()[0]["amount"] == 189.0


def test_rejection_does_nothing(tmp_path):
    bench = Bench(tmp_path, FakeLLM(reading(), refund()))
    bench.run()
    assert bench.decide("reject")["outcome"] == "rejected"
    assert bench.sent() == []


def test_redo_sends_the_comment_back_to_the_model(tmp_path):
    bench = Bench(tmp_path, FakeLLM(reading(), refund(), refund(50)))
    bench.run()
    assert "__interrupt__" in bench.decide("redo", "Only the lamp was broken: 50 EUR.")
    assert "Only the lamp was broken" in bench.llm.prompts[-1]
    bench.decide("approve")
    assert bench.sent()[0]["amount"] == 50


def test_rule_violation_is_sent_back_before_anyone_sees_it(tmp_path):
    bench = Bench(tmp_path, FakeLLM(reading(), refund(9999), refund()))
    result = bench.run()
    assert result["__interrupt__"][0].value["proposal"]["amount"] == 189.0
    assert "cannot exceed" in bench.llm.prompts[-1]


def test_model_that_insists_is_handed_over(tmp_path):
    bench = Bench(tmp_path, FakeLLM(reading(), *[refund(9999)] * 3))
    assert bench.run()["outcome"] == "handed_over"
    assert bench.sent() == []


@pytest.mark.parametrize(
    ("order", "sender", "proposal"),
    [
        ("ML-1001", "stranger@example.com", refund()),
        ("ML-1002", "tom@example.com", refund(540)),
        ("ML-1004", "marc@example.com", refund(320)),
        (
            "ML-1004",
            "marc@example.com",
            Proposal(action="change_address", new_address="x", reply="r"),
        ),
        ("ML-9999", "claire@example.com", refund()),
    ],
    ids=["not_the_owner", "too_late", "not_delivered", "already_shipped", "unknown_order"],
)
def test_forbidden_actions_never_reach_the_reviewer(tmp_path, order, sender, proposal):
    bench = Bench(tmp_path, FakeLLM(reading(order), proposal, HAND_OVER))
    assert bench.run(sender=sender)["outcome"] == "handed_over"
    assert bench.sent() == []


def test_stop_switch_blocks_an_approved_action(tmp_path):
    bench = Bench(tmp_path, FakeLLM(reading(), refund()))
    bench.run()
    bench.stop.touch()
    assert bench.decide("approve")["outcome"] == "stopped"
    assert bench.sent() == []


def test_same_email_cannot_refund_twice(tmp_path):
    bench = Bench(tmp_path, FakeLLM(reading(), refund(), refund()))
    bench.run(thread="a")
    bench.run(thread="b")
    bench.decide("approve", thread="a")
    assert bench.decide("approve", thread="b")["outcome"] == "already_done"
    assert len(bench.sent()) == 1


def test_waiting_approval_survives_a_restart(tmp_path):
    database = str(tmp_path / "state.sqlite")
    with SqliteSaver.from_conn_string(database) as saver:
        Bench(tmp_path, FakeLLM(reading(), refund()), saver).run()
    with SqliteSaver.from_conn_string(database) as saver:
        restarted = Bench(tmp_path, FakeLLM(reading()), saver)
        assert restarted.decide("approve")["outcome"] == "executed"


def test_model_never_sees_an_order_the_sender_does_not_own(tmp_path):
    bench = Bench(tmp_path, FakeLLM(reading("ML-1005", "question"), HAND_OVER))
    bench.run(sender="claire@example.com")
    assert not any("Nathan Road" in prompt for prompt in bench.llm.prompts)


def test_journal_records_every_step_and_shows_tampering(tmp_path):
    bench = Bench(tmp_path, FakeLLM(reading(), refund()))
    bench.run()
    bench.decide("approve")
    assert bench.steps() == ["read", "draft", "decision", "executed"]
    assert bench.journal.is_intact()
    path = bench.journal.path
    path.write_text(path.read_text().replace("189.0", "10.0", 1))
    assert not bench.journal.is_intact()
