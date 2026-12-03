#!/usr/bin/env python3
"""Helper for the /away skill: run state, dead-man shutdown, audit timing, Stop hook.

State lives in ~/.claude/away/active.json (one run at a time per machine).
Set AWAY_DRY_RUN=1 to print shutdown commands instead of running them (tests use this).
Set AWAY_HOME to override the state folder (tests use this).

Subcommands:
  start --project P [--hours H] [--no-shutdown]   begin a run, arm the dead-man timer
  beat [--note TEXT]                              progress made: re-arm the dead-man timer
  audit-due --project P [--days N] [--commits N]  print DUE or NOT DUE with the reason
  audit-done --project P                          record that a full audit just finished
  finish [--no-shutdown]                          mark done, disarm, shut down unless told not to
  cancel                                          disarm and clear the run (you came back early)
  status                                          print the current run state
  stop-hook                                       Stop hook entry point (reads hook JSON on stdin)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

DEFAULT_HOURS = 3.0          # dead-man window: shut down this long after the last sign of progress
FINAL_DELAY_S = 60           # grace period before the final shutdown
STALE_AFTER_H = 72           # ignore a run older than this (crashed long ago)
WRAP_UP_AFTER = 3            # idle stop attempts before the hook says "wrap up now"
LET_STOP_AFTER = 5           # idle stop attempts before the hook lets the session end


def home() -> Path:
    return Path(os.environ.get("AWAY_HOME") or Path.home() / ".claude" / "away")


def state_path() -> Path:
    return home() / "active.json"


def now() -> dt.datetime:
    return dt.datetime.now().astimezone()


def load() -> dict | None:
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save(state: dict) -> None:
    state_path().parent.mkdir(parents=True, exist_ok=True)
    state_path().write_text(json.dumps(state, indent=2), encoding="utf-8")


def log(state: dict, line: str) -> None:
    """Append to the run log inside the project (.away/run-log.md)."""
    try:
        p = Path(state["project"]) / ".away" / "run-log.md"
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(f"- {now():%Y-%m-%d %H:%M} {line}\n")
    except OSError:
        pass


# ---------- shutdown ----------

def _run(cmd: list[str]) -> tuple[bool, str]:
    if os.environ.get("AWAY_DRY_RUN"):
        print("DRY RUN:", " ".join(cmd))
        return True, "dry run"
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)


def schedule_shutdown(seconds: int, reason: str) -> tuple[bool, str]:
    cancel_shutdown()
    if platform.system() == "Windows":
        return _run(["shutdown", "/s", "/t", str(int(seconds)), "/c", f"away: {reason}"[:500]])
    minutes = max(1, round(seconds / 60))
    # -n: never prompt for a password; fails cleanly if sudo needs one
    return _run(["sudo", "-n", "shutdown", "-h", f"+{minutes}"])


def cancel_shutdown() -> tuple[bool, str]:
    if platform.system() == "Windows":
        return _run(["shutdown", "/a"])  # errors harmlessly when nothing is scheduled
    if platform.system() == "Darwin":
        return _run(["sudo", "-n", "killall", "shutdown"])
    return _run(["sudo", "-n", "shutdown", "-c"])


def arm(state: dict) -> str:
    if not state.get("shutdown", True):
        return "dead-man timer off (no-shutdown run)"
    secs = int(float(state["hours"]) * 3600)
    ok, out = schedule_shutdown(secs, f"no progress for {state['hours']}h, run assumed dead")
    state["deadman_ok"] = ok
    state["deadman_at"] = (now() + dt.timedelta(seconds=secs)).isoformat(timespec="minutes")
    return (f"dead-man shutdown armed for {state['deadman_at']}" if ok
            else f"WARNING: could not arm dead-man shutdown: {out}")


# ---------- git ----------

def git(project: str, *args: str) -> str:
    try:
        r = subprocess.run(["git", "-C", project, *args], capture_output=True, text=True, timeout=30)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


# ---------- commands ----------

def cmd_start(a) -> int:
    project = str(Path(a.project).resolve())
    state = {
        "project": project,
        "started": now().isoformat(timespec="minutes"),
        "last_beat": now().isoformat(timespec="seconds"),
        "hours": a.hours,
        "shutdown": not a.no_shutdown,
        "done": False,
        "idle_stops": 0,
        "beats": 0,
    }
    msg = arm(state)
    save(state)
    log(state, f"run started (shutdown={'on' if state['shutdown'] else 'off'}); {msg}")
    print(json.dumps({"ok": True, "message": msg, "state": state}, indent=2))
    return 0


def cmd_beat(a) -> int:
    state = load()
    if not state or state.get("done"):
        print("no active run")
        return 1
    state["last_beat"] = now().isoformat(timespec="seconds")
    state["beats"] = state.get("beats", 0) + 1
    state["idle_stops"] = 0
    msg = arm(state)
    save(state)
    if a.note:
        log(state, a.note)
    print(msg)
    return 0


def audit_record(project: str) -> Path:
    return Path(project) / ".away" / "last-audit.json"


def cmd_audit_due(a) -> int:
    rec_path = audit_record(a.project)
    try:
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("DUE: no audit on record")
        return 0
    when = dt.datetime.fromisoformat(rec["date"])
    days = (now() - when).days
    commits = None
    if rec.get("commit"):
        n = git(a.project, "rev-list", "--count", f"{rec['commit']}..HEAD")
        commits = int(n) if n.isdigit() else None
    if days >= a.days:
        print(f"DUE: last audit {days} days ago (limit {a.days})")
    elif commits is not None and commits >= a.commits:
        print(f"DUE: {commits} commits since last audit (limit {a.commits})")
    else:
        extra = f", {commits} commits since" if commits is not None else ""
        print(f"NOT DUE: last audit {days} days ago{extra}")
    return 0


def cmd_audit_done(a) -> int:
    p = audit_record(a.project)
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"date": now().isoformat(timespec="minutes"), "commit": git(a.project, "rev-parse", "HEAD")}
    p.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
    print(f"recorded audit {rec['date']} @ {rec['commit'][:7] or 'no git'}")
    return 0


def cmd_finish(a) -> int:
    state = load() or {}
    state["done"] = True
    state["finished"] = now().isoformat(timespec="minutes")
    cancel_shutdown()
    want = state.get("shutdown", True) and not a.no_shutdown
    if want:
        ok, out = schedule_shutdown(FINAL_DELAY_S, "run finished, see AWAY_REPORT.md")
        msg = f"shutting down in {FINAL_DELAY_S}s" if ok else f"WARNING: shutdown failed: {out}"
    else:
        msg = "finished; leaving the PC on"
    save(state)
    if state.get("project"):
        log(state, f"run finished; {msg}")
    print(msg)
    return 0


def cmd_cancel(a) -> int:
    cancel_shutdown()
    state = load()
    if state:
        state["done"] = True
        state["cancelled"] = now().isoformat(timespec="minutes")
        save(state)
        log(state, "run cancelled by user")
    print("cancelled: dead-man shutdown disarmed")
    return 0


def cmd_status(a) -> int:
    print(json.dumps(load() or {"active": False}, indent=2))
    return 0


def progress_fingerprint(state: dict) -> str:
    project = state.get("project", "")
    try:
        log_mtime = (Path(project) / ".away" / "run-log.md").stat().st_mtime
    except OSError:
        log_mtime = 0
    return f"{git(project, 'rev-parse', 'HEAD')}|{log_mtime}|{state.get('last_beat')}"


def stop_decision(state: dict | None, hook: dict) -> dict | None:
    """Return a block decision, or None to let the session stop."""
    if not state or state.get("done"):
        return None
    try:
        started = dt.datetime.fromisoformat(state["started"])
        if now() - started > dt.timedelta(hours=STALE_AFTER_H):
            return None
    except (KeyError, ValueError):
        return None
    if hook.get("background_tasks") or hook.get("session_crons"):
        return None  # something in flight will wake the session again
    # Progress since the last stop attempt (new commit, log line, or beat) resets the idle count
    # and re-arms the dead-man timer, even if Claude forgot to run `beat`.
    fp = progress_fingerprint(state)
    if fp != state.get("stop_fp"):
        idle = 1
        if state.get("stop_fp") is not None:
            arm(state)
    else:
        idle = state.get("idle_stops", 0) + 1
    state["stop_fp"] = fp
    state["idle_stops"] = idle
    save(state)
    if idle >= LET_STOP_AFTER:
        log(state, f"stop allowed after {idle} idle stop attempts; dead-man timer will shut down")
        return None
    if idle >= WRAP_UP_AFTER:
        reason = ("/away run: you have tried to stop several times without progress. Do the wrap-up "
                  "now (SKILL.md section 'Wrap-up'): verify, commit, write AWAY_REPORT.md, update "
                  "the memory handoff, push the branch, then run `away.py finish`.")
    else:
        reason = ("/away run is still active and nobody is at the keyboard. Do not stop or ask "
                  "questions. Re-read .away/run-log.md and the plan, pick the next unfinished item, "
                  "and continue. Park anything that needs the user in DECISIONS_NEEDED.md. Run "
                  "`away.py beat` after each finished item. When all work is done, do the wrap-up "
                  "and run `away.py finish`.")
    return {"decision": "block", "reason": reason}


def cmd_stop_hook(a) -> int:
    try:
        hook = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        hook = {}
    decision = stop_decision(load(), hook)
    if decision:
        print(json.dumps(decision))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="away.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start"); s.add_argument("--project", required=True)
    s.add_argument("--hours", type=float, default=DEFAULT_HOURS); s.add_argument("--no-shutdown", action="store_true")
    s = sub.add_parser("beat"); s.add_argument("--note", default="")
    s = sub.add_parser("audit-due"); s.add_argument("--project", required=True)
    s.add_argument("--days", type=int, default=14); s.add_argument("--commits", type=int, default=30)
    s = sub.add_parser("audit-done"); s.add_argument("--project", required=True)
    s = sub.add_parser("finish"); s.add_argument("--no-shutdown", action="store_true")
    sub.add_parser("cancel"); sub.add_parser("status"); sub.add_parser("stop-hook")
    a = p.parse_args(argv)
    return {
        "start": cmd_start, "beat": cmd_beat, "audit-due": cmd_audit_due, "audit-done": cmd_audit_done,
        "finish": cmd_finish, "cancel": cmd_cancel, "status": cmd_status, "stop-hook": cmd_stop_hook,
    }[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
