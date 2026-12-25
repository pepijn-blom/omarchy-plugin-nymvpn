import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import split as nymsplit  # noqa: E402

EXCLUDED_NONE = """No excluded processes
"""

EXCLUDED_TWO = """Excluded processes: 2

- pid: 4242
- pid: 4343
"""

SPLIT_GET_ON = """Split-tunnel is supported
"""

SPLIT_GET_OFF = """Split-tunnel is not supported
"""


def _write_proc(root: Path, pid: int, comm: str, exe: str | None = None) -> None:
    proc = root / str(pid)
    proc.mkdir(parents=True)
    (proc / "comm").write_text(comm + "\n", encoding="utf-8")
    if exe is not None:
        target = Path(exe)
        if not target.is_absolute():
            target = root / "bin" / exe
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("", encoding="utf-8")
        (proc / "exe").symlink_to(target)


class NormalizeNameTests(unittest.TestCase):
    def test_trims_and_lowercases(self):
        self.assertEqual(nymsplit.normalize_name("  AgY "), "agy")

    def test_empty_and_junk(self):
        self.assertEqual(nymsplit.normalize_name(""), "")
        self.assertEqual(nymsplit.normalize_name(None), "")
        self.assertEqual(nymsplit.normalize_name("agy/../bin"), "")
        self.assertEqual(nymsplit.normalize_name("a" * 300), "")

    def test_absolute_path(self):
        self.assertEqual(nymsplit.normalize_name("/usr/bin/ssh"), "/usr/bin/ssh")
        self.assertEqual(nymsplit.normalize_name("  /usr/bin/ssh  "), "/usr/bin/ssh")
        self.assertEqual(nymsplit.normalize_name("/usr/bin/../bin/ssh"), "")
        self.assertEqual(nymsplit.normalize_name("usr/bin/ssh"), "")

    def test_normalize_rules_is_path_only(self):
        self.assertEqual(nymsplit.normalize_rule("ssh"), "")
        self.assertEqual(nymsplit.normalize_rule("netbird"), "")
        self.assertEqual(nymsplit.normalize_rule("/usr/bin/nym-vpnd"), "")
        self.assertEqual(nymsplit.normalize_rule("/usr/bin/nym-vpnc"), "")
        self.assertEqual(nymsplit.normalize_rule("/usr/bin/nym-exclude"), "")
        self.assertEqual(nymsplit.normalize_rule("/usr/bin/../bin/ssh"), "")
        self.assertEqual(nymsplit.normalize_rule("/usr/bin/ssh"), "/usr/bin/ssh")
        self.assertEqual(
            nymsplit.normalize_rules(["ssh", "netbird", "/usr/bin/ssh", "/usr/bin/ssh", "/usr/bin/nym-vpnd"]),
            ["/usr/bin/ssh"],
        )


class ProcessMatchTests(unittest.TestCase):
    def test_bare_names_never_match(self):
        self.assertFalse(nymsplit.process_matches("agy", "agy", "/opt/antigravity/antigravity"))
        self.assertFalse(nymsplit.process_matches("antigravity", "agy", "/opt/antigravity/antigravity"))
        self.assertFalse(nymsplit.process_matches("AGY", "agy", "/opt/agy"))
        self.assertFalse(
            nymsplit.process_matches("google-chrome-stable", "google-chrome-s", "/usr/bin/google-chrome-stable")
        )
        self.assertFalse(nymsplit.process_matches("ssh", "ssh", "/usr/bin/ssh"))

    def test_truncated_comm_does_not_match_different_binary(self):
        comm = "google-chrome-s"
        self.assertEqual(len(comm), 15)
        self.assertFalse(
            nymsplit.process_matches("/usr/bin/google-chrome-stable", comm, "/usr/bin/google-chrome-beta")
        )

    def test_truncated_comm_without_exe_does_not_match(self):
        self.assertFalse(nymsplit.process_matches("/usr/bin/google-chrome-stable", "google-chrome-s", ""))

    def test_unrelated_name_does_not_match(self):
        self.assertFalse(nymsplit.process_matches("/opt/agy/agy", "firefox", "/usr/lib/firefox/firefox"))

    def test_matches_absolute_exe_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dir_a = root / "a"
            dir_b = root / "b"
            dir_a.mkdir()
            dir_b.mkdir()
            ssh_a = dir_a / "ssh"
            ssh_b = dir_b / "ssh"
            ssh_a.write_text("", encoding="utf-8")
            ssh_b.write_text("", encoding="utf-8")
            link_a = root / "ssh-link"
            link_a.symlink_to(ssh_a)

            self.assertTrue(nymsplit.process_matches(str(ssh_a), "ssh", str(ssh_a)))
            self.assertTrue(nymsplit.process_matches(str(ssh_a), "ssh", str(ssh_a) + " (deleted)"))
            self.assertTrue(nymsplit.process_matches(str(link_a), "ssh", str(ssh_a)))
            self.assertTrue(nymsplit.process_matches(str(ssh_a), "ssh", str(link_a)))
            # Never fall back to basename or comm for path rules
            self.assertFalse(nymsplit.process_matches(str(ssh_a), "ssh", str(ssh_b)))
            self.assertFalse(nymsplit.process_matches(str(ssh_a), "ssh", ""))
            self.assertFalse(nymsplit.process_matches("/opt/brave-origin-bin/brave", "brave", "/opt/brave-bin/brave"))
            self.assertFalse(nymsplit.process_matches(str(ssh_a), "firefox", "/usr/lib/firefox/firefox"))


class SkipTests(unittest.TestCase):
    def test_kernel_threads(self):
        self.assertTrue(nymsplit.is_kernel_thread("[kthreadd]"))
        self.assertFalse(nymsplit.is_kernel_thread("agy"))

    def test_skipped_binaries(self):
        self.assertTrue(nymsplit.is_skipped_name("nym-vpnd"))
        self.assertTrue(nymsplit.is_skipped_name("nym-vpnc"))
        self.assertFalse(nymsplit.is_skipped_name("agy"))


