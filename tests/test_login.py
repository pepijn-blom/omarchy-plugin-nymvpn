import io
import json
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import account_rpc  # noqa: E402
import login as nymlogin  # noqa: E402

# Fake words only — not a BIP39 phrase.
TWELVE = b"alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima"
TWENTY_FOUR = TWELVE + b" " + TWELVE


class NormalizeTests(unittest.TestCase):
    def test_collapses_whitespace_and_lowercases(self):
        raw = b"  Alpha   BRAVO\tCharlie  "
        self.assertEqual(nymlogin.normalize_phrase(raw), b"alpha bravo charlie")


class ShapeTests(unittest.TestCase):
    def test_twelve_words_ok(self):
        self.assertTrue(nymlogin.is_mnemonic_shape(TWELVE))

    def test_twenty_four_words_ok(self):
        self.assertTrue(nymlogin.is_mnemonic_shape(TWENTY_FOUR))

    def test_wrong_count_rejected(self):
        self.assertFalse(nymlogin.is_mnemonic_shape(b"alpha bravo charlie"))
        eleven = b" ".join([b"alpha"] * 11)
        thirteen = b" ".join([b"alpha"] * 13)
        self.assertFalse(nymlogin.is_mnemonic_shape(eleven))
        self.assertFalse(nymlogin.is_mnemonic_shape(thirteen))

    def test_non_letters_rejected(self):
        words = TWELVE.split()
        words[0] = b"alpha1"
        self.assertFalse(nymlogin.is_mnemonic_shape(b" ".join(words)))


class SanitizeTests(unittest.TestCase):
    def test_strips_full_phrase_only(self):
        raw = "Failed: " + TWELVE.decode() + " and also alpha is fine"
        out = nymlogin.sanitize_output(raw, TWELVE)
        self.assertNotIn(TWELVE.decode(), out)
        self.assertIn("alpha is fine", out)

    def test_empty_phrase_returns_text(self):
        self.assertEqual(nymlogin.sanitize_output("ok", b""), "ok")


class WipeTests(unittest.TestCase):
    def test_wipe_clears_buffer(self):
        buf = bytearray(b"secret-bytes")
        nymlogin.wipe(buf)
        self.assertEqual(bytes(buf), b"")


class ClassifyErrorTests(unittest.TestCase):
    def test_invalid_mnemonic_message(self):
        self.assertEqual(
            nymlogin.classify_error("Failed to set account: InvalidMnemonic(bad word)"),
            "Invalid recovery phrase",
        )

    def test_generic_failure(self):
        self.assertEqual(
            nymlogin.classify_error("daemon unavailable"),
            "Could not save account",
        )


class MainArgvTests(unittest.TestCase):
    def test_rejects_extra_argv_without_echoing_it(self):
        stderr = io.StringIO()
        with mock.patch.object(sys, "stderr", stderr):
            code = nymlogin.main(["alpha", "bravo"])
        self.assertEqual(code, 2)
        message = stderr.getvalue()
        self.assertIn("stdin only", message.lower())
        self.assertNotIn("alpha", message)
        self.assertNotIn("bravo", message)


