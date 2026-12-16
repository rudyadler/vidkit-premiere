"""Background jobs with a reliable done signal: renders, batches, anything long.

`vid bg <name> -- <command...>` starts it detached with its output in a log; `vid jobs` lists them;
`vid wait <name>` blocks until it ends and prints its exit code and the log's tail; `vid stop <name>` ends it. Jobs survive the
session that started them, so a resumed or fresh session can pick them up."""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import time
from pathlib import Path

from .core import die


def root() -> Path:
    d = Path.cwd() / ".vid" / "jobs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def start(name: str, cmd: list[str]) -> dict:
    d = root()
    meta = d / f"{name}.json"
    if meta.exists():
        m = json.loads(meta.read_text())
        if _alive(m["pid"]) and not (d / f"{name}.exit").exists():
            die(f"job {name} is already running (pid {m['pid']}); `vid wait {name}`")
    for ext in (".log", ".exit"):
        (d / f"{name}{ext}").unlink(missing_ok=True)
    log, ex = d / f"{name}.log", d / f"{name}.exit"
    line = f"{shlex.join(cmd)} > {shlex.quote(str(log))} 2>&1; echo $? > {shlex.quote(str(ex))}"
    p = subprocess.Popen(["/bin/bash", "-c", line], start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=Path.cwd())
    m = {"name": name, "pid": p.pid, "cmd": cmd, "cwd": str(Path.cwd()), "started": time.time(), "log": str(log)}
    meta.write_text(json.dumps(m))
    return {"started": name, "pid": p.pid, "log": str(log), "wait": f"vid wait {name}"}


def status(name: str) -> dict:
    d = root()
    mf = d / f"{name}.json"
    if not mf.exists():
        die(f"no job named {name} in {d}")
    m = json.loads(mf.read_text())
    ex = d / f"{name}.exit"
    if ex.exists():
        code = int(ex.read_text().strip() or -1)
        state = "done" if code == 0 else "failed"
        ended = ex.stat().st_mtime
    else:
        code, ended = None, None
        state = "running" if _alive(m["pid"]) else "lost"
    log = Path(m["log"])
    tail = log.read_text(errors="replace").splitlines()[-8:] if log.exists() else []
    el = (ended or time.time()) - m["started"]
    return {"name": name, "state": state, "exit": code, "elapsed_min": round(el / 60, 1), "cmd": " ".join(m["cmd"])[:200],
            "log": m["log"], "tail": tail}


def stop(name: str) -> dict:
    """Ends a job and everything it started (its own process group), and nothing else. Stopping by name beats
    pkill on a command line: two projects rendering `edit.json` look identical to pkill (family-film run lib-06)."""
    import signal
    s = status(name)
    if s["state"] != "running":
        return {"name": name, "state": s["state"], "stopped": False}
    pid = json.loads((root() / f"{name}.json").read_text())["pid"]
    try:
        os.killpg(pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    (root() / f"{name}.exit").write_text("143")
    return {"name": name, "state": "stopped", "stopped": True}


def listing() -> list[dict]:
    return [{k: v for k, v in status(p.stem).items() if k != "tail"} for p in sorted(root().glob("*.json"))]


def wait(name: str, timeout: float | None = None, poll: float = 5) -> dict:
    """Blocks until the job ends. With a timeout it returns state 'running' so the caller can keep working."""
    t0 = time.time()
    while True:
        s = status(name)
        if s["state"] != "running":
            return s
        if timeout and time.time() - t0 > timeout:
            return s
        time.sleep(poll)
