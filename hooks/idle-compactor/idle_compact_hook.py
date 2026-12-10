#!/usr/bin/env python3
"""Claude Code lifecycle hook for pre-expiry (30m before TTL) idle context compaction."""

from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable, Iterator

MAX_STDIN_BYTES = 16 * 1024 * 1024
ANTI_RECURSION_ENV = "CLAUDE_IDLE_COMPACT_ACTIVE"

HOOK_DIR = Path(__file__).resolve().parent
DEFAULT_STATE_DIR = Path.home() / ".claude" / ".state" / "idle-compactor"
_UNSET = object()


def resolve_default_config_path(script_file: Path | None = None) -> Path:
    """Prefer config.json next to the hook script (flat install), falling back to parent kit dir."""
    base_dir = Path(script_file).resolve().parent if script_file is not None else HOOK_DIR
    sibling = base_dir / "config.json"
    if sibling.exists():
        return sibling
    return base_dir.parent / "config.json"


DEFAULT_CONFIG_PATH = resolve_default_config_path()


def read_bounded_stdin(stream: Any = None, max_bytes: int = MAX_STDIN_BYTES) -> dict[str, Any]:
    src = stream if stream is not None else sys.stdin.buffer
    data = src.read(max_bytes + 1)
    if isinstance(data, str):
        data = data.encode("utf-8", errors="replace")
    if len(data) > max_bytes:
        raise ValueError("stdin_limit_exceeded")
    if not data.strip():
        return {}
    obj = json.loads(data.decode("utf-8", errors="strict"))
    if not isinstance(obj, dict):
        raise ValueError("stdin_not_object")
    return obj