class ScanProcTests(unittest.TestCase):
    def test_reads_comm_and_exe_skips_kernel_and_vpn(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_proc(root, 1, "systemd", "/usr/lib/systemd/systemd")
            _write_proc(root, 42, "agy", "/opt/antigravity/antigravity")
            _write_proc(root, 43, "agy", "/opt/antigravity/antigravity")
            _write_proc(root, 7, "[kthreadd]")
            _write_proc(root, 9, "nym-vpnd", "/usr/bin/nym-vpnd")
            rows = nymsplit.scan_proc(root)
        names = {row["name"] for row in rows}
        self.assertIn("systemd", names)
        self.assertIn("antigravity", names)
        self.assertNotIn("kthreadd", names)
        self.assertNotIn("[kthreadd]", names)
        self.assertNotIn("nym-vpnd", names)
        agy = next(row for row in rows if row["name"] == "antigravity")
        self.assertEqual(sorted(agy["pids"]), [42, 43])
        self.assertTrue(agy["exe"].endswith("antigravity"))

    def test_falls_back_to_comm_when_exe_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_proc(root, 11, "foot")
            rows = nymsplit.scan_proc(root)
        self.assertEqual(rows[0]["name"], "foot")
        self.assertEqual(rows[0]["pids"], [11])
        self.assertEqual(rows[0]["exe"], "")


class ParseCliTests(unittest.TestCase):
    def test_parse_split_get(self):
        self.assertTrue(nymsplit.parse_split_get(SPLIT_GET_ON)["supported"])
        self.assertFalse(nymsplit.parse_split_get(SPLIT_GET_OFF)["supported"])
        self.assertFalse(nymsplit.parse_split_get("")["supported"])

    def test_parse_excluded_processes(self):
        self.assertEqual(nymsplit.parse_excluded_processes(EXCLUDED_NONE), [])
        self.assertEqual(nymsplit.parse_excluded_processes(EXCLUDED_TWO), [4242, 4343])


class SyncDeltaTests(unittest.TestCase):
    def test_adds_matching_and_removes_stale(self):
        processes = [
            {"name": "antigravity", "pids": [42, 43], "exe": "/opt/antigravity/antigravity", "comm": "agy"},
            {"name": "firefox", "pids": [88], "exe": "/usr/lib/firefox/firefox", "comm": "firefox"},
        ]
        add, remove = nymsplit.sync_delta(
            processes,
            names=["/opt/antigravity/antigravity"],
            excluded=[43, 88],
        )
        self.assertEqual(add, [42])
        self.assertEqual(remove, [88])

    def test_empty_names_removes_all_known_excluded(self):
        processes = [
            {"name": "agy", "pids": [42], "exe": "", "comm": "agy"},
        ]
        add, remove = nymsplit.sync_delta(processes, names=[], excluded=[42, 99])
        self.assertEqual(add, [])
        self.assertEqual(remove, [42, 99])

    def test_managed_set_preserves_unmanaged_exclusions(self):
        processes = [
            {"name": "agy", "pids": [42], "exe": "/opt/antigravity/antigravity", "comm": "agy"},
        ]
        add, remove = nymsplit.sync_delta(
            processes,
            names=["/opt/antigravity/antigravity"],
            excluded=[43, 88],
            managed={43},
        )
        self.assertEqual(add, [42])
        self.assertEqual(remove, [43])


class SyncTests(unittest.TestCase):
    def test_sync_calls_add_and_remove(self):
        calls = []

        def fake_vpnc(args, timeout=20):
            calls.append(args)
            if args[:2] == ["split-tunnel", "get"]:
                return 0, SPLIT_GET_ON, ""
            if args[:2] == ["split-tunnel", "excluded-processes"]:
                return 0, EXCLUDED_TWO, ""
            if args[:2] == ["split-tunnel", "add-process"]:
                return 0, "", ""
            if args[:2] == ["split-tunnel", "remove-process"]:
                return 0, "", ""
            return 1, "", "unexpected"

        processes = [
            {
                "name": "antigravity",
                "pids": [42, 4242],
                "exe": "/opt/antigravity/antigravity",
                "comm": "agy",
            }
        ]
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp)
            (cache_dir / "split-managed.json").write_text(
                json.dumps({"pids": {"4242": "", "4343": ""}}),
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": str(cache_dir)}), \
                 mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc), \
                 mock.patch.object(nymsplit, "scan_proc", return_value=processes), \
                 mock.patch.object(nymsplit, "sync_wrappers", return_value=[]):
                payload = nymsplit.sync_excludes(["/opt/antigravity/antigravity", "agy"])
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["supported"])
        self.assertEqual(payload["names"], ["/opt/antigravity/antigravity"])
        self.assertEqual(payload["attached"][0]["name"], "/opt/antigravity/antigravity")
        self.assertEqual(payload["attached"][0]["pids"], [42, 4242])
        self.assertIn(["split-tunnel", "add-process", "42"], calls)
        self.assertIn(["split-tunnel", "remove-process", "4343"], calls)
        self.assertNotIn(["split-tunnel", "add-process", "4242"], calls)

    def test_unsupported_skips_pid_changes(self):
        calls = []

        def fake_vpnc(args, timeout=20):
            calls.append(args)
            return 0, SPLIT_GET_OFF, ""

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": tmp}), \
                 mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc), \
                 mock.patch.object(nymsplit, "scan_proc", return_value=[]):
                payload = nymsplit.sync_excludes(["agy"])
        self.assertTrue(payload["ok"])
        self.assertFalse(payload["supported"])
        self.assertEqual(payload["attached"], [])
        self.assertEqual(calls, [["split-tunnel", "get"]])

    def test_sync_get_error_does_not_hide_feature(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": tmp}), \
                 mock.patch.object(nymsplit, "run_vpnc", return_value=(1, "", "polkit denied")), \
                 mock.patch.object(nymsplit, "scan_proc", return_value=[]):
                payload = nymsplit.sync_excludes(["agy"])
        self.assertFalse(payload["ok"])
        self.assertTrue(payload["supported"])
        self.assertEqual(payload["attached"], [])

    def test_add_failure_is_reported(self):
        def fake_vpnc(args, timeout=20):
            if args[:2] == ["split-tunnel", "get"]:
                return 0, SPLIT_GET_ON, ""
            if args[:2] == ["split-tunnel", "excluded-processes"]:
                return 0, EXCLUDED_NONE, ""
            if args[:2] == ["split-tunnel", "add-process"]:
                return 1, "", "permission denied"
            return 1, "", "unexpected"

        processes = [{"name": "agy", "pids": [42], "exe": "/opt/agy/agy", "comm": "agy"}]
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": tmp}), \
                 mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc), \
                 mock.patch.object(nymsplit, "scan_proc", return_value=processes), \
                 mock.patch.object(nymsplit, "sync_wrappers", return_value=[]):
                payload = nymsplit.sync_excludes(["/opt/agy/agy"])
        self.assertFalse(payload["ok"])
        self.assertTrue(payload["supported"])
        self.assertIn("add-process 42", payload["error"])

    def test_remove_failure_is_reported(self):
        def fake_vpnc(args, timeout=20):
            if args[:2] == ["split-tunnel", "get"]:
                return 0, SPLIT_GET_ON, ""
            if args[:2] == ["split-tunnel", "excluded-processes"]:
                return 0, EXCLUDED_TWO, ""
            if args[:2] == ["split-tunnel", "remove-process"]:
                return 1, "", "permission denied"
            return 0, "", ""

        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp)
            (cache_dir / "split-managed.json").write_text(
                json.dumps({"pids": {"4242": "", "4343": ""}}),
                encoding="utf-8",
            )
            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": str(cache_dir)}), \
                 mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc), \
                 mock.patch.object(nymsplit, "scan_proc", return_value=[]), \
                 mock.patch.object(nymsplit, "sync_wrappers", return_value=[]):
                payload = nymsplit.sync_excludes([])
        self.assertFalse(payload["ok"])
        self.assertIn("remove-process", payload["error"])

    def test_sync_preserves_adhoc_pids_and_removes_unconfigured_managed_pids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc_root = root / "proc"
            cache_dir = root / "cache"
            bin_dir = root / "bin"
            bin_dir.mkdir()
            ssh_bin = bin_dir / "ssh"
            adhoc_bin = bin_dir / "curl"
            ssh_bin.write_text("", encoding="utf-8")
            adhoc_bin.write_text("", encoding="utf-8")

            _write_proc(proc_root, 100, "ssh", str(ssh_bin))
            (proc_root / "100" / "stat").write_text("100 (ssh) S " + "0 " * 18 + "1111 0\n", encoding="utf-8")
            _write_proc(proc_root, 200, "curl", str(adhoc_bin))
            (proc_root / "200" / "stat").write_text("200 (curl) S " + "0 " * 18 + "2222 0\n", encoding="utf-8")

            # Simulate ad-hoc PID 200 already excluded via nym-exclude, plus PID 100 matching rule
            excluded_now = {200}
            calls = []

            def fake_vpnc(args, timeout=20):
                calls.append(args)
                if args[:2] == ["split-tunnel", "get"]:
                    return 0, SPLIT_GET_ON, ""
                if args[:2] == ["split-tunnel", "excluded-processes"]:
                    lines = ["Excluded processes: " + str(len(excluded_now))]
                    lines.extend(f"- pid: {p}" for p in sorted(excluded_now))
                    return 0, "\n".join(lines) + "\n", ""
                if args[:2] == ["split-tunnel", "add-process"]:
                    excluded_now.add(int(args[2]))
                    return 0, "", ""
                if args[:2] == ["split-tunnel", "remove-process"]:
                    excluded_now.discard(int(args[2]))
                    return 0, "", ""
                return 1, "", "unexpected"

            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": str(cache_dir)}), \
                 mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc), \
                 mock.patch.object(nymsplit, "sync_wrappers", return_value=[]):
                # Sync 1: /.../ssh is configured -> adds 100, leaves ad-hoc 200 alone
                res1 = nymsplit.sync_excludes([str(ssh_bin)], proc_root=proc_root)
                self.assertTrue(res1["ok"])
                self.assertEqual(excluded_now, {100, 200})

                # Sync 2: ssh removed -> removes 100, still preserves ad-hoc 200
                res2 = nymsplit.sync_excludes([], proc_root=proc_root)
                self.assertTrue(res2["ok"])
                self.assertEqual(excluded_now, {200})
            self.assertNotIn(["split-tunnel", "remove-process", "200"], calls)

    def test_sync_does_not_evict_reused_pid_with_changed_starttime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc_root = root / "proc"
            cache_dir = root / "cache"
            cache_dir.mkdir()
            adhoc_bin = root / "curl"
            adhoc_bin.write_text("", encoding="utf-8")
            _write_proc(proc_root, 300, "curl", str(adhoc_bin))
            (proc_root / "300" / "stat").write_text("300 (curl) S " + "0 " * 18 + "9999 0\n", encoding="utf-8")
            (cache_dir / "split-managed.json").write_text(
                json.dumps({"pids": {"300": "1111"}}),
                encoding="utf-8",
            )
            calls = []

            def fake_vpnc(args, timeout=20):
                calls.append(args)
                if args[:2] == ["split-tunnel", "get"]:
                    return 0, SPLIT_GET_ON, ""
                if args[:2] == ["split-tunnel", "excluded-processes"]:
                    return 0, "Excluded processes: 1\n- pid: 300\n", ""
                return 0, "", ""

            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": str(cache_dir)}), \
                 mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc), \
                 mock.patch.object(nymsplit, "sync_wrappers", return_value=[]):
                res = nymsplit.sync_excludes([], proc_root=proc_root)
            self.assertTrue(res["ok"])
            self.assertNotIn(["split-tunnel", "remove-process", "300"], calls)

    def test_read_root_cmdline_exe_and_scan_proc_permission_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc_root = root / "proc"
            bin_dir = root / "bin"
            bin_dir.mkdir()

            nb = bin_dir / "netbird"
            nb.write_text("", encoding="utf-8")
            nb_link = bin_dir / "netbird-link"
            nb_link.symlink_to(nb)
            long_bin = bin_dir / "very-long-daemon-name"
            long_bin.write_text("", encoding="utf-8")
            writable = bin_dir / "writable-daemon"
            writable.write_text("", encoding="utf-8")

            def make_proc(pid: int, comm: str, argv: list[str]) -> Path:
                p = proc_root / str(pid)
                p.mkdir(parents=True)
                (p / "comm").write_text(comm + "\n", encoding="utf-8")
                (p / "cmdline").write_bytes(b"\x00".join(a.encode("utf-8") for a in argv) + b"\x00")
                return p

            p_root = make_proc(10, "netbird", [str(nb), "service"])
            p_trunc = make_proc(11, "very-long-daemo", [str(long_bin)])
            p_rel = make_proc(12, "netbird", ["netbird", "service"])
            p_nonroot = make_proc(13, "netbird", [str(nb)])
            p_writable = make_proc(14, "writable-daemon", [str(writable)])
            p_mismatch = make_proc(15, "otherproc", [str(nb)])
            p_symlink = make_proc(16, "netbird", [str(nb_link)])

            nb_resolved = nb.resolve()
            long_bin_resolved = long_bin.resolve()
            writable_resolved = writable.resolve()
            root_paths = {p_root, p_trunc, p_rel, p_writable, p_mismatch, p_symlink, nb_resolved, long_bin_resolved}
            orig_stat = Path.stat

            def fake_stat(self, *args, **kwargs):
                st = orig_stat(self, *args, **kwargs)
                if self == p_nonroot:
                    return os.stat_result((st.st_mode, st.st_ino, st.st_dev, st.st_nlink, 1000, 1000, st.st_size, st.st_atime, st.st_mtime, st.st_ctime))
                if self == writable_resolved:
                    return os.stat_result((0o100775, st.st_ino, st.st_dev, st.st_nlink, 0, 0, st.st_size, st.st_atime, st.st_mtime, st.st_ctime))
                if self in root_paths:
                    mode = st.st_mode & ~0o022
                    return os.stat_result((mode, st.st_ino, st.st_dev, st.st_nlink, 0, 0, st.st_size, st.st_atime, st.st_mtime, st.st_ctime))
                return st

            with mock.patch.object(Path, "readlink", side_effect=PermissionError("denied")), \
                 mock.patch.object(Path, "stat", autospec=True, side_effect=fake_stat):
                rows = nymsplit.scan_proc(proc_root)

            by_pid = {pid: r for r in rows for pid in r["pids"]}
            self.assertEqual(by_pid[10]["exe"], str(nb.resolve()))
            self.assertEqual(by_pid[11]["exe"], str(long_bin.resolve()))
            self.assertEqual(by_pid[16]["exe"], str(nb.resolve()))
            self.assertEqual(by_pid[12]["exe"], "")
            self.assertEqual(by_pid[13]["exe"], "")
            self.assertEqual(by_pid[14]["exe"], "")
            self.assertEqual(by_pid[15]["exe"], "")
            self.assertEqual(nymsplit.wanted_pids(rows, [str(nb)]), {10, 16})
            self.assertEqual(nymsplit.wanted_pids(rows, [str(long_bin)]), {11})
            self.assertEqual(nymsplit.wanted_pids(rows, [str(writable)]), set())


