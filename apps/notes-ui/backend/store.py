"""Notes kept in one JSON file, rewritten atomically on every change."""

import json
import os
import tempfile
import threading
import uuid
from datetime import datetime, timezone

MAX_TITLE = 80
MAX_BODY = 2000
MAX_NOTES = 500


class StoreFull(Exception):
    pass


def validate_draft(payload):
    """Return the trimmed (title, body) of a draft, or raise ValueError with the reason."""
    if not isinstance(payload, dict):
        raise ValueError("expected a JSON object")
    title, body = payload.get("title"), payload.get("body", "")
    if not isinstance(title, str) or not isinstance(body, str):
        raise ValueError("title and body must be strings")
    title, body = title.strip(), body.strip()
    if not title:
        raise ValueError("title is required")
    if len(title) > MAX_TITLE:
        raise ValueError(f"title is limited to {MAX_TITLE} characters")
    if len(body) > MAX_BODY:
        raise ValueError(f"body is limited to {MAX_BODY} characters")
    return title, body


class Store:
    def __init__(self, directory):
        os.makedirs(directory, exist_ok=True)
        self.directory = directory
        self.path = os.path.join(directory, "notes.json")
        self.lock = threading.Lock()
        try:
            with open(self.path, encoding="utf-8") as f:
                self.notes = json.load(f)
        except FileNotFoundError:
            self.notes = []

    def list(self):
        with self.lock:
            return list(self.notes)

    def add(self, title, body):
        note = {
            "id": uuid.uuid4().hex,
            "title": title,
            "body": body,
            "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        }
        with self.lock:
            if len(self.notes) >= MAX_NOTES:
                raise StoreFull(f"at most {MAX_NOTES} notes")
            self.save([*self.notes, note])
        return note

    def delete(self, note_id):
        with self.lock:
            kept = [n for n in self.notes if n["id"] != note_id]
            if len(kept) == len(self.notes):
                return False
            self.save(kept)
        return True

    def save(self, notes):
        # The temp file sits next to the target so os.replace stays on one filesystem.
        fd, tmp = tempfile.mkstemp(dir=self.directory, prefix=".notes-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(notes, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise
        self.notes = notes
