"""Local supervised Orca transport for a caller holding the matter lock.

One Run per control folder. The active host reviews independently. A successful
receipt is transport evidence only, never a legal decision. A missing dispatch
link in a completed task requires a successful worker-show with matching IDs.
An ambiguous launch always needs manual reconciliation, never an automatic retry.
"""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _identifier(value):
    _check(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,255}", value),
           "缺少有效的 Orca 编号")
    return value


def _load(folder):
    file = folder / "receipt.json"
    _check(folder.is_dir() and not folder.is_symlink() and not file.is_symlink(),
           "请核对控制目录和回执的路径")
    if not file.exists():
        return {"run": None, "jobs": {}}
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError("无法读取已有派发记录，禁止重新派发") from exc
    _check(isinstance(data, dict) and isinstance(data.get("jobs"), dict)
           and all(isinstance(item, dict) for item in data["jobs"].values()),
           "派发记录格式错误")
    if data.get("run") is not None:
        _identifier(data["run"])
    else:
        _check(data["jobs"] and all(r.get("stage") == "creating_run" for r in data["jobs"].values()),
               "派发记录缺少 Run 编号")
    return data


def _save(folder, data):
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=folder, encoding="utf-8", delete=False) as tmp:
            json.dump(data, tmp, ensure_ascii=False, indent=2)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp.name, folder / "receipt.json")
    except OSError as exc:
        raise ValueError("无法保存派发记录，请人工检查原任务") from exc


def _call(op, *args):
    command = ["orca", "orchestration", op, "--environment", "local", *args, "--full", "--json"]
    try:
        proc = subprocess.run(command, cwd=ROOT, capture_output=True, encoding="utf-8", timeout=120)
        data = json.loads(proc.stdout)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise ValueError(f"{op} 未取得有效回执，请核对 Orca 原任务，勿重发") from exc
    _check(proc.returncode == 0 and isinstance(data, dict) and data.get("ok") is True
           and isinstance(data.get("result"), dict), f"{op} 未确认，先核对 Orca 原任务")
    return data["result"]


def _match(obj, expected, *keys, required=False):
    values = [obj[k] for k in keys if obj.get(k) is not None and obj[k] != ""]
    _check((values or not required) and all(value == expected for value in values),
           f"Orca 回执 {keys[0]} 缺失或不符")
    return bool(values)


def dispatch(folder: Path, job: str = "primary", agent: str = "gemini", spec: str = "") -> dict:
    """Create one supervised Task. Persist intent before every lifecycle change."""
    _check(isinstance(job, str) and re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}", job),
           "任务名须为匿名角色代号")
    _check(isinstance(agent, str) and re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", agent),
           "请核对已安装的 Agent ID")
    _check(isinstance(spec, str) and spec.strip() and "\0" not in spec, "任务说明无效")
    data = _load(folder)
    jobs = data["jobs"]
    _check(job not in jobs, "已有派发记录，请核验原任务，禁止重复派发")
    _check(all(r.get("stage") == "sent" for r in jobs.values()), "尚有派发未确认，先核对原任务")
    rec = jobs[job] = {"agent": agent, "created": _now(), "stage": "creating_run",
                       "spec_sha256": hashlib.sha256(spec.encode()).hexdigest()}
    if not data["run"]:
        _save(folder, data)
        run = _call("run-create", "--objective", "Scoped legal review").get("run")
        _check(isinstance(run, dict), "缺少 Run 回执")
        data["run"] = _identifier(run.get("id"))
    run_id = data["run"]
    rec["stage"] = "creating_task"
    _save(folder, data)
    task = _call("task-create", "--run", run_id, "--task-title", job, "--spec", spec).get("task")
    _check(isinstance(task, dict), "缺少 Task 回执")
    _match(task, run_id, "run_id", "runId")
    rec["task"] = _identifier(task.get("id"))
    _check(not any(r.get("task") == rec["task"] for k, r in jobs.items() if k != job), "任务编号重复")
    rec["stage"] = "starting"
    _save(folder, data)
    reply = _call("worker-start", "--run", run_id, "--task", rec["task"],
                  "--worktree", "current", "--agent", agent)
    rec["dispatch"] = _identifier(reply.get("dispatchId"))
    rec["state"] = reply.get("state")
    launch = reply.get("launch")
    rec["effective"] = launch.get("effective") if isinstance(launch, dict) else None
    _save(folder, data)
    _match(reply, run_id, "runId", "run_id")
    _match(reply, rec["task"], "taskId", "task_id", required=True)
    _match(reply, rec["dispatch"], "dispatchId", "dispatch_id", required=True)
    _check(not any(r.get("dispatch") == rec["dispatch"] for k, r in jobs.items() if k != job),
           "派发编号重复")
    _check(isinstance(rec["state"], str) and rec["state"].strip()
           and rec["state"] not in ("failed", "unknown", "outcome_unknown", "cancelled", "canceled"),
           "启动状态未确认，勿重新派发")
    if isinstance(rec["effective"], dict):
        _match(rec["effective"], agent, "agent", "agentId")
    rec["stage"] = "sent"
    _save(folder, data)
    return {"run": run_id, "job": job, **rec}


def _tasks(run):
    reply = _call("task-list", "--run", run)
    _match(reply, run, "runId", "run_id")
    rows = reply.get("tasks")
    _check(isinstance(rows, list), "未取得任务清单")
    result = {}
    for row in rows:
        _check(isinstance(row, dict), "任务清单格式错误")
        _match(row, run, "runId", "run_id")
        task_id = _identifier(row.get("id"))
        _check(task_id not in result, "任务列表存在重复编号")
        result[task_id] = row
    return result


def _confirm_worker(run, rec):
    info = _call("worker-show", "--dispatch", rec["dispatch"])
    row = info.get("dispatch", info)
    _check(isinstance(row, dict), "无法验证派发记录")
    _match(row, run, "run_id", "runId")
    _match(row, rec["task"], "task_id", "taskId", required=True)
    _match(row, rec["dispatch"], "dispatch_id", "dispatchId", "id", required=True)
    _check(row.get("outcome") == "succeeded", "派发缺少成功回执，须人工核对")


def verify(folder: Path, job: str) -> dict:
    """Require a completed task, tied to the specific launch, on every call."""
    data = _load(folder)
    rec = data["jobs"].get(job)
    _check(rec and rec.get("stage") == "sent", "任务未派发或启动回执不明")
    run = _identifier(data.get("run"))
    task_id = _identifier(rec.get("task"))
    dispatch_id = _identifier(rec.get("dispatch"))
    row = _tasks(run).get(task_id)
    _check(row and row.get("status") == "completed", "原任务未完成或未找到")
    _match(row, task_id, "taskId", "task_id")
    linked = _match(row, dispatch_id, "dispatch_id", "dispatchId")
    if not linked:
        _confirm_worker(run, rec)
    rec.update(verified_at=_now(), verified_by="task-list" if linked else "task-list+worker-show")
    _save(folder, data)
    return {"run": run, "job": job, **rec, "status": "completed"}


def inspect_run(folder: Path) -> dict:
    """Inspect recorded and live statuses without consuming the Orca inbox."""
    data = _load(folder)
    tasks = _tasks(data["run"]) if data.get("run") else {}
    return {**data, "remote": {key: task.get("status") for key, task in tasks.items()}}
