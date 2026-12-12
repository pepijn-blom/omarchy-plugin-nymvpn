import io
import json
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import account_rpc  # noqa: E402
import daemon_rpc  # noqa: E402


def _encode_varint_field(field: int, value: int) -> bytes:
    return account_rpc._encode_varint((field << 3) | 0) + account_rpc._encode_varint(value)


def _sample_get_config_response(
    *,
    fronting_mode: int = 1,
    loop_delay: int | None = 40,
    avg_delay: int | None = 15,
    msg_delay: int | None = 10,
    disable_poisson: bool = False,
    disable_bg: bool = True,
    min_mixnode: int | None = 75,
    min_gw: int | None = 80,
) -> bytes:
    mix_parts = []
    if loop_delay is not None:
        mix_parts.append(_encode_varint_field(1, loop_delay))
    if avg_delay is not None:
        mix_parts.append(_encode_varint_field(2, avg_delay))
    if msg_delay is not None:
        mix_parts.append(_encode_varint_field(3, msg_delay))
    if disable_poisson:
        mix_parts.append(_encode_varint_field(4, 1))
    if disable_bg:
        mix_parts.append(_encode_varint_field(5, 1))
    if min_mixnode is not None:
        mix_parts.append(_encode_varint_field(6, min_mixnode))
    if min_gw is not None:
        mix_parts.append(_encode_varint_field(7, min_gw))

    cfg_parts = [
        account_rpc._encode_len_field(25, b"".join(mix_parts)),
        _encode_varint_field(31, fronting_mode),
    ]
    return account_rpc._encode_len_field(1, b"".join(cfg_parts))


class DecodeTests(unittest.TestCase):
    def test_empty_payload_defaults(self):
        decoded = daemon_rpc.decode_config_extras(b"")
        self.assertEqual(decoded["frontingMode"], "onRetry")
        self.assertIsNone(decoded["mixnetTraffic"]["loopCoverDelay"])
        self.assertFalse(decoded["mixnetTraffic"]["disablePoissonRate"])

    def test_decodes_fronting_and_mixnet_fields(self):
        raw = _sample_get_config_response(
            fronting_mode=1,
            loop_delay=40,
            avg_delay=15,
            msg_delay=10,
            disable_poisson=True,
            disable_bg=True,
            min_mixnode=75,
            min_gw=80,
        )
        decoded = daemon_rpc.decode_config_extras(raw)
        self.assertEqual(decoded["frontingMode"], "always")
        mix = decoded["mixnetTraffic"]
        self.assertEqual(mix["loopCoverDelay"], 40)
        self.assertEqual(mix["averagePacketDelay"], 15)
        self.assertEqual(mix["messageSendingDelay"], 10)
        self.assertTrue(mix["disablePoissonRate"])
        self.assertTrue(mix["disableBackgroundCoverTraffic"])
        self.assertEqual(mix["minMixnodePerformance"], 75)
        self.assertEqual(mix["minGatewayMixnetPerformance"], 80)


class EncodeTests(unittest.TestCase):
    def test_encode_fronting_mode(self):
        self.assertEqual(daemon_rpc.decode_config_extras(b"")["frontingMode"], "onRetry")
        self.assertEqual(
            list(account_rpc._iter_fields(daemon_rpc.encode_fronting_mode_request("always"))),
            [(1, 1)],
        )
        self.assertEqual(
            list(account_rpc._iter_fields(daemon_rpc.encode_fronting_mode_request("onRetry"))),
            [(1, 0)],
        )
        self.assertEqual(
            list(account_rpc._iter_fields(daemon_rpc.encode_fronting_mode_request("off"))),
            [(1, 2)],
        )
        with self.assertRaises(ValueError):
            daemon_rpc.encode_fronting_mode_request("invalid")

    def test_encode_mixnet_validates_ranges(self):
        with self.assertRaises(ValueError):
            daemon_rpc.encode_mixnet_traffic_config({"loopCoverDelay": 201})
        with self.assertRaises(ValueError):
            daemon_rpc.encode_mixnet_traffic_config({"averagePacketDelay": 250})
        with self.assertRaises(ValueError):
            daemon_rpc.encode_mixnet_traffic_config({"messageSendingDelay": 4})
        with self.assertRaises(ValueError):
            daemon_rpc.encode_mixnet_traffic_config({"messageSendingDelay": 51})
        with self.assertRaises(ValueError):
            daemon_rpc.encode_mixnet_traffic_config({"averagePacketDelay": True})

        encoded = daemon_rpc.encode_mixnet_traffic_config(
            {
                "loopCoverDelay": 40,
                "averagePacketDelay": 0,
                "messageSendingDelay": 10,
                "disablePoissonRate": False,
                "disableBackgroundCoverTraffic": True,
                "minMixnodePerformance": 75,
            }
        )
        decoded = daemon_rpc.decode_mixnet_traffic(encoded)
        self.assertEqual(decoded["loopCoverDelay"], 40)
        self.assertEqual(decoded["averagePacketDelay"], 0)
        self.assertEqual(decoded["messageSendingDelay"], 10)
        self.assertFalse(decoded["disablePoissonRate"])
        self.assertTrue(decoded["disableBackgroundCoverTraffic"])
        self.assertEqual(decoded["minMixnodePerformance"], 75)