class WrapperTests(unittest.TestCase):
    def test_wrapper_script_execs_nym_exclude(self):
        script = nymsplit.wrapper_script("/usr/bin/ssh", "/usr/bin/nym-exclude")
        self.assertIn(nymsplit.WRAPPER_MARKER, script)
        self.assertIn("exec /usr/bin/nym-exclude /usr/bin/ssh \"$@\"", script)

    def test_sync_wrappers_installs_and_removes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / "ssh"
            real.write_text("#!/bin/sh\n", encoding="utf-8")
            real.chmod(0o755)
            exclude = root / "nym-exclude"
            exclude.write_text("#!/bin/sh\n", encoding="utf-8")
            exclude.chmod(0o755)
            dest_dir = root / "bin"
            dest_dir.mkdir()
            installed = nymsplit.sync_wrappers(
                [str(real)],
                wrapper_dir=dest_dir,
                bindir=root,
                exclude_bin=exclude,
            )
            dest = dest_dir / "ssh"
            self.assertEqual(installed, ["ssh"])
            self.assertTrue(dest.is_file())
            self.assertTrue(os.access(dest, os.X_OK))
            self.assertIn(nymsplit.WRAPPER_MARKER, dest.read_text(encoding="utf-8"))
            # Bare name never installs a wrapper either
            removed = nymsplit.sync_wrappers(
                ["ssh"],
                wrapper_dir=dest_dir,
                bindir=root,
                exclude_bin=exclude,
            )
            self.assertEqual(removed, [])
            self.assertFalse(dest.exists())

    def test_sync_wrappers_does_not_clobber_foreign_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / "ssh"
            real.write_text("#!/bin/sh\n", encoding="utf-8")
            real.chmod(0o755)
            dest_dir = root / "bin"
            dest_dir.mkdir()
            dest = dest_dir / "ssh"
            dest.write_text("#!/bin/sh\necho mine\n", encoding="utf-8")
            dest.chmod(0o755)
            nymsplit.sync_wrappers(
                ["ssh"],
                wrapper_dir=dest_dir,
                bindir=root,
                exclude_bin=root / "nym-exclude",
            )
            self.assertEqual(dest.read_text(encoding="utf-8"), "#!/bin/sh\necho mine\n")

    def test_sync_wrappers_skips_path_outside_trusted_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root / "outside"
            outside.mkdir()
            real = outside / "ssh"
            real.write_text("#!/bin/sh\n", encoding="utf-8")
            real.chmod(0o755)
            bindir = root / "trusted"
            bindir.mkdir()
            dest_dir = root / "bin"
            dest_dir.mkdir()
            exclude = root / "nym-exclude"
            exclude.write_text("#!/bin/sh\n", encoding="utf-8")
            exclude.chmod(0o755)
            installed = nymsplit.sync_wrappers(
                [str(real)],
                wrapper_dir=dest_dir,
                bindir=bindir,
                exclude_bin=exclude,
            )
            self.assertEqual(installed, [])
            self.assertFalse((dest_dir / "ssh").exists())

    def test_sync_wrappers_installs_trusted_dir_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / "ssh"
            real.write_text("#!/bin/sh\n", encoding="utf-8")
            real.chmod(0o755)
            dest_dir = root / "bin"
            dest_dir.mkdir()
            exclude = root / "nym-exclude"
            exclude.write_text("#!/bin/sh\n", encoding="utf-8")
            exclude.chmod(0o755)
            installed = nymsplit.sync_wrappers(
                [str(real)],
                wrapper_dir=dest_dir,
                bindir=root,
                exclude_bin=exclude,
            )
            dest = dest_dir / "ssh"
            self.assertEqual(installed, ["ssh"])
            text = dest.read_text(encoding="utf-8")
            self.assertIn(f"exec {exclude} {real}", text)

    def test_sync_wrappers_skips_auth_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / "sudo"
            real.write_text("#!/bin/sh\n", encoding="utf-8")
            real.chmod(0o755)
            dest_dir = root / "bin"
            dest_dir.mkdir()
            exclude = root / "nym-exclude"
            exclude.write_text("#!/bin/sh\n", encoding="utf-8")
            exclude.chmod(0o755)
            installed = nymsplit.sync_wrappers(
                [str(real)],
                wrapper_dir=dest_dir,
                bindir=root,
                exclude_bin=exclude,
            )
            self.assertEqual(installed, [])
            self.assertFalse((dest_dir / "sudo").exists())

    def test_write_wrapper_does_not_follow_tmp_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            real = root / "ssh"
            real.write_text("#!/bin/sh\n", encoding="utf-8")
            real.chmod(0o755)
            victim = root / "victim"
            victim.write_text("keep", encoding="utf-8")
            dest_dir = root / "bin"
            dest_dir.mkdir()
            (dest_dir / "ssh.tmp").symlink_to(victim)
            exclude = root / "nym-exclude"
            exclude.write_text("#!/bin/sh\n", encoding="utf-8")
            exclude.chmod(0o755)
            installed = nymsplit.sync_wrappers(
                [str(real)],
                wrapper_dir=dest_dir,
                bindir=root,
                exclude_bin=exclude,
            )
            self.assertEqual(installed, ["ssh"])
            self.assertEqual(victim.read_text(encoding="utf-8"), "keep")
            self.assertFalse((dest_dir / "ssh").is_symlink())
            self.assertIn(nymsplit.WRAPPER_MARKER, (dest_dir / "ssh").read_text(encoding="utf-8"))


