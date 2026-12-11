"""Persistent limits and duplicate protection for explicit AI operations."""

import hashlib
import json
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path
from uuid import UUID

from src.config_loader import load_settings
from src.llm import AIUnavailable, usage_observer
from src.schemas.research import ResearchUsage
from src.storage import StorageError

DAILY_REQUESTS = 20
DAILY_CALLS = 30
DUPLICATE_SECONDS = 60


class AIRequestRejected(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class AIUsage:
    def __init__(self, root: Path):
        directory = root / "articles"
        path = directory / ".workflow.sqlite3"
        if directory.resolve() != directory or path.is_symlink():
            raise StorageError("Unexpected workflow storage path.")
        directory.mkdir(exist_ok=True)
        self.path = path

    def connect(self):
        connection = sqlite3.connect(self.path, timeout=5)
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY, enabled INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS requests (
                id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, started INTEGER NOT NULL,
                calls INTEGER NOT NULL, input_tokens INTEGER NOT NULL DEFAULT 0,
                output_tokens INTEGER NOT NULL DEFAULT 0
            );
        """)
        return connection

    def enabled(self, connection):
        row = connection.execute("SELECT enabled FROM settings WHERE id=1").fetchone()
        config = load_settings().get("ai")
        return isinstance(config, dict) and config.get("enabled") is True and (row is None or row[0] == 1)

    def status(self):
        with closing(self.connect()) as connection:
            requests, calls, inputs, outputs = self.totals(connection, int(time.time()))
            return {
                "enabled": self.enabled(connection), "requests": requests, "reserved_calls": calls,
                "input_tokens": inputs, "output_tokens": outputs,
                "request_limit": DAILY_REQUESTS, "call_limit": DAILY_CALLS,
            }

    def set_enabled(self, enabled: bool):
        with closing(self.connect()) as connection, connection:
            connection.execute(
                "INSERT INTO settings VALUES (1, ?) ON CONFLICT(id) DO UPDATE SET enabled=excluded.enabled",
                (int(enabled),),
            )
        return self.status()

    @staticmethod
    def totals(connection, now):
        return connection.execute(
            """SELECT COUNT(*), COALESCE(SUM(calls), 0), COALESCE(SUM(input_tokens), 0),
                      COALESCE(SUM(output_tokens), 0) FROM requests WHERE started >= ?""",
            (now - now % 86400,),
        ).fetchone()

    @contextmanager
    def reserve(self, request_id: UUID, operation: str, payload: dict, calls: int):
        now = int(time.time())
        key = str(request_id)
        fingerprint = hashlib.sha256(json.dumps([operation, payload], sort_keys=True).encode()).hexdigest()
        with closing(self.connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            if not self.enabled(connection):
                raise AIUnavailable("AI is disabled. Enable it before requesting agent work.")
            if connection.execute(
                "SELECT 1 FROM requests WHERE id=? OR (fingerprint=? AND started>?)",
                (key, fingerprint, now - DUPLICATE_SECONDS),
            ).fetchone():
                raise AIRequestRejected(409, "This AI request was already submitted.")
            count, reserved, _, _ = self.totals(connection, now)
            if count >= DAILY_REQUESTS or reserved + calls > DAILY_CALLS:
                raise AIRequestRejected(429, "The daily AI request limit has been reached.")
            connection.execute(
                "INSERT INTO requests (id, fingerprint, started, calls) VALUES (?, ?, ?, ?)",
                (key, fingerprint, now, calls),
            )

        usage = ResearchUsage()

        def observe(inputs, outputs):
            with closing(self.connect()) as connection, connection:
                connection.execute(
                    "UPDATE requests SET input_tokens=input_tokens+?, output_tokens=output_tokens+? WHERE id=?",
                    (inputs, outputs, key),
                )
            usage.calls += 1
            usage.input_tokens += inputs
            usage.output_tokens += outputs

        token = usage_observer.set(observe)
        try:
            yield usage
        finally:
            usage_observer.reset(token)
