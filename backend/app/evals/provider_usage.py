"""Persistent, opt-in provider accounting for one approved evaluation campaign."""

from contextlib import closing, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_CEILING
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time
from uuid import uuid4


TEXT_LIMITS = {"diagnostics": 32, "paired": 52, "live": 12}
LIVE_LIMITS = {"amap": 80, "embedding": 8}
NANO_PER_USD = 1_000_000_000
LIMIT_NANO = 5 * NANO_PER_USD
_PRICE_FIELDS = ("input", "output", "cached_input", "cache_write")
_scope = ContextVar("eval_provider_case", default=None)


def enabled() -> bool:
    return bool(os.environ.get("TRIP_EVAL_USAGE_LEDGER"))


@contextmanager
def case_usage(case_id: str, *, phase: str, attempt: str, operation: str = ""):
    if phase not in TEXT_LIMITS or not case_id or not str(attempt):
        raise ValueError("Invalid evaluation phase, case or attempt")
    token = _scope.set((phase, case_id, str(attempt), operation))
    try:
        yield
    finally:
        _scope.reset(token)


def _config_path(name: str) -> Path:
    path = Path(os.environ.get(name, ""))
    if not path.is_absolute():
        raise ValueError(f"{name} must be an absolute path")
    return path


def _rate_card(path: Path):
    raw = path.read_bytes()
    data = json.loads(raw, parse_float=Decimal)
    if not isinstance(data, dict) or set(data) != {"as_of", "models"}:
        raise ValueError("Expected a dated evaluation rate card")
    date.fromisoformat(data["as_of"])
    models = data["models"]
    if not isinstance(models, dict) or not models:
        raise ValueError("Evaluation rate card has no models")
    for name, prices in models.items():
        if not name or not isinstance(prices, dict) or set(prices) != set(_PRICE_FIELDS):
            raise ValueError("Expected input, output, cached_input and cache_write rates")
        if any(type(value) not in {int, Decimal} or not Decimal(value).is_finite() or value < 0
               for value in prices.values()) or prices["input"] == 0:
            raise ValueError("Evaluation rates must be finite, nonnegative and have positive input price")
    return hashlib.sha256(raw).hexdigest(), data["as_of"], models


@contextmanager
def _connection(path: Path):
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA synchronous=FULL")
        yield db


def _campaign(db, rate_hash, as_of):
    db.execute("""CREATE TABLE IF NOT EXISTS eval_rate_card (
      id INTEGER PRIMARY KEY CHECK (id = 1), sha256 TEXT NOT NULL, as_of TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS eval_requests (
      request_id TEXT PRIMARY KEY, phase TEXT NOT NULL, case_id TEXT NOT NULL,
      attempt TEXT NOT NULL, operation TEXT NOT NULL, kind TEXT NOT NULL,
      model_requested TEXT, model_returned TEXT, java_request_key TEXT, provider_request_id TEXT,
      status TEXT NOT NULL DEFAULT 'outcome_unknown', http_status INTEGER,
      reserved_nano INTEGER NOT NULL, estimated_nano INTEGER,
      input_tokens INTEGER, output_tokens INTEGER, cached_input_tokens INTEGER,
      cache_write_tokens INTEGER, reasoning_tokens INTEGER,
      ttft_seconds REAL, elapsed_seconds REAL, reserved_at_unix REAL NOT NULL)""")
    db.execute("INSERT OR IGNORE INTO eval_rate_card VALUES (1, ?, ?)", (rate_hash, as_of))
    if db.execute("SELECT sha256 FROM eval_rate_card WHERE id = 1").fetchone()[0] != rate_hash:
        raise ValueError("Rate card differs from the one already frozen for this campaign")


def _nano_cost(token_rates):
    # USD/1M to nano USD per token. Round each request upward before summing.
    return int(sum((Decimal(tokens) * rate * 1000 for tokens, rate in token_rates), Decimal(0))
               .to_integral_value(rounding=ROUND_CEILING))


def _request_scope(operation):
    scope = _scope.get()
    if scope is not None:
        phase, case_id, attempt, scoped_operation = scope
        return phase, case_id, attempt, scoped_operation or operation
    if os.environ.get("TRIP_EVAL_USAGE_PHASE") != "live":
        raise ValueError("An evaluation case scope is required for provider sends")
    from ..services.durable_execution import outbound_execution_var, outbound_operation_var
    identity = outbound_execution_var.get() or outbound_operation_var.get() or "live"
    return "live", str(identity), "1", operation


@dataclass(frozen=True)
class Reservation:
    path: Path
    identity: str
    started: float
    prices: dict | None
    kind: str