def load_config(config_path: Path | None = None) -> dict[str, Any]:
    resolved = config_path if config_path is not None else resolve_default_config_path()
    defaults: dict[str, Any] = {
        "enabled": True,
        "cache_ttl_minutes": 60,
        "pre_expiry_lead_minutes": 30,
        "min_idle_floor_minutes": 15,
        "short_ttl_buffer_minutes": 6,
        "min_turns_since_compaction": 6,
        "min_estimated_tokens": 25000,
        "high_token_override": 40000,
        "cooldown_minutes": 30,
        "state_retention_hours": 168,
        "worker_poll_seconds": 30,
        "worker_idle_exit_seconds": 300,
        "command_timeout_seconds": 180,
        "claude_executable": "claude",
        "small_model": "",
        "compact_prompt": "/compact",
        "dry_run": False,
    }
    if not resolved.exists():
        return defaults
    try:
        loaded = json.loads(resolved.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            if "idle_minutes" in loaded and "cache_ttl_minutes" not in loaded and "idle_minutes_override" not in loaded:
                defaults["cache_ttl_minutes"] = None
            defaults.update(loaded)
    except Exception:
        pass
    return defaults


def resolve_pre_expiry_minutes(cfg: dict[str, Any]) -> float:
    override = cfg.get("idle_minutes_override")
    if isinstance(override, (int, float)) and float(override) > 0:
        return float(override)
    raw_ttl = cfg.get("cache_ttl_minutes")
    raw_idle = cfg.get("idle_minutes")
    if raw_ttl is None and isinstance(raw_idle, (int, float)) and float(raw_idle) > 0:
        return float(raw_idle)
    ttl = float(raw_ttl if isinstance(raw_ttl, (int, float)) else 60.0)
    lead = float(cfg.get("pre_expiry_lead_minutes", 30))
    floor = float(cfg.get("min_idle_floor_minutes", 15))
    short_buf = float(cfg.get("short_ttl_buffer_minutes", 6))
    if ttl <= 0:
        return max(1.0, float(raw_idle if isinstance(raw_idle, (int, float)) else 30.0))
    if ttl > lead:
        return max(floor, ttl - lead)
    buf = min(short_buf, max(1.0, ttl * 0.2))
    return max(min(floor, ttl * 0.5), ttl - buf)


def prune_stale_sessions(queue: dict[str, Any], now: float, retention_hours: float = 168.0) -> int:
    if retention_hours <= 0:
        return 0
    sessions = queue.get("sessions")
    if not isinstance(sessions, dict):
        return 0
    max_age = retention_hours * 3600.0
    to_del: list[str] = []
    for sid, entry in sessions.items():
        if not isinstance(entry, dict):
            to_del.append(sid)
            continue
        if isinstance(entry.get("idle_since"), (int, float)):
            continue
        last_ts = max(
            float(entry.get("last_compacted_at") or 0.0),
            float(entry.get("last_active_at") or 0.0),
            float(entry.get("last_failed_at") or 0.0),
        )
        if last_ts > 0 and now - last_ts > max_age:
            to_del.append(sid)
    for sid in to_del:
        sessions.pop(sid, None)
    return len(to_del)


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{time.time_ns()}.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


@contextlib.contextmanager
def file_mutex(lock_path: Path, timeout_sec: float = 5.0) -> Iterator[None]:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = lock_path.open("a+b")
    locked = False
    deadline = time.monotonic() + timeout_sec
    try:
        if os.name == "nt":
            import msvcrt

            fh.seek(0, os.SEEK_END)
            if fh.tell() == 0:
                fh.write(b"0")
                fh.flush()
            while True:
                try:
                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                    locked = True
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("queue_mutex_timeout")
                    time.sleep(0.02)
        else:
            import fcntl

            while True:
                try:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    locked = True
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise TimeoutError("queue_mutex_timeout")
                    time.sleep(0.02)
        yield
    finally:
        if locked:
            try:
                if os.name == "nt":
                    import msvcrt

                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        fh.close()


def load_queue(queue_path: Path) -> dict[str, Any]:
    if not queue_path.exists():
        return {"sessions": {}}
    try:
        data = json.loads(queue_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("sessions"), dict):
            return data
    except Exception:
        pass
    return {"sessions": {}}


def update_queue_locked(queue_path: Path, mutator: Callable[[dict[str, Any]], Any]) -> Any:
    lock_path = queue_path.with_suffix(".lock")
    with file_mutex(lock_path):
        queue = load_queue(queue_path)
        result = mutator(queue)
        atomic_write_json(queue_path, queue)
        return result


def append_log(state_dir: Path, level: str, event: str, **fields: Any) -> None:
    try:
        state_dir.mkdir(parents=True, exist_ok=True)
        log_path = state_dir / "idle-compactor.jsonl"
        if log_path.exists() and log_path.stat().st_size > 2 * 1024 * 1024:
            rotated = log_path.with_suffix(".jsonl.1")
            os.replace(log_path, rotated)
        record = {"ts": time.time(), "level": level, "event": event, **fields}
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass


def spawn_worker(worker_script: Path, config_path: Path, state_dir: Path) -> None:
    cmd = [
        sys.executable,
        str(worker_script),
        "--config",
        str(config_path),
        "--state-dir",
        str(state_dir),
    ]
    kwargs: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        creationflags = 0
        creationflags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
        creationflags |= getattr(subprocess, "DETACHED_PROCESS", 0)
        creationflags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        kwargs["creationflags"] = creationflags
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(cmd, **kwargs)


def handle_hook(
    phase: str,
    payload: dict[str, Any],
    *,
    config_path: Path | None = None,
    state_dir: Path | None = None,
    now_fn: Any = time.time,
    spawn_fn: Any = _UNSET,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    if state_dir is None:
        state_dir = DEFAULT_STATE_DIR
    if spawn_fn is _UNSET:
        spawn_fn = spawn_worker
    active_env = env if env is not None else os.environ
    if active_env.get(ANTI_RECURSION_ENV) == "1":
        return {}

    resolved_config = config_path if config_path is not None else resolve_default_config_path()
    cfg = load_config(resolved_config)
    if not cfg.get("enabled", True):
        return {}

    session_id = str(payload.get("session_id") or "").strip()
    if not session_id:
        return {}

    queue_path = state_dir / "queue.json"
    now = float(now_fn())

    if phase == "stop":
        if payload.get("stop_hook_active") is True:
            append_log(state_dir, "debug", "skip_stop_hook_active", session_id=session_id)
            return {}
        if payload.get("is_subagent") is True or payload.get("parent_session_id"):
            return {}
        transcript_path = str(payload.get("transcript_path") or "").strip()
        cwd = str(payload.get("cwd") or "").strip()

        def _mark_stop(queue: dict[str, Any]) -> None:
            sessions = queue["sessions"]
            entry = sessions.get(session_id) if isinstance(sessions.get(session_id), dict) else {}
            entry.update(
                {
                    "session_id": session_id,
                    "transcript_path": transcript_path or entry.get("transcript_path", ""),
                    "cwd": cwd or entry.get("cwd", ""),
                    "idle_since": now,
                    "status": "pending",
                }
            )
            sessions[session_id] = entry

        update_queue_locked(queue_path, _mark_stop)
        append_log(state_dir, "info", "scheduled_idle", session_id=session_id)
        worker_script = Path(__file__).resolve().parent / "idle_compact_worker.py"
        if spawn_fn is not None and worker_script.exists():
            try:
                spawn_fn(worker_script, resolved_config, state_dir)
            except Exception as exc:
                append_log(state_dir, "warn", "worker_spawn_failed", error_type=type(exc).__name__)
    elif phase == "active":
        def _mark_active(queue: dict[str, Any]) -> None:
            sessions = queue["sessions"]
            entry = sessions.get(session_id) if isinstance(sessions.get(session_id), dict) else {}
            entry.pop("idle_since", None)
            entry["status"] = "active"
            entry["last_active_at"] = now
            sessions[session_id] = entry

        update_queue_locked(queue_path, _mark_active)
        append_log(state_dir, "debug", "cancelled_on_user_prompt", session_id=session_id)
    elif phase == "compacted":
        payload_transcript = str(payload.get("transcript_path") or "").strip()

        def _mark_compacted(queue: dict[str, Any]) -> None:
            sessions = queue["sessions"]
            entry = sessions.get(session_id) if isinstance(sessions.get(session_id), dict) else {}
            entry.pop("idle_since", None)
            entry.pop("cooldown_until", None)
            entry["status"] = "compacted"
            entry["last_compacted_at"] = now
            transcript_path = payload_transcript or str(entry.get("transcript_path") or "").strip()
            if transcript_path:
                entry["transcript_path"] = transcript_path
                if Path(transcript_path).exists():
                    try:
                        entry["last_compacted_size"] = Path(transcript_path).stat().st_size
                    except OSError:
                        pass
            sessions[session_id] = entry

        update_queue_locked(queue_path, _mark_compacted)
        append_log(state_dir, "info", "observed_pre_compact", session_id=session_id)

    return {}


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    phase = args[0] if args else "stop"
    try:
        payload = read_bounded_stdin()
        result = handle_hook(phase, payload)
    except Exception as exc:
        append_log(DEFAULT_STATE_DIR, "warn", "hook_failed", phase=phase, error_type=type(exc).__name__)
        result = {}
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