class NymExcludeTests(unittest.TestCase):
    def test_requires_setuid_root_at_system_path(self):
        target = Path("/usr/bin/nym-exclude")
        plain = os.stat_result((0o100755, 0, 0, 1, 0, 0, 0, 0, 0, 0))
        with mock.patch.object(Path, "resolve", return_value=target), \
             mock.patch.object(Path, "stat", return_value=plain):
            self.assertEqual(nymsplit.trusted_nym_exclude(), "")
        setuid = os.stat_result((0o104755, 0, 0, 1, 0, 0, 0, 0, 0, 0))
        with mock.patch.object(Path, "resolve", return_value=target), \
             mock.patch.object(Path, "stat", return_value=setuid):
            self.assertEqual(nymsplit.trusted_nym_exclude(), "/usr/bin/nym-exclude")

    def test_rejects_resolved_path_outside_usr_bin(self):
        moved = Path("/usr/local/bin/nym-exclude")
        setuid = os.stat_result((0o104755, 0, 0, 1, 0, 0, 0, 0, 0, 0))
        with mock.patch.object(Path, "resolve", return_value=moved), \
             mock.patch.object(Path, "stat", return_value=setuid):
            self.assertEqual(nymsplit.trusted_nym_exclude(), "")


class MainTests(unittest.TestCase):
    def test_list_running_emits_json(self):
        rows = [{"name": "agy", "pids": [1], "exe": "/opt/agy", "comm": "agy"}]
        stdout = _run_main(["list-running"], scan=rows)
        payload = json.loads(stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["processes"][0]["name"], "agy")
        self.assertEqual(payload["processes"][0]["pids"], [1])

    def test_sync_passes_exclude_flags(self):
        with mock.patch.object(
            nymsplit,
            "sync_excludes",
            return_value={"ok": True, "supported": True, "names": ["agy"], "attached": []},
        ) as sync:
            stdout = _run_main(["sync", "--exclude", "agy", "--exclude", "firefox"])
        sync.assert_called_once_with(["agy", "firefox"])
        self.assertEqual(json.loads(stdout)["ok"], True)

    def test_unknown_command_fails(self):
        code, stdout, _stderr = _run_main_code(["nope"])
        self.assertEqual(code, 2)
        self.assertFalse(json.loads(stdout)["ok"])

    def test_get_emits_supported(self):
        with mock.patch.object(nymsplit, "run_vpnc", return_value=(0, SPLIT_GET_ON, "")):
            stdout = _run_main(["get"])
        payload = json.loads(stdout)
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["supported"])

    def test_get_emits_unsupported(self):
        with mock.patch.object(nymsplit, "run_vpnc", return_value=(0, SPLIT_GET_OFF, "")):
            stdout = _run_main(["get"])
        self.assertFalse(json.loads(stdout)["supported"])

    def test_get_error_does_not_claim_unsupported(self):
        with mock.patch.object(nymsplit, "run_vpnc", return_value=(1, "", "daemon unavailable")):
            code, stdout, _stderr = _run_main_code(["get"])
        payload = json.loads(stdout)
        self.assertEqual(code, 1)
        self.assertFalse(payload["ok"])
        self.assertTrue(payload["supported"])

    def test_main_list_apps_and_clear(self):
        apps = [{"id": "firefox", "name": "Firefox", "execName": "firefox", "execPath": "/usr/bin/firefox", "icon": "firefox", "aliases": ["firefox"]}]
        with mock.patch.object(nymsplit, "list_desktop_apps", return_value=apps):
            stdout = _run_main(["list-apps"])
        payload = json.loads(stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["apps"], apps)

        with mock.patch.object(
            nymsplit,
            "clear_excludes",
            return_value={"ok": True, "supported": True, "names": [], "attached": [], "wrappers": []},
        ):
            c_out = _run_main(["clear"])
        self.assertTrue(json.loads(c_out)["ok"])