def reserve(kind, *, model, input_bound, output_bound, operation, java_request_key=None):
    if not enabled():
        return None
    from ..services.call_budget import CallBudgetExceeded
    phase, case_id, attempt, operation = _request_scope(operation)
    if kind == "text":
        limit = TEXT_LIMITS[phase]
    else:
        limit = LIVE_LIMITS.get(kind, 0) if phase == "live" else 0
    if not limit:
        raise CallBudgetExceeded(f"Evaluation phase {phase} excludes {kind} sends")
    path = _config_path("TRIP_EVAL_USAGE_LEDGER")
    rate_hash, as_of, models = _rate_card(_config_path("TRIP_EVAL_RATE_CARD"))
    prices = models.get(model)
    if kind != "amap" and (prices is None or input_bound is None or output_bound is None):
        raise CallBudgetExceeded("No bounded request and frozen price for this evaluation model")
    if kind == "text" and input_bound > 272_000:
        raise CallBudgetExceeded("Evaluation exceeds the frozen short-context price tier")
    if kind == "embedding" and prices["output"] != 0:
        raise CallBudgetExceeded("Embedding model rates must have zero output price")
    reserved_nano = 0 if prices is None else _nano_cost((
        (input_bound, max(prices[field] for field in ("input", "cached_input", "cache_write"))),
        (output_bound, prices["output"]),
    ))
    identity = str(uuid4())
    with _connection(path) as db:
        db.execute("BEGIN IMMEDIATE")
        _campaign(db, rate_hash, as_of)
        used = db.execute("SELECT count(*) FROM eval_requests WHERE phase=? AND kind=?", (phase, kind)).fetchone()[0]
        total = db.execute("SELECT coalesce(sum(reserved_nano), 0) FROM eval_requests").fetchone()[0]
        if used >= limit or total + reserved_nano > LIMIT_NANO:
            raise CallBudgetExceeded(f"Evaluation {phase} {kind} count or cost budget exhausted")
        db.execute("""INSERT INTO eval_requests
          (request_id, phase, case_id, attempt, operation, kind, model_requested, java_request_key,
           reserved_nano, reserved_at_unix) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
          (identity, phase, case_id, attempt, operation, kind, model, java_request_key, reserved_nano, time.time()))
    return Reservation(path, identity, time.perf_counter(), prices, kind)


def _count(value):
    return value if type(value) is int and value >= 0 else None


def _tokens(usage, kind):
    usage = usage if isinstance(usage, dict) else {}
    input_total = _count(usage.get("prompt_tokens", usage.get("input_tokens")))
    output_total = _count(usage.get("completion_tokens", usage.get("output_tokens", 0 if kind == "embedding" else None)))
    input_details = usage.get("prompt_tokens_details") or usage.get("input_tokens_details")
    output_details = usage.get("completion_tokens_details") or usage.get("output_tokens_details")
    input_details = input_details if isinstance(input_details, dict) else {}
    output_details = output_details if isinstance(output_details, dict) else {}
    return (input_total, output_total, _count(input_details.get("cached_tokens")),
            _count(input_details.get("cache_write_tokens", input_details.get("cache_creation_input_tokens"))),
            _count(output_details.get("reasoning_tokens")))


def _estimate(tokens, prices, kind):
    input_total, output_total, cached, cache_write, _ = tokens
    if prices is None or input_total is None or output_total is None:
        return None
    if cached is None and kind == "text" and prices["cached_input"] != prices["input"]:
        return None
    if (cached or 0) + (cache_write or 0) > input_total:
        return None
    return _nano_cost(((input_total - (cached or 0) - (cache_write or 0), prices["input"]),
                       (cached or 0, prices["cached_input"]), (cache_write or 0, prices["cache_write"]),
                       (output_total, prices["output"])))


def complete(reservation, *, status, http_status=None, provider_request_id=None, model=None, usage=None, ttft=None):
    if reservation is None:
        return
    tokens = _tokens(usage, reservation.kind)
    with _connection(reservation.path) as db:
        db.execute("""UPDATE eval_requests SET status=?, http_status=?, provider_request_id=?,
          model_returned=?, input_tokens=?, output_tokens=?, cached_input_tokens=?, cache_write_tokens=?,
          reasoning_tokens=?, estimated_nano=?, ttft_seconds=?, elapsed_seconds=?
          WHERE request_id=? AND status='outcome_unknown'""",
          (status, http_status, provider_request_id, model, *tokens,
           _estimate(tokens, reservation.prices, reservation.kind), ttft,
           time.perf_counter() - reservation.started, reservation.identity))


def read_usage(path: Path, *, phase: str | None = None):
    if not path.exists():
        return []
    with _connection(path) as db:
        rows = db.execute("SELECT * FROM eval_requests WHERE (? IS NULL OR phase=?) ORDER BY rowid", (phase, phase))
        results = []
        for entry in rows:
            row = dict(entry)
            row["reserved_usd"] = row.pop("reserved_nano") / NANO_PER_USD
            estimated = row.pop("estimated_nano")
            row["estimated_usd"] = None if estimated is None else estimated / NANO_PER_USD
            results.append(row)
        return results


def summarize_usage(rows):
    billed = [row for row in rows if row["kind"] in {"text", "embedding"}]
    known = [row for row in billed if row["estimated_usd"] is not None]
    with_tokens = [row for row in billed if row["input_tokens"] is not None and row["output_tokens"] is not None]
    return {
        "send_counts": {kind: sum(row["kind"] == kind for row in rows) for kind in ("text", "embedding", "amap")},
        "reserved_usd": round(sum(row["reserved_usd"] for row in billed), 9),
        "known_estimated_usd": round(sum(row["estimated_usd"] for row in known), 9),
        "billed_requests": len(billed), "usage_known": len(with_tokens), "cost_known": len(known),
        "input_tokens_known_total": sum(row["input_tokens"] for row in with_tokens),
        "output_tokens_known_total": sum(row["output_tokens"] for row in with_tokens),
    }
