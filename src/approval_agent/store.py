"""What the team keeps on its side: the journal and the stop switch."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path


class JournalDamaged(Exception):
    """A line cannot be read. The agent stops rather than act without a trace."""


class Journal:
    """One JSON line per step. Each line holds the hash of the previous one,
    so an edited or deleted line in the middle is visible."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(exist_ok=True)

    def entries(self) -> list[dict]:
        lines = self.path.read_text(encoding="utf-8").splitlines()
        try:
            return [json.loads(line) for line in lines]
        except json.JSONDecodeError as error:
            raise JournalDamaged(f"{self.path} has a line that cannot be read") from error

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
        try:
            entries = self.entries()
        except JournalDamaged:
            return False
        for entry in entries:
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


class StopSwitch:
    """Create the file and the agent stops acting. No restart, no deployment."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def is_on(self) -> bool:
        return self.path.exists()
