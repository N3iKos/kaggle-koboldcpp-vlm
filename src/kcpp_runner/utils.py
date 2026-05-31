from __future__ import annotations
import json, os, subprocess, time
from pathlib import Path
from typing import Any
STATE_PATH = Path('/kaggle/working/kcpp_state.json')

def read_state() -> dict[str, Any]:
    if STATE_PATH.exists():
        try: return json.loads(STATE_PATH.read_text(encoding='utf-8'))
        except Exception: return {}
    return {}

def write_state(**updates: Any) -> dict[str, Any]:
    state = read_state()
    for k, v in updates.items(): state[k] = str(v) if isinstance(v, Path) else v
    STATE_PATH.write_text(json.dumps(state, indent=2, sort_keys=True), encoding='utf-8')
    return state

def tail(path: str | Path, n: int = 100) -> str:
    p = Path(path)
    if not p.exists(): return ''
    return '\n'.join(p.read_text(errors='replace', encoding='utf-8').splitlines()[-n:])

def chmod_exec(path: str | Path) -> None:
    p = Path(path); p.chmod(p.stat().st_mode | 0o111)

def kill_pidfile(pidfile: str | Path, wait_s: float = 2.0) -> None:
    p = Path(pidfile)
    if not p.exists(): return
    try:
        pid = int(p.read_text().strip())
        subprocess.run(['bash','-lc',f'kill {pid} 2>/dev/null || true'], check=False)
        time.sleep(wait_s)
    except Exception: pass
    p.unlink(missing_ok=True)

def safe_secret_preview(value: str) -> str:
    value = (value or '').strip()
    return f'{value[:6]}...{value[-4:]} len={len(value)}' if len(value) > 12 else f'<too-short len={len(value)}>'

def get_secret_or_env(name: str) -> str:
    value = os.environ.get(name, '').strip()
    if value: return value
    try:
        from kaggle_secrets import UserSecretsClient
        return UserSecretsClient().get_secret(name).strip()
    except Exception as exc:
        raise RuntimeError(f"Secret/env {name!r} tidak ditemukan. Kalau di Kaggle, pastikan secret sudah dicentang/attached.") from exc