class MainStdinTests(unittest.TestCase):
    def test_invalid_shape_does_not_spawn_vpnc(self):
        with mock.patch.object(nymlogin, "run_account_set") as run:
            code, stdout, _stderr = _run_main(b"only three words here\n")
        run.assert_not_called()
        self.assertEqual(code, 1)
        payload = json.loads(stdout)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"], "Invalid recovery phrase")
        self.assertNotIn("only three words", stdout)

    def test_success_returns_ok_without_phrase(self):
        with mock.patch.object(
            nymlogin, "run_account_set", return_value=(0, "Your account has been set", "")
        ) as run:
            code, stdout, _stderr = _run_main(TWELVE + b"\n")
        run.assert_called_once_with(TWELVE)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout), {"ok": True})
        self.assertNotIn("alpha", stdout)

    def test_vpnc_invalid_mnemonic_is_generic(self):
        leaked = "Failed to set account: InvalidMnemonic " + TWELVE.decode()
        with mock.patch.object(
            nymlogin, "run_account_set", return_value=(1, "", leaked)
        ):
            code, stdout, _stderr = _run_main(TWELVE + b"\n")
        self.assertEqual(code, 1)
        payload = json.loads(stdout)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"], "Invalid recovery phrase")
        self.assertNotIn(TWELVE.decode(), stdout)

    def test_vpnc_other_failure_preserves_detail(self):
        with mock.patch.object(
            nymlogin, "run_account_set", return_value=(1, "", "daemon down")
        ):
            code, stdout, _stderr = _run_main(TWELVE + b"\n")
        self.assertEqual(code, 1)
        payload = json.loads(stdout)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"], "Could not save account")
        self.assertEqual(payload["detail"], "daemon down")

    def test_structured_failure_emits_kind_error_and_sanitized_detail(self):
        leaked = {
            "ok": False,
            "kind": "storage",
            "error": "Failed to store account locally",
            "detail": "write failed near alpha bravo charlie n1wlmrpa7ts7znz7nxvmxevaw65796cr6q6pht69",
        }
        with mock.patch.object(nymlogin, "run_account_set", return_value=leaked):
            code, stdout, _stderr = _run_main(TWELVE + b"\n")
        self.assertEqual(code, 1)
        payload = json.loads(stdout)
        self.assertEqual(payload["kind"], "storage")
        self.assertEqual(payload["error"], "Failed to store account locally")
        self.assertEqual(payload["detail"], "")
        self.assertNotIn("alpha", stdout)
        self.assertNotIn("n1wlmrpa7ts7znz7nxvmxevaw65796cr6q6pht69", stdout)

    def test_structured_already_signed_in_error(self):
        res = {
            "ok": False,
            "kind": "already_signed_in",
            "error": "Already signed in",
            "detail": "Log out first to switch accounts",
        }
        with mock.patch.object(nymlogin, "run_account_set", return_value=res):
            code, stdout, _stderr = _run_main(TWELVE + b"\n")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(stdout), res)

    def test_empty_stdin_does_not_spawn_vpnc(self):
        with mock.patch.object(nymlogin, "run_account_set") as run:
            code, stdout, _stderr = _run_main(b"")
        run.assert_not_called()
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(stdout)["error"], "Invalid recovery phrase")


class ScriptInvocationTests(unittest.TestCase):
    def test_cli_args_are_rejected_and_not_echoed(self):
        completed = subprocess.run(
            [sys.executable, str(ROOT / "login.py"), "alpha", "bravo"],
            capture_output=True,
            text=True,
            input="ignored\n",
        )
        self.assertEqual(completed.returncode, 2)
        self.assertNotIn("alpha", completed.stdout)
        self.assertNotIn("bravo", completed.stdout)
        self.assertNotIn("alpha", completed.stderr)
        self.assertNotIn("bravo", completed.stderr)
        self.assertIn("stdin only", completed.stderr.lower())


def _run_main(stdin_bytes):
    stdin = io.BytesIO(stdin_bytes)
    stdout = io.StringIO()
    stderr = io.StringIO()
    with mock.patch.object(sys, "stdin", mock.Mock(buffer=stdin)), \
         mock.patch.object(sys, "stdout", stdout), \
         mock.patch.object(sys, "stderr", stderr):
        code = nymlogin.main([])
    return code, stdout.getvalue(), stderr.getvalue()


