#!/usr/bin/env python3
"""Pure offline unit tests for Claude Code pre-expiry idle-compactor (never launches claude)."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HOOK_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOOK_DIR))

import idle_compact_hook as hook  # noqa: E402
import idle_compact_worker as worker  # noqa: E402


def write_transcript(
    path: Path,
    turns: int,
    input_tokens: int,
    mtime: float,
    tail_compact: bool = False,
    assistant_per_turn: int = 1,
) -> None:
    lines: list[str] = []
    for i in range(1, turns + 1):
        lines.append(json.dumps({"type": "user", "message": {"role": "user", "content": f"task step {i}"}}))
        for j in range(assistant_per_turn):
            lines.append(
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "role": "assistant",
                            "content": [{"type": "text", "text": f"done step {i}.{j}"}],
                            "usage": {"input_tokens": input_tokens, "output_tokens": 200},
                        },
                    }
                )
            )
    if tail_compact:
        lines.append(json.dumps({"type": "system", "subtype": "compact_boundary"}))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.utime(path, (mtime, mtime))


class ClaudeIdleCompactorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.cfg_path = self.root / "config.json"
        self.state_dir = self.root / "state"
        self.cfg_path.write_text(
            json.dumps(
                {
                    "enabled": True,
                    "idle_minutes": 30,
                    "min_turns_since_compaction": 6,
                    "min_estimated_tokens": 25000,
                    "high_token_override": 40000,
                    "cooldown_minutes": 30,
                    "small_model": "test-small-model",
                    "compact_prompt": "/compact 保留关键决策",
                }
            ),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_positive_30m_triggers_mock_runner_never_launches_real_claude(self) -> None:
        t0 = 1_700_000_000.0
        transcript = self.root / "s1.jsonl"
        write_transcript(transcript, turns=6, input_tokens=26000, mtime=t0)

        spawned: list[Path] = []
        out = hook.handle_hook(
            "stop",
            {"session_id": "sess-001", "transcript_path": str(transcript), "cwd": str(self.root)},
            config_path=self.cfg_path,
            state_dir=self.state_dir,
            now_fn=lambda: t0,
            spawn_fn=lambda w, c, s: spawned.append(w),
            env={},
        )
        self.assertEqual(out, {})
        self.assertEqual(len(spawned), 1)

        calls: list[tuple[list[str], dict[str, str]]] = []

        def fake_runner(cmd: list[str], cwd: str | None, env: dict[str, str], timeout_sec: int) -> int:
            calls.append((cmd, env))
            return 0

        self.assertEqual(
            worker.process_due_sessions(config_path=self.cfg_path, state_dir=self.state_dir, now_fn=lambda: t0 + 1799.0, runner=fake_runner),
            {},
        )
        res_due = worker.process_due_sessions(config_path=self.cfg_path, state_dir=self.state_dir, now_fn=lambda: t0 + 1800.0, runner=fake_runner)
        self.assertEqual(res_due.get("sess-001"), "compacted")
        cmd, env = calls[0]
        self.assertEqual(cmd[:3], ["claude", "--resume", "sess-001"])
        self.assertIn("--model", cmd)
        self.assertIn("test-small-model", cmd)
        self.assertEqual(env.get(hook.ANTI_RECURSION_ENV), "1")

    def test_negative_user_prompt_precompact_and_anti_recursion_guards(self) -> None:
        t0 = 1_700_000_000.0
        transcript = self.root / "s2.jsonl"
        write_transcript(transcript, turns=8, input_tokens=40000, mtime=t0)

        hook.handle_hook("stop", {"session_id": "sess-rec", "transcript_path": str(transcript)}, config_path=self.cfg_path, state_dir=self.state_dir, now_fn=lambda: t0, spawn_fn=None, env={hook.ANTI_RECURSION_ENV: "1"})
        hook.handle_hook("stop", {"session_id": "sess-rec2", "transcript_path": str(transcript), "stop_hook_active": True}, config_path=self.cfg_path, state_dir=self.state_dir, now_fn=lambda: t0, spawn_fn=None, env={})
        self.assertEqual(hook.load_queue(self.state_dir / "queue.json")["sessions"], {})

        hook.handle_hook("stop", {"session_id": "sess-cancel", "transcript_path": str(transcript)}, config_path=self.cfg_path, state_dir=self.state_dir, now_fn=lambda: t0, spawn_fn=None, env={})
        hook.handle_hook("active", {"session_id": "sess-cancel"}, config_path=self.cfg_path, state_dir=self.state_dir, now_fn=lambda: t0 + 600.0, spawn_fn=None, env={})

        hook.handle_hook("stop", {"session_id": "sess-precompact", "transcript_path": str(transcript)}, config_path=self.cfg_path, state_dir=self.state_dir, now_fn=lambda: t0, spawn_fn=None, env={})
        hook.handle_hook("compacted", {"session_id": "sess-precompact", "transcript_path": str(transcript)}, config_path=self.cfg_path, state_dir=self.state_dir, now_fn=lambda: t0 + 900.0, spawn_fn=None, env={})
        q = hook.load_queue(self.state_dir / "queue.json")["sessions"]["sess-precompact"]
        self.assertEqual(q["status"], "compacted")
        self.assertEqual(q["last_compacted_size"], transcript.stat().st_size)

        calls: list[list[str]] = []
        self.assertEqual(
            worker.process_due_sessions(config_path=self.cfg_path, state_dir=self.state_dir, now_fn=lambda: t0 + 3600.0, runner=lambda cmd, cwd, env, timeout: (calls.append(cmd), 0)[1]),
            {},
        )

    def test_boundary_thresholds_high_token_subagent_ttl_and_gc(self) -> None:
        t0 = 1_700_000_000.0
        t_short = self.root / "short.jsonl"
        t_multistep = self.root / "multistep.jsonl"
        t_lowtok = self.root / "lowtok.jsonl"
        t_already = self.root / "already.jsonl"
        t_high1 = self.root / "high1.jsonl"
        t_sub = self.root / "sub.jsonl"

        write_transcript(t_short, turns=5, input_tokens=35000, mtime=t0)
        write_transcript(t_multistep, turns=3, input_tokens=35000, mtime=t0, assistant_per_turn=5)
        write_transcript(t_lowtok, turns=6, input_tokens=24000, mtime=t0)
        write_transcript(t_already, turns=8, input_tokens=50000, mtime=t0, tail_compact=True)
        write_transcript(t_high1, turns=1, input_tokens=45000, mtime=t0, assistant_per_turn=8)
        t_sub.write_text(json.dumps({"type": "assistant", "isSidechain": True, "message": {"role": "assistant", "content": "ok", "usage": {"input_tokens": 50000}}}) + "\n", encoding="utf-8")
        os.utime(t_sub, (t0, t0))

        for sid, tp in [("s-short", t_short), ("s-multi", t_multistep), ("s-low", t_lowtok), ("s-done", t_already), ("s-high1", t_high1), ("s-sub", t_sub)]:
            hook.handle_hook("stop", {"session_id": sid, "transcript_path": str(tp)}, config_path=self.cfg_path, state_dir=self.state_dir, now_fn=lambda: t0, spawn_fn=None, env={})

        res = worker.process_due_sessions(config_path=self.cfg_path, state_dir=self.state_dir, now_fn=lambda: t0 + 2000.0, runner=lambda *a: 0)
        self.assertEqual(res["s-short"], "below_threshold")
        self.assertEqual(res["s-multi"], "below_threshold")
        self.assertEqual(res["s-low"], "below_threshold")
        self.assertEqual(res["s-done"], "already_compacted")
        self.assertEqual(res["s-high1"], "compacted")
        self.assertEqual(res["s-sub"], "skipped_subagent")

        self.assertEqual(hook.resolve_pre_expiry_minutes({"cache_ttl_minutes": 60, "pre_expiry_lead_minutes": 30}), 30.0)
        self.assertEqual(hook.resolve_pre_expiry_minutes({"cache_ttl_minutes": 30, "pre_expiry_lead_minutes": 30}), 24.0)
        q_gc = {"sessions": {"old": {"last_compacted_at": t0 - 200 * 3600.0}, "new": {"last_compacted_at": t0}}}
        hook.prune_stale_sessions(q_gc, t0, 168.0)
        self.assertNotIn("old", q_gc["sessions"])
        self.assertIn("new", q_gc["sessions"])

        with self.assertRaises(ValueError):
            worker.build_compact_command("bad;rm -rf /", {})
        with self.assertRaises(ValueError):
            hook.read_bounded_stdin(io.BytesIO(b"x" * 1024), max_bytes=128)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ClaudeIdleCompactorTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
