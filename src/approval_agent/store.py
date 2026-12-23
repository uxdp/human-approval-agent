"""The systems the agent touches: orders (read), actions (write), journal (append only)."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from .models import Order, Proposal


class Orders:
    """Read-only. The agent has no method to change an order."""

    def __init__(self, path: Path) -> None:
        rows = json.loads(path.read_text(encoding="utf-8"))
        self._orders = {row["id"]: Order(**row) for row in rows}

    def get(self, order_id: str) -> Order | None:
        return self._orders.get(order_id.strip().upper())


class Journal:
    """One JSON line per step. Each line holds the hash of the previous one,
    so an edited or deleted line in the middle is visible."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(exist_ok=True)

    def entries(self) -> list[dict]:
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines()]

    def write(self, email_id: str, step: str, **details) -> None:
        entries = self.entries()
        entry = {
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "email": email_id,
            "step": step,
            "details": details,
            "previous": entries[-1]["hash"] if entries else "",
        }
        entry["hash"] = self._hash(entry)
        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def is_intact(self) -> bool:
        previous = ""
        for entry in self.entries():
            stored = entry.pop("hash")
            if entry["previous"] != previous or self._hash(entry) != stored:
                return False
            previous = stored
        return True

    @staticmethod
    def _hash(entry: dict) -> str:
        return hashlib.sha256(
            json.dumps(entry, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()


class Outbox:
    """Where approved actions land. In a real project this calls the shop's API.

    One file per email, created with mode "x": running the same email twice
    cannot refund twice.
    """

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)

    def execute(self, email_id: str, order_id: str, proposal: Proposal) -> bool:
        path = self.folder / f"{email_id}.json"
        try:
            with path.open("x", encoding="utf-8") as file:
                json.dump({"order": order_id, **proposal.model_dump()}, file, ensure_ascii=False)
        except FileExistsError:
            return False
        return True


class StopSwitch:
    """Create the file and the agent stops acting. No restart, no deployment."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def is_on(self) -> bool:
        return self.path.exists()
