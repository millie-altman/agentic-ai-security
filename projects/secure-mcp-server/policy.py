"""Deterministic, local-only policy for synthetic security tools."""
import json
import re
import sys
import time
from collections import deque
from threading import Lock

TOOLS = {
    "lookup_cve": ("reader", "analyst"),
    "search_ioc": ("reader", "analyst"),
    "query_logs": ("analyst",),
}
FIXTURES = {
    "lookup_cve": {"CVE-2099-0001": {"id": "CVE-2099-0001", "summary": "Fictional lab vulnerability", "synthetic": True}},
    "search_ioc": {"example.invalid": {"indicator": "example.invalid", "classification": "synthetic", "synthetic": True}},
    "query_logs": {"LAB-001": {"alert_id": "LAB-001", "event": "Synthetic failed login", "synthetic": True}},
}
PATTERNS = {
    "lookup_cve": r"CVE-[0-9]{4}-[0-9]{4,7}",
    "search_ioc": r"[a-z0-9][a-z0-9.-]{0,126}",
    "query_logs": r"LAB-[0-9]{3}",
}

class Policy:
    def __init__(self, role: str, limit: int = 30, clock=time.monotonic, audit=None):
        if role not in {"reader", "analyst"}:
            raise ValueError("Invalid operator role")
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("Invalid request limit")
        self._role = role
        self._limit = limit
        self._clock = clock
        self._audit = audit if audit is not None else self._stderr
        self._requests = deque()
        self._lock = Lock()

    @staticmethod
    def _stderr(event):
        print(json.dumps(event, separators=(",", ":")), file=sys.stderr, flush=True)

    def _decision(self, tool, reason, data=None):
        # Never include raw arguments, tool results, or arbitrary tool names.
        self._audit({"tool": tool if tool in TOOLS else "unknown",
                     "role": self._role, "decision": reason})
        if reason != "allowed":
            return {"ok": False, "error": reason}
        return {"ok": True, "record": data}

    def call(self, tool: str, value: str):
        with self._lock:
            now = self._clock()
            while self._requests and now - self._requests[0] >= 60:
                self._requests.popleft()
            if len(self._requests) >= self._limit:
                return self._decision(tool, "rate_limited")
            self._requests.append(now)
            if tool not in TOOLS or self._role not in TOOLS[tool]:
                return self._decision(tool, "denied")
            if type(value) is not str or len(value) > 128 or not re.fullmatch(PATTERNS[tool], value):
                return self._decision(tool, "invalid_argument")
            record = FIXTURES[tool].get(value)
            if record is None:
                return self._decision(tool, "not_found")
            return self._decision(tool, "allowed", dict(record))
