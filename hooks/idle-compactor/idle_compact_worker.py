#!/usr/bin/env python3
"""Background pre-expiry idle-compaction worker for Claude Code (parameterized, anti-recursive)."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from idle_compact_hook import (  # noqa: E402
    ANTI_RECURSION_ENV,
    DEFAULT_STATE_DIR,
    append_log,
    load_config,
    load_queue,
    prune_stale_sessions,
    resolve_default_config_path,
    resolve_pre_expiry_minutes,
    update_queue_locked,
)

SAFE_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,127}$")
SAFE_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,127}$")
MAX_TRANSCRIPT_BYTES = 32 * 1024 * 1024


def estimate_text_tokens(text: str) -> int:
    if not text:
        return 0
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    return cjk + max(0, (len(text) - cjk + 3) // 4)


def inspect_claude_transcript(transcript_path: Path) -> dict[str, Any]:
    if not transcript_path.exists() or not transcript_path.is_file():
        return {"exists": False, "turns": 0, "estimated_tokens": 0, "size": 0, "mtime": 0.0}

    st = transcript_path.stat()
    if st.st_size > MAX_TRANSCRIPT_BYTES:
        return {
            "exists": True,
            "turns": 999,
            "estimated_tokens": st.st_size // 4,
            "size": st.st_size,
            "mtime": st.st_mtime,
            "oversized": True,
            "is_subagent": False,
        }

    records: list[dict[str, Any]] = []
    with transcript_path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    records.append(obj)
            except json.JSONDecodeError:
                continue

    explicit_subagent = False
    total_user_turns = 0
    for rec in records:
        if rec.get("isSidechain") is True or rec.get("parentSessionId"):
            explicit_subagent = True
        msg = rec.get("message") if isinstance(rec.get("message"), dict) else {}
        if str(msg.get("role") or rec.get("type") or "") == "user":
            total_user_turns += 1

    last_compact_idx = -1
    for idx in range(len(records) - 1, -1, -1):
        rec = records[idx]
        if (
            rec.get("subtype") == "compact_boundary"
            or rec.get("type") in {"summary", "compact_boundary"}
            or rec.get("isCompactSummary") is True
        ):
            last_compact_idx = idx
            break

    tail = records[last_compact_idx + 1 :]
    user_turns = 0
    reported_tokens = 0
    fallback_tokens = 0

    for rec in tail:
        rec_type = str(rec.get("type") or "")
        msg = rec.get("message") if isinstance(rec.get("message"), dict) else {}
        role = str(msg.get("role") or rec_type)
        if role == "user":
            user_turns += 1

        usage = msg.get("usage") if isinstance(msg.get("usage"), dict) else rec.get("usage")
        if isinstance(usage, dict):
            sample = (
                int(usage.get("input_tokens") or 0)
                + int(usage.get("cache_read_input_tokens") or 0)
                + int(usage.get("cache_creation_input_tokens") or 0)
                + int(usage.get("output_tokens") or 0)
            )
            if sample > reported_tokens:
                reported_tokens = sample

        content = msg.get("content")
        if isinstance(content, str):
            fallback_tokens += estimate_text_tokens(content)
        elif isinstance(content, list):
            for block in content:
                if isinstance(block, dict):
                    for key in ("text", "thinking", "content"):
                        val = block.get(key)
                        if isinstance(val, str):
                            fallback_tokens += estimate_text_tokens(val)

    return {
        "exists": True,
        "turns": user_turns,
        "estimated_tokens": max(reported_tokens, fallback_tokens),
        "size": st.st_size,
        "mtime": st.st_mtime,
        "is_subagent": explicit_subagent or (bool(records) and total_user_turns == 0),
        "already_compacted_at_tail": last_compact_idx == len(records) - 1 and len(records) > 0,
    }


def build_compact_command(session_id: str, cfg: dict[str, Any]) -> list[str]:
    if not SAFE_SESSION_ID_RE.match(session_id):
        raise ValueError("invalid_session_id")
    exe = str(cfg.get("claude_executable") or "claude").strip()
    if not exe or exe.startswith("-"):
        raise ValueError("invalid_executable")
    prompt = str(cfg.get("compact_prompt") or "/compact").strip()
    if not prompt.startswith("/compact"):
        prompt = "/compact " + prompt
    cmd = [exe, "--resume", session_id, "-p", prompt]
    small_model = str(cfg.get("small_model") or "").strip()
    if small_model:
        if not SAFE_MODEL_RE.match(small_model):
            raise ValueError("invalid_small_model")
        cmd.extend(["--model", small_model])
    return cmd


def default_runner(cmd: list[str], cwd: str | None, env: dict[str, str], timeout_sec: int) -> int:
    run_cwd = cwd if cwd and Path(cwd).is_dir() else None
    kwargs: dict[str, Any] = {
        "cwd": run_cwd,
        "env": env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "timeout": timeout_sec,
        "check": False,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.run(cmd, **kwargs)
    return proc.returncode


def _merge_session(queue_path: Path, session_id: str, mutator: Callable[[dict[str, Any]], None]) -> None:
    def _apply(queue: dict[str, Any]) -> None:
        sessions = queue["sessions"]
        entry = sessions.get(session_id)
        if not isinstance(entry, dict):
            return
        mutator(entry)
        sessions[session_id] = entry

    update_queue_locked(queue_path, _apply)


def _session_still_matches(queue_path: Path, session_id: str, expected_idle_since: float) -> bool:
    latest = load_queue(queue_path)["sessions"].get(session_id)
    if not isinstance(latest, dict):
        return False
    cur_idle = latest.get("idle_since")
    return isinstance(cur_idle, (int, float)) and float(cur_idle) == expected_idle_since


def process_due_sessions(
    *,
    config_path: Path | None = None,
    state_dir: Path = DEFAULT_STATE_DIR,
    now_fn: Callable[[], float] = time.time,
    runner: Callable[[list[str], str | None, dict[str, str], int], int] = default_runner,
) -> dict[str, str]:
    resolved_config = config_path if config_path is not None else resolve_default_config_path()
    cfg = load_config(resolved_config)
    if not cfg.get("enabled", True):
        return {}

    queue_path = state_dir / "queue.json"
    snapshot = load_queue(queue_path)
    sessions_snapshot = snapshot["sessions"]
    now = float(now_fn())
    retention_hours = float(cfg.get("state_retention_hours", 168))
    if sessions_snapshot:
        update_queue_locked(queue_path, lambda q: prune_stale_sessions(q, now, retention_hours))

    idle_sec = resolve_pre_expiry_minutes(cfg) * 60.0
    cooldown_sec = float(cfg.get("cooldown_minutes", 30)) * 60.0
    min_turns = int(cfg.get("min_turns_since_compaction", 6))
    min_tokens = int(cfg.get("min_estimated_tokens", 25000))
    high_token_override = int(cfg.get("high_token_override", 40000))
    timeout_sec = int(cfg.get("command_timeout_seconds", 180))

    outcomes: dict[str, str] = {}

    for session_id, entry in list(sessions_snapshot.items()):
        if not isinstance(entry, dict):
            continue
        idle_since_raw = entry.get("idle_since")
        if not isinstance(idle_since_raw, (int, float)):
            continue
        idle_since = float(idle_since_raw)
        if now - idle_since < idle_sec:
            continue

        cooldown_until = entry.get("cooldown_until")
        if isinstance(cooldown_until, (int, float)) and now < float(cooldown_until):
            outcomes[session_id] = "cooldown"
            continue

        last_compacted_at = entry.get("last_compacted_at")
        if isinstance(last_compacted_at, (int, float)) and now - float(last_compacted_at) < cooldown_sec:
            outcomes[session_id] = "cooldown"
            continue

        transcript_raw = str(entry.get("transcript_path") or "").strip()
        if not transcript_raw:
            def _skip_no_transcript(e: dict[str, Any]) -> None:
                if e.get("idle_since") == idle_since:
                    e.pop("idle_since", None)
                    e["status"] = "skipped_no_transcript"

            _merge_session(queue_path, session_id, _skip_no_transcript)
            outcomes[session_id] = "skipped_no_transcript"
            append_log(state_dir, "warn", "skip_no_transcript", session_id=session_id)
            continue

        stats = inspect_claude_transcript(Path(transcript_raw))
        if not stats.get("exists"):
            def _skip_missing(e: dict[str, Any]) -> None:
                if e.get("idle_since") == idle_since:
                    e.pop("idle_since", None)
                    e["status"] = "skipped_missing_transcript"

            _merge_session(queue_path, session_id, _skip_missing)
            outcomes[session_id] = "skipped_missing_transcript"
            continue

        if stats.get("is_subagent"):
            def _skip_subagent(e: dict[str, Any]) -> None:
                if e.get("idle_since") == idle_since:
                    e.pop("idle_since", None)
                    e["status"] = "skipped_subagent"

            _merge_session(queue_path, session_id, _skip_subagent)
            outcomes[session_id] = "skipped_subagent"
            continue

        if now - float(stats["mtime"]) < idle_sec:
            new_idle = float(stats["mtime"])

            def _reschedule(e: dict[str, Any]) -> None:
                if e.get("idle_since") == idle_since:
                    e["idle_since"] = new_idle

            _merge_session(queue_path, session_id, _reschedule)
            outcomes[session_id] = "rescheduled_recent_write"
            continue

        if stats.get("already_compacted_at_tail") or (
            isinstance(entry.get("last_compacted_size"), int)
            and stats["size"] <= entry["last_compacted_size"]
        ):
            def _mark_already(e: dict[str, Any]) -> None:
                if e.get("idle_since") == idle_since:
                    e.pop("idle_since", None)
                    e["status"] = "already_compacted"

            _merge_session(queue_path, session_id, _mark_already)
            outcomes[session_id] = "already_compacted"
            continue

        below_turns = stats["turns"] < min_turns
        below_tokens = stats["estimated_tokens"] < min_tokens
        high_tok_bypass = high_token_override > 0 and stats["turns"] >= 1 and stats["estimated_tokens"] >= high_token_override
        if (below_turns or below_tokens) and not high_tok_bypass:
            def _mark_below(e: dict[str, Any]) -> None:
                if e.get("idle_since") == idle_since:
                    e.pop("idle_since", None)
                    e["status"] = "below_threshold"

            _merge_session(queue_path, session_id, _mark_below)
            outcomes[session_id] = "below_threshold"
            append_log(
                state_dir,
                "info",
                "skip_below_threshold",
                session_id=session_id,
                turns=stats["turns"],
                estimated_tokens=stats["estimated_tokens"],
            )
            continue

        try:
            cmd = build_compact_command(session_id, cfg)
        except ValueError as exc:
            reason = str(exc) or "invalid_command_args"

            def _mark_invalid(e: dict[str, Any]) -> None:
                if e.get("idle_since") == idle_since:
                    e.pop("idle_since", None)
                    e["status"] = reason

            _merge_session(queue_path, session_id, _mark_invalid)
            outcomes[session_id] = reason
            append_log(state_dir, "warn", "invalid_command_args", reason=reason, error_type=type(exc).__name__)
            continue

        if cfg.get("dry_run"):
            def _mark_dry(e: dict[str, Any]) -> None:
                if e.get("idle_since") == idle_since:
                    e.pop("idle_since", None)
                    e["status"] = "dry_run"

            _merge_session(queue_path, session_id, _mark_dry)
            outcomes[session_id] = "dry_run"
            append_log(state_dir, "info", "dry_run_compact", session_id=session_id)
            continue

        if not _session_still_matches(queue_path, session_id, idle_since):
            outcomes[session_id] = "cancelled_before_run"
            continue

        env = dict(os.environ)
        env[ANTI_RECURSION_ENV] = "1"
        try:
            rc = runner(cmd, str(entry.get("cwd") or "") or None, env, timeout_sec)
            done_ts = float(now_fn())
            if rc == 0:
                try:
                    new_size = Path(transcript_raw).stat().st_size
                except OSError:
                    new_size = stats["size"]

                def _mark_done(e: dict[str, Any]) -> None:
                    e["last_compacted_at"] = done_ts
                    e["last_compacted_size"] = new_size
                    e.pop("cooldown_until", None)
                    if e.get("idle_since") == idle_since:
                        e.pop("idle_since", None)
                        e["status"] = "compacted"

                _merge_session(queue_path, session_id, _mark_done)
                outcomes[session_id] = "compacted"
                append_log(
                    state_dir,
                    "info",
                    "compacted",
                    session_id=session_id,
                    turns=stats["turns"],
                    estimated_tokens=stats["estimated_tokens"],
                )
            else:
                def _mark_failed(e: dict[str, Any]) -> None:
                    e["last_failed_at"] = done_ts
                    e["cooldown_until"] = done_ts + cooldown_sec
                    if e.get("idle_since") == idle_since:
                        e.pop("idle_since", None)
                        e["status"] = "failed"

                _merge_session(queue_path, session_id, _mark_failed)
                outcomes[session_id] = f"failed_rc_{rc}"
                append_log(state_dir, "error", "compact_nonzero_exit", session_id=session_id, rc=rc)
        except Exception as exc:
            done_ts = float(now_fn())

            def _mark_exc(e: dict[str, Any]) -> None:
                e["last_failed_at"] = done_ts
                e["cooldown_until"] = done_ts + cooldown_sec
                if e.get("idle_since") == idle_since:
                    e.pop("idle_since", None)
                    e["status"] = "failed"

            _merge_session(queue_path, session_id, _mark_exc)
            outcomes[session_id] = "failed_exception"
            append_log(state_dir, "error", "compact_exception", session_id=session_id, error_type=type(exc).__name__)

    return outcomes


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        ERROR_ACCESS_DENIED = 5
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return ctypes.get_last_error() == ERROR_ACCESS_DENIED
        try:
            exit_code = ctypes.c_ulong()
            if kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return exit_code.value == STILL_ACTIVE
            return True
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def _acquire_lock(lock_path: Path) -> bool:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(3):
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, str(os.getpid()).encode("utf-8"))
            finally:
                os.close(fd)
            return True
        except FileExistsError:
            try:
                existing_pid = int(lock_path.read_text(encoding="utf-8").strip())
            except Exception:
                existing_pid = -1
            if existing_pid == os.getpid():
                return True
            if existing_pid > 0 and _pid_alive(existing_pid):
                return False
            try:
                lock_path.unlink()
            except OSError:
                return False
        except OSError:
            return False
    return False


def run_daemon(config_path: Path | None, state_dir: Path, once: bool = False) -> int:
    if once:
        process_due_sessions(config_path=config_path, state_dir=state_dir)
        return 0

    lock_path = state_dir / "worker.lock"
    if not _acquire_lock(lock_path):
        return 0

    try:
        empty_since: float | None = None
        while True:
            poll_sec = 30
            try:
                cfg = load_config(config_path)
                poll_sec = max(5, int(cfg.get("worker_poll_seconds", 30)))
                idle_exit_sec = max(30, int(cfg.get("worker_idle_exit_seconds", 300)))
                process_due_sessions(config_path=config_path, state_dir=state_dir)

                queue = load_queue(state_dir / "queue.json")
                has_pending = any(
                    isinstance(v, dict) and isinstance(v.get("idle_since"), (int, float))
                    for v in queue["sessions"].values()
                )
                if has_pending:
                    empty_since = None
                else:
                    if empty_since is None:
                        empty_since = time.time()
                    elif time.time() - empty_since >= idle_exit_sec:
                        break
            except Exception as exc:
                append_log(state_dir, "error", "daemon_loop_error", error_type=type(exc).__name__)
            time.sleep(poll_sec)
    finally:
        try:
            if lock_path.exists() and lock_path.read_text(encoding="utf-8").strip() == str(os.getpid()):
                lock_path.unlink()
        except OSError:
            pass
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Claude Code pre-expiry idle compaction worker")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--state-dir", type=Path, default=DEFAULT_STATE_DIR)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args(argv)
    return run_daemon(args.config, args.state_dir, once=args.once)


if __name__ == "__main__":
    raise SystemExit(main())