class SocketStoreTests(unittest.TestCase):
    def test_login_helper_never_spawns_a_process(self):
        source = (ROOT / "login.py").read_text(encoding="utf-8")
        self.assertNotIn("Popen", source)
        self.assertNotIn("subprocess", source)

    def test_phrase_is_not_in_this_process_cmdline(self):
        seen = {}
        with self._server(seen=seen) as path:
            code, out, err = account_rpc.store_account(TWELVE, path)
        self.assertEqual((code, out, err), (0, "", ""))
        self.assertIn(TWELVE, seen["body"])
        self.assertNotIn(TWELVE, Path("/proc/self/cmdline").read_bytes())

    def test_rejected_phrase_is_a_fixed_message(self):
        detail = account_rpc._encode_len_field(10, TWELVE)
        body = account_rpc._encode_len_field(1, detail)
        with self._server(body=body) as path:
            code, out, err = account_rpc.store_account(TWELVE, path)
        self.assertEqual(code, 1)
        self.assertEqual(err, "Invalid recovery phrase")
        self.assertNotIn(TWELVE.decode(), out)
        self.assertNotIn(TWELVE.decode(), err)

    def test_real_2026_18_invalid_checksum_payload(self):
        # Captured live from nym-vpnd 2026.18 using dummy invalid phrase (abandon x12).
        body = bytes.fromhex(
            "0a264a24746865206d6e656d6f6e69632068617320616e20696e76616c696420636865636b73756d"
        )
        with self._server(body=body) as path:
            res = account_rpc.store_account_result(TWELVE, path)
        self.assertFalse(res["ok"])
        self.assertEqual(res["kind"], "invalid_phrase")
        self.assertEqual(res["error"], "Invalid recovery phrase")
        self.assertEqual(res["detail"], "the mnemonic has an invalid checksum")

    def test_auth_refusal_does_not_send_the_phrase(self):
        seen = {}
        with self._server(auth=b"\x02", seen=seen) as path:
            res = account_rpc.store_account_result(TWELVE, path)
        self.assertFalse(res["ok"])
        self.assertEqual(res["kind"], "permission_denied")
        self.assertEqual(res["error"], "Daemon refused access")
        self.assertIn("polkit", res["detail"].lower())
        self.assertIn("nym-vpn", res["detail"].lower())
        self.assertNotIn(TWELVE, seen.get("received", b""))

    def test_handshake_close_reports_permission_denied(self):
        with self._server(close_on_auth=True) as path:
            res = account_rpc.store_account_result(TWELVE, path)
        self.assertFalse(res["ok"])
        self.assertEqual(res["kind"], "permission_denied")
        self.assertEqual(res["error"], "Daemon refused access")

    def test_run_account_set_does_not_call_popen(self):
        with self._server() as path, \
             mock.patch.object(account_rpc, "socket_path", return_value=path), \
             mock.patch.object(subprocess, "Popen", side_effect=AssertionError("spawned")):
            res = nymlogin.run_account_set(TWELVE)
        self.assertEqual(res, {"ok": True})

    def test_missing_socket_reports_daemon_not_running(self):
        missing = str(Path(tempfile.gettempdir()) / "nonexistent-nym-vpn-test.sock")
        res = account_rpc.store_account_result(TWELVE, missing)
        self.assertFalse(res["ok"])
        self.assertEqual(res["kind"], "daemon_unavailable")
        self.assertEqual(res["error"], "NymVPN daemon isn't running")

    def test_socket_exceptions_map_to_distinct_kinds(self):
        cases = [
            (ConnectionRefusedError("refused"), "daemon_unavailable", "NymVPN daemon isn't running"),
            (PermissionError("denied"), "permission_denied", "Daemon refused access"),
            (TimeoutError("timed out"), "timeout", "Daemon didn't respond"),
            (ConnectionError("daemon closed the RPC (GOAWAY 2)"), "connection_error", "Connection to daemon dropped"),
            (ValueError("bad frame"), "unexpected_reply", "Unexpected daemon reply"),
            (OSError("broken pipe"), "socket_error", "Socket error"),
        ]
        for exc, kind, error in cases:
            with self.subTest(kind=kind), mock.patch.object(account_rpc, "grpc_unary", side_effect=exc):
                res = account_rpc.store_account_result(TWELVE, "/tmp/unused.sock")
            self.assertFalse(res["ok"])
            self.assertEqual(res["kind"], kind)
            self.assertEqual(res["error"], error)

    def test_trailers_only_grpc_errors_preserve_status_and_message(self):
        cases = [
            ("12", "method%20not%20found", "grpc_error", "Daemon request failed (UNIMPLEMENTED)", "method not found"),
            ("7", "polkit%20denied", "permission_denied", "Daemon refused access", "polkit denied"),
            ("16", "auth%20required", "permission_denied", "Daemon refused access", "auth required"),
            ("14", "daemon%20starting", "daemon_unavailable", "NymVPN daemon unavailable", "daemon starting"),
            ("4", "slow%20backend", "timeout", "Daemon didn't respond", "slow backend"),
            ("6", "already%20exists", "already_signed_in", "Already signed in", "already exists"),
            ("13", "boom%20internal", "grpc_error", "Daemon request failed (INTERNAL)", "boom internal"),
        ]
        for status, raw_msg, kind, error, detail in cases:
            with self.subTest(status=status), \
                 self._server(trailers=[("grpc-status", status), ("grpc-message", raw_msg)], trailers_only=True) as path:
                res = account_rpc.store_account_result(TWELVE, path)
            self.assertFalse(res["ok"])
            self.assertEqual(res["kind"], kind)
            self.assertEqual(res["error"], error)
            self.assertEqual(res["detail"], detail)

    def test_goaway_and_rst_stream_include_error_codes(self):
        with self._server(raw_frame=(0x7, 0, 0, b"\x00\x00\x00\x01\x00\x00\x00\x02")) as path:
            res = account_rpc.store_account_result(TWELVE, path)
        self.assertEqual(res["kind"], "connection_error")
        self.assertIn("GOAWAY 2", res["detail"])

        with self._server(raw_frame=(0x3, 0, 1, b"\x00\x00\x00\x07")) as path:
            res = account_rpc.store_account_result(TWELVE, path)
        self.assertEqual(res["kind"], "connection_error")
        self.assertIn("RST_STREAM 7", res["detail"])

    def test_compressed_body_reports_unexpected_reply(self):
        with self._server(compress_flag=1, body=b"abc") as path:
            res = account_rpc.store_account_result(TWELVE, path)
        self.assertEqual(res["kind"], "unexpected_reply")
        self.assertIn("compressed", res["detail"])

    def test_empty_body_with_ok_status_reports_connection_error(self):
        with self._server(skip_data=True, trailers=[("grpc-status", "0")]) as path:
            res = account_rpc.store_account_result(TWELVE, path)
        self.assertEqual(res["kind"], "connection_error")
        self.assertIn("empty", res["detail"])

    def test_malformed_protobuf_reports_unexpected_reply(self):
        # Wire type 3 (StartGroup) is unsupported by _iter_fields -> ValueError
        with self._server(body=b"\x0b") as path:
            res = account_rpc.store_account_result(TWELVE, path)
        self.assertEqual(res["kind"], "unexpected_reply")

    def test_account_error_variants_classified_by_name_and_fallback(self):
        def wrap(sub_field: int, sub_val: bytes | int) -> bytes:
            if isinstance(sub_val, int):
                inner = account_rpc._encode_varint((sub_field << 3) | 0) + account_rpc._encode_varint(sub_val)
            else:
                inner = account_rpc._encode_len_field(sub_field, sub_val)
            return account_rpc._encode_len_field(1, inner)

        cases = [
            (wrap(6, b"ExistingAccount: already logged in"), "already_signed_in", "Already signed in"),
            (wrap(6, b"MnemonicAlreadyStored"), "already_signed_in", "Already signed in"),
            (wrap(15, b"invalid mnemonic word"), "invalid_phrase", "Invalid recovery phrase"),
            (wrap(9, b""), "invalid_phrase", "Invalid recovery phrase"),
            (wrap(10, 1), "invalid_phrase", "Invalid recovery phrase"),
            (wrap(7, b"Offline: no internet"), "offline", "You appear to be offline"),
            (wrap(12, b"RateLimited: too many requests"), "rate_limited", "Rate limited by Nym API"),
            (wrap(1, b"Storage WriteError: disk full"), "storage", "Failed to store account locally"),
            (wrap(2, account_rpc._encode_len_field(1, b"VpnApi 503 unavailable")), "api", "Nym API error"),
            (wrap(4, b"NyxdConnectionFailure"), "api", "Nym API error"),
            (wrap(22, b"Unexpected custom reason"), "daemon_rejected", "Daemon rejected account"),
            (wrap(22, 1), "daemon_rejected", "Daemon rejected account"),
        ]
        for payload, kind, error in cases:
            with self.subTest(kind=kind, payload=payload.hex()):
                decoded = account_rpc.decode_account_error(payload, TWELVE)
                self.assertEqual(decoded["kind"], kind)
                self.assertEqual(decoded["error"], error)
        self.assertEqual(account_rpc.decode_account_error(wrap(22, 1), TWELVE)["detail"], "error field 22")

    def test_unknown_error_upgrades_to_already_signed_in_when_account_stored(self):
        err_body = account_rpc._encode_len_field(1, account_rpc._encode_len_field(22, b"cannot overwrite"))
        stored_body = account_rpc._encode_varint((1 << 3) | 0) + account_rpc._encode_varint(1)
        with self._server(responses=[err_body, stored_body]) as path:
            res = account_rpc.store_account_result(TWELVE, path)
        self.assertEqual(res["kind"], "already_signed_in")
        self.assertEqual(res["error"], "Already signed in")
        self.assertEqual(res["detail"], "cannot overwrite")

    def test_invalid_phrase_does_not_upgrade_even_when_account_stored(self):
        err_body = bytes.fromhex(
            "0a264a24746865206d6e656d6f6e69632068617320616e20696e76616c696420636865636b73756d"
        )
        stored_body = account_rpc._encode_varint((1 << 3) | 0) + account_rpc._encode_varint(1)
        with self._server(responses=[err_body, stored_body]) as path:
            res = account_rpc.store_account_result(TWELVE, path)
        self.assertEqual(res["kind"], "invalid_phrase")
        self.assertEqual(res["error"], "Invalid recovery phrase")

    def test_is_account_stored_states(self):
        true_body = account_rpc._encode_varint((1 << 3) | 0) + account_rpc._encode_varint(1)
        false_body = account_rpc._encode_varint((1 << 3) | 0) + account_rpc._encode_varint(0)
        with self._server(body=true_body) as path:
            self.assertIs(account_rpc.is_account_stored(path), True)
        with self._server(body=false_body) as path:
            self.assertIs(account_rpc.is_account_stored(path), False)
        with self._server(body=b"") as path:
            self.assertIs(account_rpc.is_account_stored(path), False)
        with self._server(trailers=[("grpc-status", "14")], trailers_only=True) as path:
            self.assertIsNone(account_rpc.is_account_stored(path))
        self.assertIsNone(account_rpc.is_account_stored("/tmp/does-not-exist-nym.sock"))

    def test_sanitize_detail_leak_protections(self):
        # Full phrase stripped (case-insensitive)
        self.assertEqual(
            account_rpc.sanitize_detail(f"bad {TWELVE.decode().upper()}!", TWELVE),
            "bad !",
        )
        # Any 3 consecutive words (even with punctuation) drop entire detail
        self.assertEqual(
            account_rpc.sanitize_detail("error near delta, echo; foxtrot in input", TWELVE),
            "",
        )
        # Account address redacted
        self.assertEqual(
            account_rpc.sanitize_detail("acct n1vqkyeuuw24yfdh54d3qz3dcpa0vd6m9puja2g0 err", TWELVE),
            "acct n1… err",
        )
        # Control chars collapsed
        self.assertEqual(
            account_rpc.sanitize_detail("line1\x00\n\t  line2", TWELVE),
            "line1 line2",
        )
        # Truncated to MAX_DETAIL_LEN
        long_msg = "x" * 350
        cleaned = account_rpc.sanitize_detail(long_msg, TWELVE)
        self.assertEqual(len(cleaned), account_rpc.MAX_DETAIL_LEN)
        self.assertTrue(cleaned.endswith("…"))
        # Normal unrelated text preserved
        self.assertEqual(
            account_rpc.sanitize_detail("the mnemonic has an invalid checksum", TWELVE),
            "the mnemonic has an invalid checksum",
        )

    def _server(self, **kwargs):
        return _FakeDaemon(**kwargs)


