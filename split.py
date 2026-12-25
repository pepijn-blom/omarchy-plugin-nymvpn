#!/usr/bin/env python3
"""Exclude processes by canonical executable path from the NymVPN tunnel on Linux.

Linux nym-vpnd only accepts PIDs. This helper scans /proc, matches each
process's resolved executable path against saved absolute-path rules (bare
process names are rejected), and calls nym-vpnc split-tunnel add-process /
remove-process.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

NAME_MAX = 128
PATH_MAX = 4096
SKIP_NAMES = frozenset({"nym-vpnd", "nym-vpnc", "nym-exclude"})
SKIP_APP_BASENAMES = frozenset({
    "nym-vpn-app",
    "nym-vpnc",
    "nym-vpnd",
    "nym-exclude",
    "omarchy-launch-webapp",
    "omarchy-launch-browser",
    "omarchy-agent",
    "xdg-open",
})
LAUNCHER_WRAPPERS = frozenset({
    "env",
    "with-secrets",
    "uwsm",
    "gamemoderun",
    "mangohud",
    "prime-run",
    "dbus-launch",
    "nohup",
    "nice",
    "ionice",
})
EXEC_LINE_RE = re.compile(r'^\s*exec\s+(?:"([^"]+)"|\'([^\']+)\'|([^\s"\';|&]+))')
HERE_CALL_RE = re.compile(r'^\s*"?\$\{?(?:HERE|DIR|APPDIR)\}?(?:/([^"\s]+))"?')
DESKTOP_FIELD_RE = re.compile(r"%[fFuUdDnNickvm]")
SHARED_RUNTIME_NAMES = frozenset({
    "sh",
    "bash",
    "zsh",
    "dash",
    "ash",
    "fish",
    "ksh",
    "csh",
    "tcsh",
    "env",
    "setsid",
    "nohup",
    "nice",
    "ionice",
    "timeout",
    "stdbuf",
    "chrt",
    "taskset",
    "dbus-launch",
    "dbus-run-session",
    "uwsm",
    "gamemoderun",
    "mangohud",
    "prime-run",
    "xdg-open",
    "gio",
    "gtk-launch",
    "systemd-run",
    "flatpak",
    "bwrap",
    "firejail",
    "snap",
    "with-secrets",
    "python",
    "python2",
    "python3",
    "node",
    "nodejs",
    "deno",
    "bun",
    "electron",
    "nw",
    "java",
    "javaw",
    "ruby",
    "perl",
    "php",
    "lua",
    "luajit",
    "dotnet",
    "mono",
    "guile",
    "gjs",
    "cjs",
    "wish",
    "tclsh",
    "rscript",
    "awk",
    "gawk",
    "sed",
    "quickshell",
    "qs",
    "qml",
    "qmlscene",
    "wine",
    "wine64",
    "wineserver",
    "proton",
    "box64",
    "box86",
})
SHARED_RUNTIME_PREFIX_RE = re.compile(
    r"^(?:python[0-9.]*|electron[0-9]*|ruby[0-9.]*|perl[0-9.]*|php[0-9.]*"
    r"|lua[0-9.]*|qemu-[a-z0-9_.-]+|appimaged.*|omarchy-.*)$"
)
GENERIC_BINDIRS = frozenset({
    "/usr/bin",
    "/bin",
    "/usr/sbin",
    "/sbin",
    "/usr/local/bin",
    "/usr/local/sbin",
})
SKIP_WRAPPER_NAMES = frozenset({
    "netbird",
    "tailscaled",
    "systemd",
    "nym-vpnd",
    "nym-vpnc",
    "nym-exclude",
    "sudo",
    "su",
    "pkexec",
    "doas",
    "passwd",
    "chsh",
    "newgrp",
    "gpasswd",
})
VPNC_TIMEOUT_SEC = 20
WRAPPER_MARKER = "# omarchy-nymvpn-bypass"
DEFAULT_BINDIRS = ("/usr/bin", "/usr/sbin", "/bin")
NYM_EXCLUDE_PATH = Path("/usr/bin/nym-exclude")


def normalize_name(value: Any) -> str:
    text = str(value or "").strip()
    if not text or "\x00" in text or "\\" in text:
        return ""
    if text.startswith("/"):
        if text == "/" or len(text) > PATH_MAX:
            return ""
        path = Path(text)
        if ".." in path.parts:
            return ""
        return str(path)
    text = text.lower()
    if not text or len(text) > NAME_MAX:
        return ""
    if "/" in text:
        return ""
    return text


def normalize_names(values: Any) -> list[str]:
    seen: set[str] = set()
    rows: list[str] = []
    for value in values or []:
        name = normalize_name(value)
        if not name or name in seen:
            continue
        seen.add(name)
        rows.append(name)
    return rows


def normalize_rule(value: Any) -> str:
    norm = normalize_name(value)
    if not norm or not norm.startswith("/"):
        return ""
    if is_skipped_name(Path(norm).name):
        return ""
    return norm


def normalize_rules(values: Any) -> list[str]:
    seen: set[str] = set()
    rows: list[str] = []
    for value in values or []:
        rule = normalize_rule(value)
        if not rule or rule in seen:
            continue
        seen.add(rule)
        rows.append(rule)
    return rows


def is_kernel_thread(comm: str) -> bool:
    text = str(comm or "").strip()
    return text.startswith("[") and text.endswith("]")


def is_skipped_name(value: str) -> bool:
    return normalize_name(value) in SKIP_NAMES


def _is_shared_runtime(path: Path) -> bool:
    name = path.name.lower()
    if not name:
        return True
    if name in SHARED_RUNTIME_NAMES:
        return True
    return bool(SHARED_RUNTIME_PREFIX_RE.match(name))


def process_matches(needle: str, comm: str, exe: str) -> bool:
    name = normalize_rule(needle)
    if not name:
        return False
    exe_s = str(exe or "").strip()
    if not exe_s:
        return False
    exe_clean = exe_s[:-10] if exe_s.endswith(" (deleted)") else exe_s
    if exe_s == name or exe_clean == name:
        return True
    try:
        return Path(exe_clean).resolve() == Path(name).resolve()
    except OSError:
        return False


def _is_trusted_small_script(path: Path) -> bool:
    try:
        info = path.stat()
    except OSError:
        return False
    if not stat.S_ISREG(info.st_mode) or info.st_size <= 2 or info.st_size > 8192:
        return False
    if info.st_uid != 0 or (info.st_mode & 0o022):
        return False
    try:
        with path.open("rb") as fh:
            return fh.read(2) == b"#!"
    except OSError:
        return False


def _is_acceptable_resolved_target(source_path: Path, resolved_path: Path) -> bool:
    if _is_shared_runtime(resolved_path) or is_skipped_name(resolved_path.name):
        return False
    if not resolved_path.is_file():
        return False
    if str(resolved_path.parent) in GENERIC_BINDIRS:
        return resolved_path.name.lower() == source_path.name.lower()
    return True


def _resolve_script_exec_paths(binary_path: Path, max_depth: int = 3) -> list[str]:
    """Follow symlinks and root-owned shell wrappers to canonical executable paths.

    Never returns bare basenames or shared interpreters/runtimes so excluding one
    app cannot bypass unrelated apps that share a basename or runtime.
    """
    paths: list[str] = []
    seen_paths: set[str] = set()

    try:
        direct_res = binary_path.resolve()
    except OSError:
        direct_res = binary_path
    if direct_res != binary_path and not _is_trusted_small_script(direct_res):
        if _is_acceptable_resolved_target(binary_path, direct_res):
            res_str = str(direct_res)
            if res_str not in paths:
                paths.append(res_str)

    cur = binary_path
    for _ in range(max_depth):
        cur_s = str(cur)
        if cur_s in seen_paths or not _is_trusted_small_script(cur):
            break
        seen_paths.add(cur_s)
        try:
            cur_dir = cur.resolve().parent
        except OSError:
            cur_dir = cur.parent
        try:
            text = cur.read_text(encoding="utf-8", errors="replace")
        except OSError:
            break
        next_target: Path | None = None
        for line in text.splitlines():
            cand: Path | None = None
            m = EXEC_LINE_RE.match(line)
            if m:
                target_str = m.group(1) or m.group(2) or m.group(3) or ""
                if not target_str or not target_str.startswith("/"):
                    continue
                cand = Path(target_str)
            else:
                hm = HERE_CALL_RE.match(line)
                if hm:
                    rel = hm.group(1).strip()
                    if rel and "/" not in rel and rel != "..":
                        maybe = cur_dir / rel
                        if maybe.exists():
                            cand = maybe
            if cand is None:
                continue
            try:
                resolved = cand.resolve()
            except OSError:
                continue
            if _is_shared_runtime(resolved) or is_skipped_name(resolved.name):
                continue
            if _is_trusted_small_script(resolved):
                next_target = resolved
                continue
            if _is_acceptable_resolved_target(binary_path, resolved):
                res_str = str(resolved)
                if res_str not in paths:
                    paths.append(res_str)
                next_target = resolved
        if next_target is None:
            break
        cur = next_target
    return paths


def _rule_needles(rule: str) -> list[str]:
    norm = normalize_rule(rule)
    if not norm:
        return []
    needles = [norm]
    for target_path in _resolve_script_exec_paths(Path(norm)):
        if target_path not in needles:
            needles.append(target_path)
    return needles


def _proc_matches(proc: dict[str, Any], name: str) -> bool:
    comm = str(proc.get("comm") or "")
    exe = str(proc.get("exe") or "")
    for needle in _rule_needles(name):
        if process_matches(needle, comm, exe):
            return True
    return False


def _read_comm(proc_dir: Path) -> str:
    try:
        return (proc_dir / "comm").read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def _read_root_cmdline_exe(proc_dir: Path, comm: str) -> str:
    """Resolve canonical exe from cmdline[0] for root-owned processes whose /proc/<pid>/exe is unreadable."""
    comm_l = str(comm or "").strip().lower()
    if not comm_l:
        return ""
    try:
        if proc_dir.stat().st_uid != 0:
            return ""
        raw = (proc_dir / "cmdline").read_bytes()
    except OSError:
        return ""
    if not raw:
        return ""
    argv0 = raw.split(b"\x00", 1)[0].decode("utf-8", errors="replace").strip()
    norm = normalize_name(argv0)
    if not norm or not norm.startswith("/"):
        return ""
    cand = Path(norm)
    try:
        resolved = cand.resolve()
        info = resolved.stat()
    except OSError:
        return ""
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or (info.st_mode & 0o022):
        return ""
    if comm_l not in {cand.name[:15].lower(), resolved.name[:15].lower()}:
        return ""
    return str(resolved)


def _read_exe(proc_dir: Path, comm: str = "") -> str:
    try:
        return str((proc_dir / "exe").readlink())
    except PermissionError:
        return _read_root_cmdline_exe(proc_dir, comm)
    except OSError:
        return ""


def scan_proc(proc_root: str | Path | None = None) -> list[dict[str, Any]]:
    root = Path(proc_root or "/proc")
    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    try:
        entries = list(root.iterdir())
    except OSError:
        return []
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            pid = int(entry.name)
        except ValueError:
            continue
        comm = _read_comm(entry)
        if not comm or is_kernel_thread(comm) or is_skipped_name(comm):
            continue
        exe = _read_exe(entry, comm)
        exe_base = Path(exe).name if exe else ""
        if is_skipped_name(exe_base):
            continue
        name = normalize_name(exe_base) or normalize_name(comm)
        if not name:
            continue
        key = (name, exe)
        row = grouped.get(key)
        if row is None:
            row = {"name": name, "pids": [], "exe": exe, "comm": comm}
            grouped[key] = row
        row["pids"].append(pid)
    rows = []
    for key in sorted(grouped):
        row = grouped[key]
        row["pids"] = sorted(set(int(pid) for pid in row["pids"]))
        rows.append(row)
    return rows


def parse_split_get(raw: str) -> dict[str, Any]:
    text = str(raw or "").lower()
    if "not supported" in text:
        return {"supported": False}
    if "supported" in text:
        return {"supported": True}
    return {"supported": False}


def parse_excluded_processes(raw: str) -> list[int]:
    pids: list[int] = []
    for line in str(raw or "").splitlines():
        stripped = line.strip().lower()
        if stripped.startswith("- pid:") or stripped.startswith("pid:"):
            token = stripped.split(":", 1)[-1].strip().split()[0] if ":" in stripped else ""
            try:
                pid = int(token)
            except ValueError:
                continue
            if pid > 0:
                pids.append(pid)
    return pids


def wanted_pids(processes: list[dict[str, Any]], names: list[str]) -> set[int]:
    wanted: set[int] = set()
    needles = normalize_rules(names)
    for proc in processes or []:
        for name in needles:
            if _proc_matches(proc, name):
                wanted.update(int(pid) for pid in proc.get("pids") or [])
                break
    return wanted


def sync_delta(
    processes: list[dict[str, Any]],
    names: list[str],
    excluded: list[int],
    managed: set[int] | list[int] | None = None,
) -> tuple[list[int], list[int]]:
    wanted = wanted_pids(processes, names)
    excluded_set = {int(pid) for pid in excluded or []}
    add = sorted(wanted - excluded_set)
    if managed is None:
        remove = sorted(excluded_set - wanted)
    else:
        managed_set = {int(pid) for pid in managed}
        remove = sorted((excluded_set & managed_set) - wanted)
    return add, remove


def attached_for(processes: list[dict[str, Any]], names: list[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for name in normalize_rules(names):
        pids: list[int] = []
        for proc in processes or []:
            if _proc_matches(proc, name):
                pids.extend(int(pid) for pid in proc.get("pids") or [])
        if pids:
            rows.append({"name": name, "pids": sorted(set(pids))})
    return rows


def public_process(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": str(row.get("name") or ""),
        "pids": [int(pid) for pid in (row.get("pids") or [])],
        "exe": str(row.get("exe") or ""),
    }


def run_vpnc(args: list[str], timeout: int = VPNC_TIMEOUT_SEC) -> tuple[int, str, str]:
    binary = shutil.which("nym-vpnc")
    if not binary:
        return 127, "", "nym-vpnc not found"
    try:
        completed = subprocess.run(
            [binary, *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return 124, "", "nym-vpnc timed out"
    except OSError as exc:
        return 1, "", str(exc)
    return completed.returncode, completed.stdout, completed.stderr


def _combined(stdout: str, stderr: str) -> str:
    return (stdout or "") + ("\n" + stderr if stderr else "")


def default_wrapper_dir() -> Path:
    override = os.environ.get("OMARCHY_NYMVPN_WRAPPER_DIR")
    if override:
        return Path(override)
    return Path.home() / ".local" / "bin"


def wrapper_name(value: str) -> str:
    name = normalize_name(value)
    if not name or is_skipped_name(name) or name in SKIP_WRAPPER_NAMES or Path(name).name in SKIP_WRAPPER_NAMES:
        return ""
    return Path(name).name


def _trusted_roots(bindir: str | Path | None) -> list[Path]:
    if bindir:
        return [Path(bindir)]
    return [Path(item) for item in DEFAULT_BINDIRS]


def _resolved_direct_child(path: Path, roots: list[Path]) -> Path | None:
    try:
        resolved = path.resolve()
    except OSError:
        return None
    for root in roots:
        try:
            root_resolved = root.resolve()
        except OSError:
            continue
        if resolved.parent == root_resolved and resolved.is_file():
            return resolved
    return None


def real_binary(name: str, bindir: str | Path | None = None) -> str:
    needle = normalize_name(name)
    if not needle or is_skipped_name(needle):
        return ""
    base = Path(needle).name
    if not base or base in SKIP_WRAPPER_NAMES or is_skipped_name(base):
        return ""
    roots = _trusted_roots(bindir)
    if needle.startswith("/"):
        path = Path(needle)
        if not path.is_file() or not os.access(path, os.X_OK):
            return ""
        resolved = _resolved_direct_child(path, roots)
        if resolved is None or resolved.name != base:
            return ""
        return str(resolved)
    for root in roots:
        candidate = root / needle
        if not candidate.is_file() or not os.access(candidate, os.X_OK):
            continue
        resolved = _resolved_direct_child(candidate, roots)
        if resolved is None or resolved.name != needle:
            continue
        return str(resolved)
    return ""


def wrapper_script(real: str, exclude_bin: str) -> str:
    return (
        "#!/bin/sh\n"
        f"{WRAPPER_MARKER}\n"
        f"exec {shlex.quote(exclude_bin)} {shlex.quote(real)} \"$@\"\n"
    )


def is_our_wrapper(path: Path) -> bool:
    try:
        if path.stat().st_size > 4096:
            return False
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return WRAPPER_MARKER in text.splitlines()[:4]


def default_state_path() -> Path:
    override = os.environ.get("OMARCHY_NYMVPN_CACHE")
    if override:
        return Path(override) / "split-managed.json"
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base else Path.home() / ".cache"
    return root / "omarchy-nymvpn" / "split-managed.json"


def _read_proc_starttime(proc_dir: Path) -> str:
    try:
        text = (proc_dir / "stat").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    rparen = text.rfind(")")
    if rparen < 0:
        return ""
    rest = text[rparen + 1 :].split()
    if len(rest) > 19 and rest[19].isdigit():
        return rest[19]
    return ""


def _load_managed_state(state_path: Path) -> tuple[dict[int, str], bool]:
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}, False
    if not isinstance(raw, dict):
        return {}, False
    pids_obj = raw.get("pids")
    out: dict[int, str] = {}
    if isinstance(pids_obj, dict):
        for k, v in pids_obj.items():
            try:
                pid = int(k)
            except (ValueError, TypeError):
                continue
            if pid <= 0:
                continue
            st = str(v or "").strip()
            out[pid] = st if st.isdigit() else ""
    elif isinstance(pids_obj, list):
        for item in pids_obj:
            try:
                pid = int(item)
            except (ValueError, TypeError):
                continue
            if pid > 0:
                out[pid] = ""
    return out, bool(raw.get("legacyPending") is True)


def _load_managed_pids(state_path: Path) -> dict[int, str]:
    managed, _legacy_pending = _load_managed_state(state_path)
    return managed


def _save_managed_pids(
    state_path: Path,
    managed: dict[int, str],
    *,
    legacy_pending: bool = False,
) -> None:
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        return
    tmp = state_path.with_name(state_path.name + ".tmp")
    fd = _open_exclusive(tmp, mode=0o600)
    if fd is None:
        return
    data: dict[str, Any] = {"pids": {str(pid): st for pid, st in sorted(managed.items())}}
    if legacy_pending:
        data["legacyPending"] = True
    payload = json.dumps(data).encode("utf-8")
    try:
        os.write(fd, payload)
    except OSError:
        return
    finally:
        os.close(fd)
    try:
        tmp.chmod(0o600)
        os.replace(tmp, state_path)
    except OSError:
        return


def _active_managed_set(managed: dict[int, str], excluded_set: set[int], proc_root: Path) -> set[int]:
    active: set[int] = set()
    for pid, saved_start in managed.items():
        if pid not in excluded_set:
            continue
        if saved_start:
            live_start = _read_proc_starttime(proc_root / str(pid))
            if live_start and live_start != saved_start:
                continue
        active.add(pid)
    return active


def _open_exclusive(tmp: Path, mode: int = 0o755) -> int | None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    for _ in range(2):
        try:
            return os.open(tmp, flags, mode)
        except OSError:
            try:
                if tmp.is_symlink() or (tmp.exists() and not tmp.is_dir()):
                    tmp.unlink()
                    continue
            except OSError:
                return None
            return None
    return None


def _write_wrapper(dest: Path, real: str, exclude_bin: str) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    fd = _open_exclusive(tmp)
    if fd is None:
        return False
    try:
        os.write(fd, wrapper_script(real, exclude_bin).encode("utf-8"))
    except OSError:
        return False
    finally:
        os.close(fd)
    try:
        tmp.chmod(0o755)
        os.replace(tmp, dest)
    except OSError:
        return False
    return True


def trusted_nym_exclude() -> str:
    try:
        real = NYM_EXCLUDE_PATH.resolve()
        info = real.stat()
    except OSError:
        return ""
    if real.as_posix() != "/usr/bin/nym-exclude":
        return ""
    if not stat.S_ISREG(info.st_mode):
        return ""
    if info.st_uid != 0:
        return ""
    if not (info.st_mode & stat.S_ISUID):
        return ""
    if info.st_mode & 0o022:
        return ""
    return str(real)


def sync_wrappers(
    names: list[str],
    *,
    wrapper_dir: str | Path | None = None,
    bindir: str | Path | None = None,
    exclude_bin: str | Path | None = None,
) -> list[str]:
    dest_root = Path(wrapper_dir) if wrapper_dir else default_wrapper_dir()
    exclude = str(exclude_bin) if exclude_bin else trusted_nym_exclude()
    wanted: dict[str, str] = {}
    if exclude:
        for name in normalize_rules(names):
            dest_name = wrapper_name(name)
            real = real_binary(name, bindir=bindir)
            if not dest_name or not real or Path(real).name != dest_name:
                continue
            wanted[dest_name] = real
    installed: list[str] = []
    if exclude:
        for dest_name, real in wanted.items():
            dest = dest_root / dest_name
            if dest.exists() and not is_our_wrapper(dest):
                continue
            if not _write_wrapper(dest, real, exclude):
                continue
            installed.append(dest_name)
    if dest_root.is_dir():
        for entry in dest_root.iterdir():
            if not entry.is_file() or entry.name in wanted:
                continue
            if is_our_wrapper(entry):
                try:
                    entry.unlink()
                except OSError:
                    continue
    return installed


def legacy_pids(processes: list[dict[str, Any]], legacy_names: list[str] | None) -> set[int]:
    legacy = {
        name
        for name in normalize_names(legacy_names)
        if not name.startswith("/") and not is_skipped_name(name)
    }
    if not legacy:
        return set()
    matched: set[int] = set()
    for proc in processes or []:
        comm = str(proc.get("comm") or "").strip()
        exe = str(proc.get("exe") or "").strip()
        exe_clean = exe[:-10] if exe.endswith(" (deleted)") else exe
        candidates = {
            normalize_name(comm),
            normalize_name(Path(exe).name) if exe else "",
            normalize_name(Path(exe_clean).name) if exe_clean else "",
        }
        candidates.discard("")
        if candidates & legacy:
            matched.update(int(pid) for pid in proc.get("pids") or [])
    return matched


def unmanaged_excluded_rows(
    processes: list[dict[str, Any]],
    excluded_pids: set[int],
    wanted: set[int],
) -> list[dict[str, Any]]:
    by_pid: dict[int, dict[str, Any]] = {}
    for proc in processes or []:
        name = str(proc.get("name") or "")
        exe = str(proc.get("exe") or "")
        for pid in proc.get("pids") or []:
            by_pid[int(pid)] = {"name": name, "exe": exe}
    rows: list[dict[str, Any]] = []
    for pid in sorted(excluded_pids - wanted):
        info = by_pid.get(pid) or {"name": "", "exe": ""}
        rows.append({"pid": pid, "name": info["name"], "exe": info["exe"]})
    return rows


def sync_excludes(
    names: list[str],
    proc_root: str | Path | None = None,
    state_path: str | Path | None = None,
    legacy_names: list[str] | None = None,
) -> dict[str, Any]:
    clean = normalize_rules(names)
    legacy = [
        name
        for name in normalize_names(legacy_names)
        if not name.startswith("/") and not is_skipped_name(name)
    ]
    code, out, err = run_vpnc(["split-tunnel", "get"])
    combined = _combined(out, err)
    if code == 127:
        return {
            "ok": False,
            "supported": False,
            "names": clean,
            "attached": [],
            "unmanagedExcluded": [],
            "legacyStateDetected": False,
            "legacyRemoved": [],
            "error": "nym-vpnc not found",
        }
    if "not supported" in combined.lower():
        return {
            "ok": True,
            "supported": False,
            "names": clean,
            "attached": [],
            "unmanagedExcluded": [],
            "legacyStateDetected": False,
            "legacyRemoved": [],
        }
    if code != 0:
        return {
            "ok": False,
            "supported": True,
            "names": clean,
            "attached": [],
            "unmanagedExcluded": [],
            "legacyStateDetected": False,
            "legacyRemoved": [],
            "error": "Could not query split-tunnel",
        }
    root = Path(proc_root or "/proc")
    s_path = Path(state_path) if state_path else default_state_path()
    had_state_file = s_path.exists()
    processes = scan_proc(proc_root)
    ex_code, ex_out, ex_err = run_vpnc(["split-tunnel", "excluded-processes"])
    if ex_code != 0:
        return {
            "ok": False,
            "supported": True,
            "names": clean,
            "attached": attached_for(processes, clean),
            "unmanagedExcluded": [],
            "legacyStateDetected": False,
            "legacyRemoved": [],
            "wrappers": sync_wrappers(clean),
            "error": "Could not query excluded processes",
        }
    excluded = parse_excluded_processes(_combined(ex_out, ex_err))
    excluded_set = {int(pid) for pid in excluded}
    managed_map, prev_legacy_pending = _load_managed_state(s_path)
    active_managed = _active_managed_set(managed_map, excluded_set, root)
    wanted = wanted_pids(processes, clean)
    legacy_remove = (excluded_set & legacy_pids(processes, legacy)) - wanted if legacy else set()
    add, remove = sync_delta(processes, clean, excluded, managed=active_managed | legacy_remove)
    errors: list[str] = []
    added_ok: set[int] = set()
    removed_ok: set[int] = set()
    for pid in add:
        code, _out, err = run_vpnc(["split-tunnel", "add-process", str(pid)])
        if code == 0:
            added_ok.add(pid)
        else:
            errors.append(f"add-process {pid}: {(err or '').strip() or 'failed'}")
    for pid in remove:
        code, _out, err = run_vpnc(["split-tunnel", "remove-process", str(pid)])
        if code == 0:
            removed_ok.add(pid)
        else:
            errors.append(f"remove-process {pid}: {(err or '').strip() or 'failed'}")
    next_pids = (wanted & (excluded_set | added_ok)) | ((active_managed - removed_ok) & excluded_set)
    next_managed = {
        pid: (managed_map.get(pid) or _read_proc_starttime(root / str(pid)))
        for pid in sorted(next_pids)
    }
    remaining_excluded = (excluded_set - removed_ok) | added_ok
    unmanaged = unmanaged_excluded_rows(processes, remaining_excluded, wanted)
    legacy_pending = (not had_state_file or prev_legacy_pending or bool(legacy)) and bool(unmanaged)
    _save_managed_pids(s_path, next_managed, legacy_pending=legacy_pending)
    payload: dict[str, Any] = {
        "ok": not errors,
        "supported": True,
        "names": clean,
        "attached": attached_for(processes, clean),
        "unmanagedExcluded": unmanaged,
        "legacyStateDetected": legacy_pending,
        "legacyRemoved": sorted(legacy_remove & removed_ok),
        "wrappers": sync_wrappers(clean),
    }
    if errors:
        payload["error"] = "; ".join(errors)
    return payload


def _unwrap_exec_tokens(exec_value: str) -> list[str]:
    cleaned = DESKTOP_FIELD_RE.sub("", str(exec_value or "")).strip()
    if not cleaned:
        return []
    try:
        tokens = shlex.split(cleaned)
    except ValueError:
        tokens = cleaned.split()
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        base = Path(tok).name.lower()
        if base == "env":
            idx += 1
            while idx < len(tokens) and (tokens[idx].startswith("-") or "=" in tokens[idx]):
                idx += 1
            continue
        if base == "uwsm":
            idx += 1
            while idx < len(tokens) and tokens[idx] in {"app", "--", "-s", "-t"}:
                idx += 1
            continue
        if base in LAUNCHER_WRAPPERS:
            idx += 1
            while idx < len(tokens) and tokens[idx].startswith("-"):
                idx += 1
            continue
        if base.startswith("appimaged") and idx + 2 < len(tokens) and tokens[idx + 1] == "wrap":
            return tokens[idx + 2 :]
        break
    return tokens[idx:]


def _parse_desktop_file(path: Path) -> dict[str, Any] | None:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    in_main = False
    fields: dict[str, str] = {}
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("["):
            if in_main:
                break
            in_main = s == "[Desktop Entry]"
            continue
        if not in_main or "=" not in s:
            continue
        key, val = s.split("=", 1)
        key = key.strip()
        if key not in fields:
            fields[key] = val.strip()

    if fields.get("Type", "Application") != "Application":
        return None
    if fields.get("NoDisplay", "").lower() == "true":
        return None
    if fields.get("Hidden", "").lower() == "true":
        return None
    if fields.get("Terminal", "").lower() == "true":
        return None

    name = fields.get("Name", "").strip()
    exec_raw = fields.get("Exec", "").strip()
    if not name or not exec_raw:
        return None

    tokens = _unwrap_exec_tokens(exec_raw)
    if not tokens:
        return None
    cmd = tokens[0]
    cmd_base = Path(cmd).name.lower()
    if not cmd_base or cmd_base in SKIP_APP_BASENAMES or cmd_base in SKIP_WRAPPER_NAMES:
        return None

    resolved_path = ""
    if cmd.startswith("/"):
        if Path(cmd).exists():
            resolved_path = cmd
    else:
        which_path = shutil.which(cmd)
        if which_path:
            resolved_path = which_path

    exec_name = normalize_name(cmd_base)
    if not exec_name:
        return None

    match_paths: list[str] = []
    if resolved_path:
        match_paths.append(resolved_path)
        for target_path in _resolve_script_exec_paths(Path(resolved_path)):
            if target_path not in match_paths:
                match_paths.append(target_path)

    return {
        "id": path.stem,
        "name": name,
        "execName": exec_name,
        "execPath": resolved_path,
        "icon": fields.get("Icon", "").strip(),
        "matchPaths": match_paths,
        "aliases": list(match_paths),
    }


def list_desktop_apps(app_dirs: list[str | Path] | None = None) -> list[dict[str, Any]]:
    if app_dirs is None:
        home = Path.home()
        dirs = [
            home / ".local" / "share" / "applications",
            home / ".local" / "share" / "flatpak" / "exports" / "share" / "applications",
            Path("/usr/local/share/applications"),
            Path("/usr/share/applications"),
            Path("/var/lib/flatpak/exports/share/applications"),
        ]
    else:
        dirs = [Path(d) for d in app_dirs]

    by_desktop_id: dict[str, dict[str, Any]] = {}
    for d in dirs:
        if not d.is_dir():
            continue
        try:
            entries = sorted(d.glob("*.desktop"))
        except OSError:
            continue
        for entry in entries:
            if entry.stem in by_desktop_id:
                continue
            parsed = _parse_desktop_file(entry)
            if parsed is not None:
                by_desktop_id[entry.stem] = parsed

    by_target: dict[str, dict[str, Any]] = {}
    for item in by_desktop_id.values():
        key = item["execPath"] or item["execName"]
        existing = by_target.get(key)
        if existing is None:
            by_target[key] = item
        else:
            for mpath in item.get("matchPaths") or []:
                if mpath not in existing["matchPaths"]:
                    existing["matchPaths"].append(mpath)
            for alias in item.get("aliases") or []:
                if alias not in existing["aliases"]:
                    existing["aliases"].append(alias)
            if not existing["icon"] and item["icon"]:
                existing["icon"] = item["icon"]

    return sorted(by_target.values(), key=lambda row: row["name"].lower())


def clear_excludes(state_path: str | Path | None = None) -> dict[str, Any]:
    s_path = Path(state_path) if state_path else default_state_path()
    code, out, err = run_vpnc(["split-tunnel", "get"])
    combined = _combined(out, err)
    if code == 127:
        return {
            "ok": False,
            "supported": False,
            "names": [],
            "attached": [],
            "unmanagedExcluded": [],
            "legacyStateDetected": False,
            "legacyRemoved": [],
            "wrappers": sync_wrappers([]),
            "error": "nym-vpnc not found",
        }
    if "not supported" in combined.lower():
        return {
            "ok": True,
            "supported": False,
            "names": [],
            "attached": [],
            "unmanagedExcluded": [],
            "legacyStateDetected": False,
            "legacyRemoved": [],
            "wrappers": sync_wrappers([]),
        }
    if code != 0:
        return {
            "ok": False,
            "supported": True,
            "names": [],
            "attached": [],
            "unmanagedExcluded": [],
            "legacyStateDetected": False,
            "legacyRemoved": [],
            "wrappers": sync_wrappers([]),
            "error": "Could not query split-tunnel",
        }

    clear_code, _c_out, c_err = run_vpnc(["split-tunnel", "clear-processes"])
    if clear_code != 0:
        ex_code, ex_out, ex_err = run_vpnc(["split-tunnel", "excluded-processes"])
        if ex_code != 0:
            return {
                "ok": False,
                "supported": True,
                "names": [],
                "attached": [],
                "unmanagedExcluded": [],
                "legacyStateDetected": False,
                "legacyRemoved": [],
                "wrappers": sync_wrappers([]),
                "error": (c_err or "").strip() or (ex_err or "").strip() or "Could not clear split-tunnel exclusions",
            }
        errors: list[str] = []
        failed_pids: set[int] = set()
        for pid in parse_excluded_processes(_combined(ex_out, ex_err)):
            rc, _o, e = run_vpnc(["split-tunnel", "remove-process", str(pid)])
            if rc != 0:
                failed_pids.add(pid)
                errors.append(f"remove-process {pid}: {(e or '').strip() or 'failed'}")
        if errors:
            processes = scan_proc()
            return {
                "ok": False,
                "supported": True,
                "names": [],
                "attached": [],
                "unmanagedExcluded": unmanaged_excluded_rows(processes, failed_pids, set()),
                "legacyStateDetected": True,
                "legacyRemoved": [],
                "wrappers": sync_wrappers([]),
                "error": "; ".join(errors) or (c_err or "").strip(),
            }
    _save_managed_pids(s_path, {}, legacy_pending=False)
    return {
        "ok": True,
        "supported": True,
        "names": [],
        "attached": [],
        "unmanagedExcluded": [],
        "legacyStateDetected": False,
        "legacyRemoved": [],
        "wrappers": sync_wrappers([]),
    }


def _emit(payload: dict[str, Any]) -> None:
    json.dump(payload, sys.stdout)
    sys.stdout.write("\n")


def _parse_exclude_args(args: list[str]) -> list[str]:
    names, _legacy = _parse_sync_args(args)
    return names


def _parse_sync_args(args: list[str]) -> tuple[list[str], list[str]]:
    names: list[str] = []
    legacy: list[str] = []
    i = 0
    while i < len(args):
        token = args[i]
        if token == "--exclude" and i + 1 < len(args):
            names.append(args[i + 1])
            i += 2
            continue
        if token.startswith("--exclude=") and len(token) > 10:
            names.append(token[10:])
            i += 1
            continue
        if token == "--legacy-exclude" and i + 1 < len(args):
            legacy.append(args[i + 1])
            i += 2
            continue
        if token.startswith("--legacy-exclude=") and len(token) > 17:
            legacy.append(token[17:])
            i += 1
            continue
        i += 1
    return names, legacy


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        _emit({"ok": False, "error": "Usage: split.py list-running | list-apps | get | clear | sync [--exclude PATH]... [--legacy-exclude NAME]..."})
        return 2
    command = args[0]
    if command == "list-running":
        _emit({"ok": True, "processes": [public_process(row) for row in scan_proc()]})
        return 0
    if command == "list-apps":
        _emit({"ok": True, "apps": list_desktop_apps()})
        return 0
    if command == "clear":
        payload = clear_excludes()
        _emit(payload)
        return 0 if payload.get("ok") else 1
    if command == "get":
        code, out, err = run_vpnc(["split-tunnel", "get"])
        combined = _combined(out, err)
        s_path = default_state_path()
        has_state_file = s_path.exists()
        _managed, legacy_pending = _load_managed_state(s_path)
        if "not supported" in combined.lower():
            _emit({
                "ok": True,
                "supported": False,
                "excludedPids": [],
                "excludedCount": 0,
                "hasStateFile": has_state_file,
                "legacyPending": False,
            })
            return 0
        if code == 0:
            supported = parse_split_get(combined).get("supported") is True
            excluded_pids: list[int] = []
            if supported:
                ex_code, ex_out, ex_err = run_vpnc(["split-tunnel", "excluded-processes"])
                if ex_code == 0:
                    excluded_pids = parse_excluded_processes(_combined(ex_out, ex_err))
            _emit({
                "ok": True,
                "supported": supported,
                "excludedPids": excluded_pids,
                "excludedCount": len(excluded_pids),
                "hasStateFile": has_state_file,
                "legacyPending": legacy_pending,
            })
            return 0
        _emit({"ok": False, "supported": True, "error": "Could not query split-tunnel"})
        return 1
    if command == "sync":
        names, legacy = _parse_sync_args(args[1:])
        payload = sync_excludes(names, legacy_names=legacy) if legacy else sync_excludes(names)
        _emit(payload)
        return 0 if payload.get("ok") else 1
    _emit({"ok": False, "error": "Unknown command"})
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