class DesktopAppAndClearTests(unittest.TestCase):
    def test_list_desktop_apps_parses_unwraps_and_filters(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            user_apps = root / "user"
            sys_apps = root / "sys"
            user_apps.mkdir()
            sys_apps.mkdir()

            (sys_apps / "firefox.desktop").write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Firefox\n"
                "Exec=env MOZ_ENABLE_WAYLAND=1 /usr/bin/firefox %u\n"
                "Icon=firefox\n"
                "StartupWMClass=firefox\n"
                "\n[Desktop Action new-window]\n"
                "Name=New Window\n"
                "Exec=/usr/bin/firefox --new-window\n",
                encoding="utf-8",
            )
            (sys_apps / "discord-webapp.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Discord\nExec=omarchy-launch-webapp https://discord.com\n",
                encoding="utf-8",
            )
            (sys_apps / "browser.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Browser\nExec=omarchy-launch-browser\n",
                encoding="utf-8",
            )
            (sys_apps / "hidden.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Hidden\nExec=hidden\nNoDisplay=true\n",
                encoding="utf-8",
            )
            (sys_apps / "nym-vpn-app.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=NymVPN\nExec=env LOG_FILE=1 nym-vpn-app %U\n",
                encoding="utf-8",
            )
            (user_apps / "cursor.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Cursor\nExec=with-secrets /usr/share/cursor/cursor %F\nIcon=cursor\n",
                encoding="utf-8",
            )

            apps = nymsplit.list_desktop_apps([user_apps, sys_apps])
        names = [a["execName"] for a in apps]
        self.assertEqual(names, ["cursor", "firefox"])
        self.assertEqual(apps[1]["name"], "Firefox")
        self.assertEqual(apps[1]["icon"], "firefox")

    def test_wrapper_script_target_path_resolution_is_strictly_scoped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            origin_dir = root / "brave-origin-bin"
            other_dir = root / "brave-bin"
            origin_dir.mkdir()
            other_dir.mkdir()
            real_bin = origin_dir / "brave"
            other_bin = other_dir / "brave"
            real_bin.write_text("", encoding="utf-8")
            other_bin.write_text("", encoding="utf-8")
            wrapper = root / "brave-origin"
            wrapper.write_text(f"#!/bin/sh\nexec {real_bin} \"$@\"\n", encoding="utf-8")
            with mock.patch.object(nymsplit, "_is_trusted_small_script", side_effect=lambda p: p == wrapper):
                paths = nymsplit._resolve_script_exec_paths(wrapper)
                self.assertEqual(paths, [str(real_bin.resolve())])
                procs = [
                    {"name": "brave", "pids": [101], "exe": str(real_bin.resolve()), "comm": "brave"},
                    {"name": "brave", "pids": [202], "exe": str(other_bin.resolve()), "comm": "brave"},
                ]
                self.assertEqual(nymsplit.wanted_pids(procs, [str(wrapper)]), {101})

    def test_shared_runtime_wrappers_do_not_expand(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            electron_dir = root / "usr" / "lib" / "electron44"
            electron_dir.mkdir(parents=True)
            electron_bin = electron_dir / "electron"
            electron_bin.write_text("", encoding="utf-8")
            py_dir = root / "usr" / "bin"
            py_dir.mkdir(parents=True)
            py_bin = py_dir / "python3"
            py_bin.write_text("", encoding="utf-8")

            podman_wrap = root / "podman-desktop"
            podman_wrap.write_text(f"#!/bin/sh\nexec {electron_bin} /usr/lib/podman/app.asar \"$@\"\n", encoding="utf-8")
            py_wrap = root / "some-py-app"
            py_wrap.write_text(f"#!/bin/sh\nexec {py_bin} -m app \"$@\"\n", encoding="utf-8")
            env_wrap = root / "env-app"
            env_wrap.write_text("#!/bin/sh\nexec env FOO=1 bar \"$@\"\n", encoding="utf-8")

            with mock.patch.object(
                nymsplit,
                "_is_trusted_small_script",
                side_effect=lambda p: p in {podman_wrap, py_wrap, env_wrap},
            ):
                self.assertEqual(nymsplit._resolve_script_exec_paths(podman_wrap), [])
                self.assertEqual(nymsplit._resolve_script_exec_paths(py_wrap), [])
                self.assertEqual(nymsplit._resolve_script_exec_paths(env_wrap), [])
                procs = [
                    {"name": "electron", "pids": [301], "exe": str(electron_bin.resolve()), "comm": "electron"},
                    {"name": "python3", "pids": [302], "exe": str(py_bin.resolve()), "comm": "python3"},
                ]
                self.assertEqual(nymsplit.wanted_pids(procs, [str(podman_wrap), str(py_wrap)]), set())

    def test_scan_proc_separates_same_basename_with_distinct_exe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe1 = root / "opt" / "brave-origin-bin" / "brave"
            exe2 = root / "opt" / "brave-bin" / "brave"
            exe1.parent.mkdir(parents=True)
            exe2.parent.mkdir(parents=True)
            exe1.write_text("", encoding="utf-8")
            exe2.write_text("", encoding="utf-8")
            _write_proc(root, 10, "brave", str(exe1))
            _write_proc(root, 20, "brave", str(exe2))
            rows = nymsplit.scan_proc(root)
        brave_rows = [r for r in rows if r["name"] == "brave"]
        self.assertEqual(len(brave_rows), 2)
        by_exe = {r["exe"]: r["pids"] for r in brave_rows}
        self.assertEqual(by_exe[str(exe1)], [10])
        self.assertEqual(by_exe[str(exe2)], [20])
        self.assertEqual(nymsplit.wanted_pids(rows, [str(exe1)]), {10})

    def test_desktop_file_excludes_wmclass_and_bare_target_basenames(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app_dir = root / "apps"
            app_dir.mkdir()
            real_bin = root / "opt" / "brave-origin-bin" / "brave"
            real_bin.parent.mkdir(parents=True)
            real_bin.write_text("", encoding="utf-8")
            wrapper = root / "brave-origin"
            wrapper.write_text(f"#!/bin/sh\nexec {real_bin} \"$@\"\n", encoding="utf-8")
            (app_dir / "brave-origin.desktop").write_text(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Brave Origin\n"
                f"Exec={wrapper} %U\n"
                "Icon=brave-origin\n"
                "StartupWMClass=SharedOtherApp\n",
                encoding="utf-8",
            )
            with mock.patch.object(nymsplit, "_is_trusted_small_script", side_effect=lambda p: p == wrapper):
                apps = nymsplit.list_desktop_apps([app_dir])
        self.assertEqual(len(apps), 1)
        expected_paths = [str(wrapper), str(real_bin.resolve())]
        self.assertEqual(apps[0]["matchPaths"], expected_paths)
        self.assertEqual(apps[0]["aliases"], expected_paths)
        self.assertNotIn("brave", apps[0]["aliases"])
        self.assertNotIn("sharedotherapp", apps[0]["aliases"])

    def test_bare_name_rules_never_expand_or_match_default_bindirs(self):
        with mock.patch.object(nymsplit, "_resolve_script_exec_paths", side_effect=AssertionError("should not probe")):
            self.assertEqual(nymsplit._rule_needles("ssh"), [])
            self.assertEqual(nymsplit._rule_needles("netbird"), [])
            self.assertEqual(nymsplit._rule_needles("brave-origin"), [])
        procs = [
            {"name": "ssh", "pids": [101], "exe": "/usr/bin/ssh", "comm": "ssh"},
            {"name": "brave", "pids": [202], "exe": "", "comm": "brave"},
        ]
        self.assertEqual(nymsplit.wanted_pids(procs, ["ssh", "brave"]), set())

    def test_desktop_file_unresolved_has_empty_aliases_and_match_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp)
            (app_dir / "missing.desktop").write_text(
                "[Desktop Entry]\nType=Application\nName=Missing\nExec=definitely-nonexistent-binary-xyz\n",
                encoding="utf-8",
            )
            with mock.patch.object(nymsplit.shutil, "which", return_value=None):
                apps = nymsplit.list_desktop_apps([app_dir])
        self.assertEqual(len(apps), 1)
        self.assertEqual(apps[0]["execPath"], "")
        self.assertEqual(apps[0]["matchPaths"], [])
        self.assertEqual(apps[0]["aliases"], [])

    def test_manifest_default_split_exclude_is_empty(self):
        manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["barWidget"]["defaults"]["splitExclude"], [])

    def test_clear_excludes_calls_clear_processes_and_cleans_wrappers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wrapper_dir = root / "bin"
            wrapper_dir.mkdir()
            cache_dir = root / "cache"
            cache_dir.mkdir()
            state_file = cache_dir / "split-managed.json"
            state_file.write_text(json.dumps({"pids": {"100": "1111"}}), encoding="utf-8")
            mine = wrapper_dir / "ssh"
            mine.write_text(nymsplit.wrapper_script("/usr/bin/ssh", "/usr/bin/nym-exclude"), encoding="utf-8")
            calls = []

            def fake_vpnc(args, timeout=20):
                calls.append(args)
                if args[:2] == ["split-tunnel", "get"]:
                    return 0, SPLIT_GET_ON, ""
                if args[:2] == ["split-tunnel", "clear-processes"]:
                    return 0, "", ""
                return 1, "", "unexpected"

            with mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc), \
                 mock.patch.dict(
                     os.environ,
                     {
                         "OMARCHY_NYMVPN_WRAPPER_DIR": str(wrapper_dir),
                         "OMARCHY_NYMVPN_CACHE": str(cache_dir),
                     },
                 ):
                payload = nymsplit.clear_excludes()
            self.assertEqual(json.loads(state_file.read_text(encoding="utf-8")), {"pids": {}})
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["wrappers"], [])
        self.assertFalse(mine.exists())
        self.assertIn(["split-tunnel", "clear-processes"], calls)

    def test_sync_reconciles_legacy_bare_names_and_reports_remaining_unmanaged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc_root = root / "proc"
            cache_dir = root / "cache"
            bin_dir = root / "bin"
            wrapper_dir = root / "wrappers"
            bin_dir.mkdir()
            wrapper_dir.mkdir()

            firefox_bin = bin_dir / "firefox"
            ssh_bin = bin_dir / "ssh"
            brave_bin = bin_dir / "brave"
            for b in (firefox_bin, ssh_bin, brave_bin):
                b.write_text("", encoding="utf-8")

            # PID 101: excluded by legacy bare-name "firefox" rule
            _write_proc(proc_root, 101, "firefox", str(firefox_bin))
            # PID 102: valid path rule /.../ssh
            _write_proc(proc_root, 102, "ssh", str(ssh_bin))
            # PID 103: excluded by legacy wrapper "brave-origin" whose target basename differs ("brave")
            _write_proc(proc_root, 103, "brave", str(brave_bin))

            stale_wrapper = wrapper_dir / "firefox"
            stale_wrapper.write_text(nymsplit.wrapper_script("/usr/bin/firefox", "/usr/bin/nym-exclude"), encoding="utf-8")

            excluded_now = {101, 103}
            calls = []

            def fake_vpnc(args, timeout=20):
                calls.append(args)
                if args[:2] == ["split-tunnel", "get"]:
                    return 0, SPLIT_GET_ON, ""
                if args[:2] == ["split-tunnel", "excluded-processes"]:
                    lines = ["Excluded processes: " + str(len(excluded_now))]
                    lines.extend(f"- pid: {p}" for p in sorted(excluded_now))
                    return 0, "\n".join(lines) + "\n", ""
                if args[:2] == ["split-tunnel", "add-process"]:
                    excluded_now.add(int(args[2]))
                    return 0, "", ""
                if args[:2] == ["split-tunnel", "remove-process"]:
                    excluded_now.discard(int(args[2]))
                    return 0, "", ""
                return 1, "", "unexpected"

            with mock.patch.dict(
                os.environ,
                {
                    "OMARCHY_NYMVPN_CACHE": str(cache_dir),
                    "OMARCHY_NYMVPN_WRAPPER_DIR": str(wrapper_dir),
                },
            ), mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc):
                res = nymsplit.sync_excludes(
                    [str(ssh_bin)],
                    proc_root=proc_root,
                    legacy_names=["firefox", "brave-origin"],
                )

            self.assertTrue(res["ok"])
            self.assertEqual(res["legacyRemoved"], [101])
            self.assertEqual(excluded_now, {102, 103})
            self.assertTrue(res["legacyStateDetected"])
            self.assertEqual(
                res["unmanagedExcluded"],
                [{"pid": 103, "name": "brave", "exe": str(brave_bin)}],
            )
            self.assertFalse(stale_wrapper.exists())
            self.assertIn(["split-tunnel", "remove-process", "101"], calls)
            self.assertIn(["split-tunnel", "add-process", "102"], calls)
            self.assertNotIn(["split-tunnel", "remove-process", "103"], calls)

    def test_sync_legacy_clean_when_all_legacy_pids_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc_root = root / "proc"
            cache_dir = root / "cache"
            bin_dir = root / "bin"
            bin_dir.mkdir()
            firefox_bin = bin_dir / "firefox"
            firefox_bin.write_text("", encoding="utf-8")
            _write_proc(proc_root, 101, "firefox", str(firefox_bin))

            excluded_now = {101}

            def fake_vpnc(args, timeout=20):
                if args[:2] == ["split-tunnel", "get"]:
                    return 0, SPLIT_GET_ON, ""
                if args[:2] == ["split-tunnel", "excluded-processes"]:
                    lines = ["Excluded processes: " + str(len(excluded_now))]
                    lines.extend(f"- pid: {p}" for p in sorted(excluded_now))
                    return 0, "\n".join(lines) + "\n", ""
                if args[:2] == ["split-tunnel", "remove-process"]:
                    excluded_now.discard(int(args[2]))
                    return 0, "", ""
                return 1, "", "unexpected"

            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": str(cache_dir)}), \
                 mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc), \
                 mock.patch.object(nymsplit, "sync_wrappers", return_value=[]):
                res = nymsplit.sync_excludes([], proc_root=proc_root, legacy_names=["firefox"])

            self.assertTrue(res["ok"])
            self.assertEqual(excluded_now, set())
            self.assertEqual(res["legacyRemoved"], [101])
            self.assertEqual(res["unmanagedExcluded"], [])
            self.assertFalse(res["legacyStateDetected"])

    def test_sync_with_legacy_exclude_preserves_valid_path_rule_same_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc_root = root / "proc"
            cache_dir = root / "cache"
            a_bin = root / "a" / "firefox"
            b_bin = root / "b" / "firefox"
            a_bin.parent.mkdir(parents=True)
            b_bin.parent.mkdir(parents=True)
            a_bin.write_text("", encoding="utf-8")
            b_bin.write_text("", encoding="utf-8")
            _write_proc(proc_root, 10, "firefox", str(a_bin))
            _write_proc(proc_root, 20, "firefox", str(b_bin))

            excluded_now = {10, 20}

            def fake_vpnc(args, timeout=20):
                if args[:2] == ["split-tunnel", "get"]:
                    return 0, SPLIT_GET_ON, ""
                if args[:2] == ["split-tunnel", "excluded-processes"]:
                    lines = ["Excluded processes: " + str(len(excluded_now))]
                    lines.extend(f"- pid: {p}" for p in sorted(excluded_now))
                    return 0, "\n".join(lines) + "\n", ""
                if args[:2] == ["split-tunnel", "remove-process"]:
                    excluded_now.discard(int(args[2]))
                    return 0, "", ""
                return 1, "", "unexpected"

            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": str(cache_dir)}), \
                 mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc), \
                 mock.patch.object(nymsplit, "sync_wrappers", return_value=[]):
                res = nymsplit.sync_excludes([str(a_bin)], proc_root=proc_root, legacy_names=["firefox"])

            self.assertTrue(res["ok"])
            self.assertEqual(excluded_now, {10})
            self.assertEqual(res["legacyRemoved"], [20])
            self.assertEqual(res["unmanagedExcluded"], [])

    def test_sync_excluded_processes_query_error_does_not_wipe_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp)
            state_file = cache_dir / "split-managed.json"
            state_file.write_text(json.dumps({"pids": {"500": "1234"}}), encoding="utf-8")

            def fake_vpnc(args, timeout=20):
                if args[:2] == ["split-tunnel", "get"]:
                    return 0, SPLIT_GET_ON, ""
                if args[:2] == ["split-tunnel", "excluded-processes"]:
                    return 1, "", "daemon error"
                return 1, "", "unexpected"

            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": str(cache_dir)}), \
                 mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc), \
                 mock.patch.object(nymsplit, "sync_wrappers", return_value=[]):
                res = nymsplit.sync_excludes([])

            self.assertFalse(res["ok"])
            self.assertEqual(json.loads(state_file.read_text(encoding="utf-8")), {"pids": {"500": "1234"}})

    def test_get_reports_excluded_pids_and_state_file(self):
        def fake_vpnc(args, timeout=20):
            if args[:2] == ["split-tunnel", "get"]:
                return 0, SPLIT_GET_ON, ""
            if args[:2] == ["split-tunnel", "excluded-processes"]:
                return 0, EXCLUDED_TWO, ""
            return 1, "", "unexpected"

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": tmp}), \
                 mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc):
                stdout = _run_main(["get"])
        payload = json.loads(stdout)
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["supported"])
        self.assertEqual(payload["excludedPids"], [4242, 4343])
        self.assertEqual(payload["excludedCount"], 2)
        self.assertFalse(payload["hasStateFile"])
        self.assertFalse(payload["legacyPending"])

    def test_legacy_pending_persists_across_syncs_and_get_until_cleared(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proc_root = root / "proc"
            cache_dir = root / "cache"
            brave_bin = root / "opt" / "brave"
            brave_bin.parent.mkdir(parents=True)
            brave_bin.write_text("", encoding="utf-8")
            _write_proc(proc_root, 103, "brave", str(brave_bin))

            excluded_now = {103}

            def fake_vpnc(args, timeout=20):
                if args[:2] == ["split-tunnel", "get"]:
                    return 0, SPLIT_GET_ON, ""
                if args[:2] == ["split-tunnel", "excluded-processes"]:
                    lines = ["Excluded processes: " + str(len(excluded_now))]
                    lines.extend(f"- pid: {p}" for p in sorted(excluded_now))
                    return 0, "\n".join(lines) + "\n", ""
                if args[:2] == ["split-tunnel", "clear-processes"]:
                    excluded_now.clear()
                    return 0, "", ""
                return 1, "", "unexpected"

            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": str(cache_dir)}), \
                 mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc), \
                 mock.patch.object(nymsplit, "sync_wrappers", return_value=[]):
                # First sync after upgrade (no state file): detects unmanaged PID 103
                res1 = nymsplit.sync_excludes([], proc_root=proc_root)
                self.assertTrue(res1["legacyStateDetected"])
                # Second sync (state file now exists): legacyStateDetected MUST persist
                res2 = nymsplit.sync_excludes([], proc_root=proc_root)
                self.assertTrue(res2["legacyStateDetected"])
                self.assertEqual(len(res2["unmanagedExcluded"]), 1)
                # split.py get also reports legacyPending=True
                get_out = json.loads(_run_main(["get"]))
                self.assertTrue(get_out["hasStateFile"])
                self.assertTrue(get_out["legacyPending"])
                # Explicit clear resolves legacyPending
                cleared = nymsplit.clear_excludes()
                self.assertTrue(cleared["ok"])
                self.assertFalse(cleared["legacyStateDetected"])
                get_after = json.loads(_run_main(["get"]))
                self.assertFalse(get_after["legacyPending"])

    def test_clear_excludes_reports_failure_and_keeps_state_when_daemon_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp)
            state_file = cache_dir / "split-managed.json"
            state_file.write_text(json.dumps({"pids": {"100": "1111"}, "legacyPending": True}), encoding="utf-8")

            def fake_vpnc_get_fail(args, timeout=20):
                return 1, "", "polkit denied"

            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": str(cache_dir)}), \
                 mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc_get_fail), \
                 mock.patch.object(nymsplit, "sync_wrappers", return_value=[]):
                res_get = nymsplit.clear_excludes()
            self.assertFalse(res_get["ok"])
            self.assertTrue(res_get["supported"])
            self.assertEqual(json.loads(state_file.read_text(encoding="utf-8")), {"pids": {"100": "1111"}, "legacyPending": True})

            def fake_vpnc_clear_and_list_fail(args, timeout=20):
                if args[:2] == ["split-tunnel", "get"]:
                    return 0, SPLIT_GET_ON, ""
                return 1, "", "daemon error"

            with mock.patch.dict(os.environ, {"OMARCHY_NYMVPN_CACHE": str(cache_dir)}), \
                 mock.patch.object(nymsplit, "run_vpnc", side_effect=fake_vpnc_clear_and_list_fail), \
                 mock.patch.object(nymsplit, "sync_wrappers", return_value=[]):
                res_both = nymsplit.clear_excludes()
            self.assertFalse(res_both["ok"])
            self.assertEqual(json.loads(state_file.read_text(encoding="utf-8")), {"pids": {"100": "1111"}, "legacyPending": True})

    def test_main_sync_passes_legacy_exclude_flags(self):
        with mock.patch.object(
            nymsplit,
            "sync_excludes",
            return_value={"ok": True, "supported": True, "names": [], "attached": []},
        ) as sync:
            stdout = _run_main(["sync", "--exclude", "/usr/bin/ssh", "--legacy-exclude", "firefox", "--legacy-exclude=steam"])
        sync.assert_called_once_with(["/usr/bin/ssh"], legacy_names=["firefox", "steam"])
        self.assertTrue(json.loads(stdout)["ok"])


def _run_main(argv, scan=None):
    code, stdout, stderr = _run_main_code(argv, scan=scan)
    if code != 0:
        raise AssertionError(f"main {argv!r} exited {code}: {stdout}{stderr}")
    return stdout


def _run_main_code(argv, scan=None):
    import io

    stdout = io.StringIO()
    stderr = io.StringIO()
    extra = {}
    if scan is not None:
        extra["scan_proc"] = mock.Mock(return_value=scan)
    with mock.patch.object(sys, "stdout", stdout), \
         mock.patch.object(sys, "stderr", stderr), \
         mock.patch.dict(os.environ, {}, clear=False):
        ctx = mock.patch.object(nymsplit, "scan_proc", extra["scan_proc"]) if scan is not None else mock.MagicMock()
        if scan is None:
            ctx = mock.MagicMock()
        with ctx:
            code = nymsplit.main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


if __name__ == "__main__":
    unittest.main()