class SocketRoundTripTests(unittest.TestCase):
    def test_get_extras_and_set_fronting_over_socket(self):
        resp = _sample_get_config_response(fronting_mode=1)
        seen = {}
        with _FakeDaemon([resp, b""], seen=seen) as sock_path:
            extras = daemon_rpc.get_config_extras(sock_path)
            ok, err = daemon_rpc.set_fronting_mode("always", sock_path)
        self.assertEqual(extras["frontingMode"], "always")
        self.assertTrue(ok)
        self.assertEqual(err, "")
        self.assertEqual(len(seen["bodies"]), 2)
        self.assertEqual(list(account_rpc._iter_fields(seen["bodies"][1])), [(1, 1)])

    def test_set_mixnet_preserves_performance_thresholds_and_restore(self):
        resp = _sample_get_config_response(
            fronting_mode=0,
            loop_delay=40,
            avg_delay=15,
            msg_delay=10,
            disable_poisson=True,
            disable_bg=True,
            min_mixnode=75,
            min_gw=80,
        )
        seen = {}
        with _FakeDaemon([resp, b""], seen=seen) as sock_path:
            ok, err = daemon_rpc.set_mixnet_traffic({"restore": True}, sock_path)
        self.assertTrue(ok)
        self.assertEqual(err, "")
        sent_mix = daemon_rpc.decode_mixnet_traffic(seen["bodies"][1])
        self.assertIsNone(sent_mix["loopCoverDelay"])
        self.assertIsNone(sent_mix["averagePacketDelay"])
        self.assertIsNone(sent_mix["messageSendingDelay"])
        self.assertFalse(sent_mix["disablePoissonRate"])
        self.assertFalse(sent_mix["disableBackgroundCoverTraffic"])
        self.assertEqual(sent_mix["minMixnodePerformance"], 75)
        self.assertEqual(sent_mix["minGatewayMixnetPerformance"], 80)


class MainTests(unittest.TestCase):
    def test_main_get_extras(self):
        stdout = io.StringIO()
        with mock.patch.object(
            daemon_rpc,
            "get_config_extras",
            return_value={"frontingMode": "always", "mixnetTraffic": {}},
        ), mock.patch.object(sys, "stdout", stdout):
            code = daemon_rpc.main(["get-extras"])
        self.assertEqual(code, 0)
        payload = json.loads(stdout.getvalue())
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["frontingMode"], "always")

    def test_main_set_mixnet_restore(self):
        stdout = io.StringIO()
        with mock.patch.object(
            daemon_rpc,
            "set_mixnet_traffic",
            return_value=(True, ""),
        ) as fn, mock.patch.object(sys, "stdout", stdout):
            code = daemon_rpc.main(["set-mixnet", "--restore"])
        self.assertEqual(code, 0)
        fn.assert_called_once_with({"restore": True})


class _FakeDaemon:
    def __init__(self, responses: list[bytes], seen: dict | None = None) -> None:
        self.responses = list(responses)
        self.seen = seen if seen is not None else {}
        self.seen.setdefault("bodies", [])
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
            for resp in self.responses:
                try:
                    conn, _addr = srv.accept()
                except OSError:
                    break
                conn.settimeout(5)
                try:
                    conn.recv(1)
                    conn.sendall(b"\x01")
                    _recv(conn, 24)
                    _read_frame(conn)
                    conn.sendall(account_rpc._frame(0x4, 0, 0))
                    blobs = bytearray()
                    while True:
                        kind, flags, _stream, payload = _read_frame(conn)
                        if kind == 0:
                            blobs += payload
                        if kind == 0 and flags & 0x1:
                            break
                    raw = bytes(blobs)
                    body = raw[5:] if len(raw) >= 5 else b""
                    self.seen["bodies"].append(body)
                    conn.sendall(account_rpc._frame(0x1, 0x4, 1, bytes([0x88])))
                    msg = b"\x00" + len(resp).to_bytes(4, "big") + resp
                    conn.sendall(account_rpc._frame(0x0, 0, 1, msg))
                    trailers = account_rpc._literal("grpc-status", "0")
                    conn.sendall(account_rpc._frame(0x1, 0x5, 1, trailers))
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