class _FakeDaemon:
    def __init__(
        self,
        body: bytes = b"",
        auth: bytes = b"\x01",
        seen: dict | None = None,
        trailers: list[tuple[str, str]] | None = None,
        trailers_only: bool = False,
        close_on_auth: bool = False,
        raw_frame: tuple[int, int, int, bytes] | None = None,
        compress_flag: int = 0,
        skip_data: bool = False,
        responses: list[bytes] | None = None,
    ) -> None:
        self.responses = list(responses) if responses is not None else [body]
        self.auth = auth
        self.seen = seen if seen is not None else {}
        self.trailers = trailers if trailers is not None else [("grpc-status", "0")]
        self.trailers_only = trailers_only
        self.close_on_auth = close_on_auth
        self.raw_frame = raw_frame
        self.compress_flag = compress_flag
        self.skip_data = skip_data
        self._tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self._tmp.name) / "nym-vpn.sock")
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._ready = threading.Event()

    def __enter__(self) -> str:
        self._thread.start()
        self._ready.wait(2)
        return self.path

    def __exit__(self, *args) -> None:
        self._thread.join(3)
        self._tmp.cleanup()

    def _run(self) -> None:
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(self.path)
        srv.listen(4)
        srv.settimeout(5)
        self._ready.set()
        try:
            for resp_body in self.responses:
                try:
                    conn, _addr = srv.accept()
                except OSError:
                    break
                conn.settimeout(5)
                try:
                    query = conn.recv(1)
                    self.seen["received"] = query
                    if self.close_on_auth:
                        continue
                    conn.sendall(self.auth)
                    if self.auth != b"\x01":
                        continue
                    preface = _recv(conn, 24)
                    self.seen["received"] += preface
                    _read_frame(conn)
                    conn.sendall(account_rpc._frame(0x4, 0, 0))
                    blobs = bytearray()
                    while True:
                        kind, flags, _stream, payload = _read_frame(conn)
                        blobs += payload
                        if kind == 0 and flags & 0x1:
                            break
                    self.seen["received"] += bytes(blobs)
                    self.seen["body"] = bytes(blobs)
                    if self.raw_frame is not None:
                        fk, ff, fs, fp = self.raw_frame
                        conn.sendall(account_rpc._frame(fk, ff, fs, fp))
                        continue
                    trailer_block = b"".join(
                        account_rpc._literal(name, value) for name, value in self.trailers
                    )
                    if self.trailers_only:
                        conn.sendall(account_rpc._frame(0x1, 0x5, 1, trailer_block))
                        continue
                    conn.sendall(account_rpc._frame(0x1, 0x4, 1, bytes([0x88])))
                    if not self.skip_data:
                        message = bytes([self.compress_flag]) + len(resp_body).to_bytes(4, "big") + resp_body
                        conn.sendall(account_rpc._frame(0x0, 0, 1, message))
                    conn.sendall(account_rpc._frame(0x1, 0x5, 1, trailer_block))
                finally:
                    conn.close()
        finally:
            srv.close()


def _recv(sock: socket.socket, size: int) -> bytes:
    buf = bytearray()
    while len(buf) < size:
        chunk = sock.recv(size - len(buf))
        if not chunk:
            break
        buf += chunk
    return bytes(buf)


def _read_frame(sock: socket.socket):
    header = _recv(sock, 9)
    length = int.from_bytes(header[:3], "big")
    kind, flags = header[3], header[4]
    payload = _recv(sock, length) if length else b""
    return kind, flags, 0, payload


if __name__ == "__main__":
    unittest.main()
