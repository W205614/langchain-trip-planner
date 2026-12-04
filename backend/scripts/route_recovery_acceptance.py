"""Interrupt the route provider inside the isolated Compose fixture and resume through public HTTP."""
import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import httpx

from assistant_proposal_acceptance import record, wait_task


def docker(*args):
    output = subprocess.run(["docker", *args], check=True, capture_output=True,
                            encoding="utf-8", errors="replace")
    return output.stdout + output.stderr


def wait_until(check, seconds=35):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        value = check()
        if value:
            return value
        time.sleep(.15)
    raise AssertionError("Timed out waiting for the isolated route interruption")


def run(report):
    agent = "trip-validation-agent-1"
    label = docker("inspect", "--format", '{{index .Config.Labels "com.docker.compose.project"}}', agent).strip()
    assert label == "trip-validation"
    key = os.environ["INTERNAL_SERVICE_KEY"]
    assert len(key) >= 32

    with httpx.Client(base_url="http://127.0.0.1:18080", timeout=40, trust_env=False) as owner, \
         httpx.Client(base_url="http://127.0.0.1:19000", timeout=10, trust_env=False,
                      headers={"X-Service-Key": key}) as internal:
        assert owner.get("/api/validation/fixture").raise_for_status().json()["offline_fixture"]
        username, password = "route_recovery_" + uuid4().hex[:12], secrets.token_urlsafe(24) + "A7!"
        registration = owner.post("/api/auth/register", json={"username": username, "password": password})
        registration.raise_for_status()
        owner.headers["Authorization"] = "Bearer " + registration.json()["access_token"]
        body = {"city": "路线恢复", "start_date": "2026-12-19", "end_date": "2026-12-19",
                "travel_days": 1, "transportation": "步行", "accommodation": "经济型酒店",
                "planning_input": {"day_start": "08:00", "day_end": "20:00"}}
        request_key = lambda: {"Idempotency-Key": str(uuid4())}
        since = datetime.now(timezone.utc).isoformat(timespec="seconds")
        task = owner.post("/api/trip/tasks", json=body, headers=request_key()).raise_for_status().json()["data"]["id"]
        report["interrupted_task"] = task
        wait_until(lambda: "fixture_route_pause" in docker("logs", "--since", since, agent))
        running = owner.get(f"/api/trip/tasks/{task}").raise_for_status().json()["data"]
        assert running["status"] == "running", running["status"]
        path = f"/internal/v2/executions/{running['execution_id']}/checkpoints"
        checkpoint = internal.get(path).raise_for_status().json()["checkpoints"]
        routes = next(item for item in checkpoint if item["stage"] == "routes")
        def signature(route):
            return hashlib.sha256(json.dumps(route["key"], ensure_ascii=False).encode()).hexdigest()
        finished = [signature(row) for row in routes["payload"]["routes"] if row["verified"]]
        unknown = [signature(row) for row in routes["payload"]["routes"]
                   if row.get("outcome") == "dispatch_outcome_unknown"]
        assert len(finished) == len(unknown) == 1, routes["payload"]
        report["before_interruption"] = running["recovery"]
        assert running["recovery"]["provider_dispatches"] == 2
        assert running["recovery"]["dispatch_outcome_unknown"] == 1
        docker("kill", agent)
        failed = wait_task(owner, task)
        assert failed["status"] == "failed", failed["status"]
        late = internal.post(path, json={"stage": "routes", "input_hash": routes["input_hash"],
                                         "payload": routes["payload"], "compatibility": routes["compatibility"],
                                         "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=1)).isoformat()})
        assert late.status_code == 409, late.text
        report["late_write_http"] = late.status_code
        docker("start", agent)
        wait_until(lambda: "healthy" == docker("inspect", "--format", "{{.State.Health.Status}}", agent).strip())
        child = owner.post(f"/api/tasks/{task}/resume", json={}, headers=request_key()).raise_for_status().json()["data"]["id"]
        report["resumed_task"] = child
        resumed = wait_task(owner, child)
        assert resumed["status"] in {"succeeded", "needs_attention"}, resumed
        assert resumed["resumed_from"] == task
        assert resumed["execution_id"] != running["execution_id"]
        recovery = resumed["recovery"]
        counts = Counter(re.findall(r"fixture_route_dispatch ([0-9a-f]{64})",
                                    docker("logs", "--since", since, agent)))
        assert all(counts[item] == 1 for item in finished + unknown), counts
        assert recovery["draft_reused"] and recovery["routes_reused"] >= 1
        assert recovery["provider_dispatches"] > 0 and sum(counts.values()) - 2 == recovery["provider_dispatches"]
        report["fixture_route_dispatches"] = dict(counts)
        report["resumed_recovery"] = recovery
        report["model_calls"] = [failed["usage"]["calls"], resumed["result"]["quality"]["usage"]["calls"]]
        assert report["model_calls"][1] == 0

        trip_id = resumed["result"]["id"]
        reopened = record(owner, trip_id)
        assert reopened["plan"] == resumed["result"]["data"]
        assert owner.get(f"/api/trip/tasks/{child}").raise_for_status().json()["data"]["recovery"] == recovery
        report["trip_id"] = trip_id
        report["saved_plan_sha256"] = hashlib.sha256(json.dumps(reopened["plan"], sort_keys=True).encode()).hexdigest()
        report["facts_to_check"] = reopened["quality"].get("data_gaps", [])
        feedback = owner.post("/api/feedback", json={
            "category": "time_conflict", "subject": "断点恢复回归",
            "message": "路线阶段中断后，核对保存的原候选、输入和失败结果。",
            "trip_id": trip_id, "task_id": task,
        }).raise_for_status().json()
        report["feedback_id"] = feedback["id"]
        assert owner.get(f"/api/admin/operations/feedback/{feedback['id']}").status_code == 403
        if os.environ.get("ROUTE_RECOVERY_BROWSER") == "1":
            subprocess.run(["node", "frontend/e2e/check-route-recovery.mjs"],
                           input=json.dumps({"username": username, "password": password, "task": child,
                                             "trip_id": trip_id, "recovery": recovery}),
                           capture_output=False, text=True, encoding="utf-8", check=True)
            report["browser_refreshed"] = True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8") as stream:
        result = {"passed": False, "supplier_mode": "offline_fixture", "external_paid_calls": 0}
        try:
            run(result)
            result["passed"] = True
        finally:
            json.dump(result, stream, indent=2, ensure_ascii=False)
    print(json.dumps({"passed": result["passed"], "recovery": result["resumed_recovery"]}))
