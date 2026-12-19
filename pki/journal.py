"""Append one read-only event per file. Validate against an independent head."""
import json
import os
from hashlib import sha256
from profiles import now, require

def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode()

class Journal:
    def __init__(self, directory, checkpoint=None):
        self.directory = directory
        directory.mkdir(mode=0o700, exist_ok=True)
        require(not directory.stat().st_mode & 0o077, "unsafe registry permissions")
        self.events = []
        self.head = "0" * 64
        self.heads = []
        for i, path in enumerate(sorted(directory.iterdir()), 1):
            require(path.name == f"{i:09d}.json" and not path.is_symlink(), "event missing or unexpected")
            raw = path.read_bytes()
            event = json.loads(raw)
            require(event["previous"] == self.head and event["sequence"] == i and encode(event) == raw, "journal changed")
            self._record(event)
        if checkpoint:
            require(checkpoint.strip() in self.heads, "checkpoint missing or fork detected")

    def _record(self, event):
        self.events.append(event)
        self.head = sha256(encode(event)).hexdigest()
        self.heads.append(self.head)

    def append(self, kind, **fields):
        event = dict(fields, kind=kind, time=now().isoformat(), previous=self.head, sequence=len(self.events)+1)
        path = self.directory / f"{event['sequence']:09d}.json"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
        with os.fdopen(fd, "wb") as f:
            f.write(encode(event))
            f.flush()
            os.fsync(f.fileno())
        fd = os.open(self.directory, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        self._record(event)
