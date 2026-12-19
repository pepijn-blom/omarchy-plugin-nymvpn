"""Store a Nym account over the nym-vpnd unix socket.

The recovery phrase is written only into the gRPC request body. It is never
placed in a process argument, so it does not appear in /proc/<pid>/cmdline.
"""

from __future__ import annotations

import os
import re
import socket
import urllib.parse
from pathlib import Path
from typing import Any

SOCKET_CANDIDATES = ("/var/run/nym-vpn.sock", "/run/nym-vpn.sock")
RPC_TIMEOUT_SEC = 30
CHECK_TIMEOUT_SEC = 5
MAX_DETAIL_LEN = 200
STORE_ACCOUNT = "/nym_vpn_service.NymVpnService/StoreAccount"
IS_ACCOUNT_STORED = "/nym_vpn_service.NymVpnService/IsAccountStored"

ACCOUNT_ID_RE = re.compile(r"n1[0-9a-z]{20,}", re.IGNORECASE)
WORD_TOKEN_RE = re.compile(r"[a-z]+")
CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")

GRPC_STATUS_NAMES = {
    "1": "CANCELLED",
    "2": "UNKNOWN",
    "3": "INVALID_ARGUMENT",
    "4": "DEADLINE_EXCEEDED",
    "5": "NOT_FOUND",
    "6": "ALREADY_EXISTS",
    "7": "PERMISSION_DENIED",
    "8": "RESOURCE_EXHAUSTED",
    "9": "FAILED_PRECONDITION",
    "10": "ABORTED",
    "11": "OUT_OF_RANGE",
    "12": "UNIMPLEMENTED",
    "13": "INTERNAL",
    "14": "UNAVAILABLE",
    "15": "DATA_LOSS",
    "16": "UNAUTHENTICATED",
}

AUTH_REFUSED_DETAIL = "Install the polkit rule or join the nym-vpn group"
ALREADY_SIGNED_IN_DETAIL = "Log out first to switch accounts"

# HPACK Huffman code lengths, RFC 7541 Appendix B, symbols 0..256 (256 is EOS).
_HUFFMAN_LENGTHS = bytes.fromhex(
    "0d171c1c1c1c1c1c1c181e1c1c1e1c1c1c1c1c1c1c1c1e1c1c1c1c1c1c1c1c1c"
    "060a0a0c0d06080b0a0a080b080606060505050606060606060607080f060c0a"
    "0d06070707070707070707070707070707070707070707070807080d130d0e06"
    "0f05060506050606060507070606060506070605050607070707070f0b0e0d1c"
    "1416141416161617161717171717181718181617181717171715161716171718"
    "1615141616171715171616181516171715151615171617171416161617161617"
    "1a1a1413161716191a1a1a1b1b1a181913151a1b1b1a1b1815151a1a1c1b1b1b"
    "14181415161515171616191918181a171a1b1a1a1b1b1b1b1b1c1b1b1b1b1b1a1e"
)

# RFC 7541 Appendix A. Index 0 is unused.
_STATIC = [
    ("", ""),
    (":authority", ""),
    (":method", "GET"),
    (":method", "POST"),
    (":path", "/"),
    (":path", "/index.html"),
    (":scheme", "http"),
    (":scheme", "https"),
    (":status", "200"),
    (":status", "204"),
    (":status", "206"),
    (":status", "304"),
    (":status", "400"),
    (":status", "404"),
    (":status", "500"),
    ("accept-charset", ""),
    ("accept-encoding", "gzip, deflate"),
    ("accept-language", ""),
    ("accept-ranges", ""),
    ("accept", ""),
    ("access-control-allow-origin", ""),
    ("age", ""),
    ("allow", ""),
    ("authorization", ""),
    ("cache-control", ""),
    ("content-disposition", ""),
    ("content-encoding", ""),
    ("content-language", ""),
    ("content-length", ""),
    ("content-location", ""),
    ("content-range", ""),
    ("content-type", ""),
    ("cookie", ""),
    ("date", ""),
    ("etag", ""),
    ("expect", ""),
    ("expires", ""),
    ("from", ""),
    ("host", ""),
    ("if-match", ""),
    ("if-modified-since", ""),
    ("if-none-match", ""),
    ("if-range", ""),
    ("if-unmodified-since", ""),
    ("last-modified", ""),
    ("link", ""),
    ("location", ""),
    ("max-forwards", ""),
    ("proxy-authenticate", ""),
    ("proxy-authorization", ""),
    ("range", ""),
    ("referer", ""),
    ("refresh", ""),
    ("retry-after", ""),
    ("server", ""),
    ("set-cookie", ""),
    ("strict-transport-security", ""),
    ("transfer-encoding", ""),
    ("user-agent", ""),
    ("vary", ""),
    ("via", ""),
    ("www-authenticate", ""),
]


def _huffman_table() -> dict[tuple[int, int], int]:
    lengths = _HUFFMAN_LENGTHS
    order = sorted(range(len(lengths)), key=lambda i: (lengths[i], i))
    table: dict[tuple[int, int], int] = {}
    code = 0
    prev = int(lengths[order[0]])
    for n, symbol in enumerate(order):
        length = int(lengths[symbol])
        if n:
            code <<= length - prev
        table[(code, length)] = symbol
        code += 1
        prev = length
    return table


_HUFFMAN = _huffman_table()


def _huffman_decode(raw: bytes) -> bytes:
    out = bytearray()
    acc = 0
    nbits = 0
    for byte in raw:
        for shift in range(7, -1, -1):
            acc = (acc << 1) | ((byte >> shift) & 1)
            nbits += 1
            symbol = _HUFFMAN.get((acc, nbits))
            if symbol is None:
                if nbits > 30:
                    raise ValueError("bad huffman")
                continue
            if symbol == 256:
                raise ValueError("huffman eos")
            out.append(symbol)
            acc = 0
            nbits = 0
    if nbits >= 8 or (nbits and acc != (1 << nbits) - 1):
        raise ValueError("bad huffman padding")
    return bytes(out)


def _read_int(buf: bytes, index: int, prefix: int) -> tuple[int, int]:
    mask = (1 << prefix) - 1
    value = buf[index] & mask
    index += 1
    if value < mask:
        return value, index
    shift = 0
    while True:
        byte = buf[index]
        index += 1
        value += (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, index
        shift += 7


def _read_string(buf: bytes, index: int) -> tuple[str, int]:
    huffman = bool(buf[index] & 0x80)
    length, index = _read_int(buf, index, 7)
    raw = buf[index : index + length]
    index += length
    if huffman:
        raw = _huffman_decode(raw)
    return raw.decode("utf-8", "replace"), index


class _HeaderTable:
    def __init__(self) -> None:
        self.dynamic: list[tuple[str, str]] = []
        self.max_size = 4096

    def get(self, index: int) -> tuple[str, str]:
        if 1 <= index < len(_STATIC):
            return _STATIC[index]
        return self.dynamic[index - len(_STATIC)]

    def add(self, name: str, value: str) -> None:
        size = len(name.encode()) + len(value.encode()) + 32
        if size > self.max_size:
            self.dynamic.clear()
            return
        self.dynamic.insert(0, (name, value))
        while self._size() > self.max_size and self.dynamic:
            self.dynamic.pop()

    def _size(self) -> int:
        return sum(len(n.encode()) + len(v.encode()) + 32 for n, v in self.dynamic)


def decode_header_block(buf: bytes) -> list[tuple[str, str]]:
    table = _HeaderTable()
    headers: list[tuple[str, str]] = []
    index = 0
    while index < len(buf):
        byte = buf[index]
        if byte & 0x80:
            idx, index = _read_int(buf, index, 7)
            headers.append(table.get(idx))
        elif byte & 0x40:
            idx, index = _read_int(buf, index, 6)
            if idx:
                name = table.get(idx)[0]
            else:
                name, index = _read_string(buf, index)
            value, index = _read_string(buf, index)
            headers.append((name, value))
            table.add(name, value)
        elif byte & 0x20:
            size, index = _read_int(buf, index, 5)
            table.max_size = size
            while table._size() > table.max_size and table.dynamic:
                table.dynamic.pop()
        else:
            idx, index = _read_int(buf, index, 4)
            if idx:
                name = table.get(idx)[0]
            else:
                name, index = _read_string(buf, index)
            value, index = _read_string(buf, index)
            headers.append((name, value))
    return headers


def _literal(name: str, value: str) -> bytes:
    raw_name = name.encode()
    raw_value = value.encode()
    return bytes([0x00, len(raw_name)]) + raw_name + bytes([len(raw_value)]) + raw_value


def _frame(kind: int, flags: int, stream: int, payload: bytes = b"") -> bytes:
    return (
        len(payload).to_bytes(3, "big")
        + bytes([kind, flags])
        + stream.to_bytes(4, "big")
        + payload
    )


def _recv_exact(sock: socket.socket, size: int) -> bytes:
    buf = bytearray()
    while len(buf) < size:
        chunk = sock.recv(size - len(buf))
        if not chunk:
            raise ConnectionError("daemon closed the socket")
        buf += chunk
    return bytes(buf)


def _read_frame(sock: socket.socket) -> tuple[int, int, int, bytes]:
    header = _recv_exact(sock, 9)
    length = int.from_bytes(header[:3], "big")
    kind, flags = header[3], header[4]
    stream = int.from_bytes(header[5:], "big") & 0x7FFFFFFF
    payload = _recv_exact(sock, length) if length else b""
    return kind, flags, stream, payload


def _strip_header_payload(flags: int, payload: bytes) -> bytes:
    index = 0
    if flags & 0x08:
        if not payload:
            raise ValueError("malformed padded header frame")
        pad = payload[0]
        index = 1
        if pad > len(payload) - 1:
            raise ValueError("malformed header frame padding")
        payload = payload[: len(payload) - pad]
    if flags & 0x20:
        if index + 5 > len(payload):
            raise ValueError("malformed priority header frame")
        index += 5
    return payload[index:]


def _encode_varint(value: int) -> bytes:
    out = bytearray()
    while value > 0x7F:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)


def _encode_len_field(field: int, payload: bytes) -> bytes:
    return _encode_varint((field << 3) | 2) + _encode_varint(len(payload)) + payload


def encode_store_account(mnemonic: bytes) -> bytes:
    """Protobuf StoreAccountRequest for an API (vpn) account."""
    inner = _encode_len_field(1, mnemonic)
    return _encode_len_field(1, inner)


def _iter_fields(buf: bytes):
    index = 0
    while index < len(buf):
        key, index = _read_int_raw(buf, index)
        field, wire = key >> 3, key & 7
        if wire == 0:
            value, index = _read_int_raw(buf, index)
        elif wire == 2:
            length, index = _read_int_raw(buf, index)
            value = buf[index : index + length]
            index += length
        elif wire == 5:
            value = buf[index : index + 4]
            index += 4
        elif wire == 1:
            value = buf[index : index + 8]
            index += 8
        else:
            raise ValueError("unsupported protobuf wire type")
        yield field, value


def _read_int_raw(buf: bytes, index: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while True:
        byte = buf[index]
        index += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, index
        shift += 7


def sanitize_detail(text: str, phrase: bytes = b"") -> str:
    """Clean daemon error text so it never leaks the phrase or account IDs."""
    value = CONTROL_CHAR_RE.sub(" ", str(text or ""))
    value = " ".join(value.split()).strip()
    if not value:
        return ""
    value = ACCOUNT_ID_RE.sub("n1…", value)
    if phrase:
        secret = phrase.decode("ascii", "ignore").lower().strip()
        if secret:
            value = re.sub(re.escape(secret), "", value, flags=re.IGNORECASE)
            words = WORD_TOKEN_RE.findall(secret)
            if len(words) >= 3:
                trigrams = {tuple(words[i : i + 3]) for i in range(len(words) - 2)}
                text_tokens = WORD_TOKEN_RE.findall(value.lower())
                for i in range(len(text_tokens) - 2):
                    if tuple(text_tokens[i : i + 3]) in trigrams:
                        return ""
            value = " ".join(value.split()).strip()
    if len(value) > MAX_DETAIL_LEN:
        value = value[: MAX_DETAIL_LEN - 1].rstrip() + "…"
    return value


def _is_printable_text(raw: bytes) -> str | None:
    if not raw:
        return None
    try:
        decoded = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if not decoded or any(ord(ch) < 32 and ch not in "\t\n\r" for ch in decoded):
        return None
    if "\x7f" in decoded:
        return None
    return decoded.strip() or None


def _extract_proto_strings(buf: bytes, depth: int = 0) -> list[str]:
    if depth > 3 or not buf:
        return []
    text = _is_printable_text(buf)
    if text is not None:
        return [text]
    out: list[str] = []
    try:
        fields = list(_iter_fields(buf))
    except (ValueError, IndexError):
        return []
    if not fields:
        return []
    for _field, value in fields:
        if isinstance(value, bytes):
            for item in _extract_proto_strings(value, depth + 1):
                if item not in out:
                    out.append(item)
    return out


def _classify_account_error(field_nums: list[int], raw_detail: str) -> tuple[str, str, str]:
    lower = raw_detail.lower()
    compact = re.sub(r"[\s_\-]+", "", lower)
    if any(
        needle in compact
        for needle in (
            "alreadystored",
            "existingaccount",
            "alreadylogged",
            "accountalready",
        )
    ):
        return "already_signed_in", "Already signed in", raw_detail or ALREADY_SIGNED_IN_DETAIL
    if "invalid" in compact and any(
        needle in compact for needle in ("mnemonic", "checksum", "phrase", "word")
    ):
        return "invalid_phrase", "Invalid recovery phrase", raw_detail
    if "invalidsecret" in compact:
        return "invalid_phrase", "Invalid recovery phrase", raw_detail
    if any(needle in compact for needle in ("offline", "nointernet", "networkunreachable")):
        return "offline", "You appear to be offline", raw_detail
    if any(needle in compact for needle in ("ratelimit", "toomanyrequests")):
        return "rate_limited", "Rate limited by Nym API", raw_detail
    if any(
        needle in compact
        for needle in (
            "storage",
            "writeerror",
            "filecreate",
            "fileopen",
            "unabletostore",
            "permissiondenied",
            "diskfull",
            "readonly",
        )
    ):
        return "storage", "Failed to store account locally", raw_detail
    if any(needle in compact for needle in ("vpnapi", "nyxd", "unexpectedresponse")):
        return "api", "Nym API error", raw_detail
    if 9 in field_nums or 10 in field_nums:
        return "invalid_phrase", "Invalid recovery phrase", raw_detail
    if raw_detail:
        return "daemon_rejected", "Daemon rejected account", raw_detail
    if field_nums:
        return "daemon_rejected", "Daemon rejected account", f"error field {field_nums[0]}"
    return "daemon_rejected", "Daemon rejected account", ""


def decode_account_error(payload: bytes, phrase: bytes = b"") -> dict[str, str] | None:
    """Decode StoreAccountResponse error details, or return None on success."""
    if not payload:
        return None
    for field, value in _iter_fields(payload):
        if field != 1 or not isinstance(value, bytes):
            continue
        field_nums: list[int] = []
        strings: list[str] = []
        for sub_field, sub_value in _iter_fields(value):
            field_nums.append(sub_field)
            if isinstance(sub_value, bytes):
                for item in _extract_proto_strings(sub_value):
                    if item not in strings:
                        strings.append(item)
        raw_detail = ": ".join(strings)
        kind, error, detail = _classify_account_error(field_nums, raw_detail)
        return {
            "kind": kind,
            "error": error,
            "detail": sanitize_detail(detail, phrase),
        }
    return None


def account_error_kind(payload: bytes) -> str | None:
    """Return None on success, 'invalid' for a rejected phrase, or 'error'."""
    decoded = decode_account_error(payload)
    if decoded is None:
        return None
    if decoded["kind"] == "invalid_phrase":
        return "invalid"
    return "error"


def _grpc_status_and_message(trailers: list[tuple[str, str]]) -> tuple[str, str]:
    status = "0"
    message = ""
    for name, value in trailers:
        if name == "grpc-status":
            status = value
        elif name == "grpc-message":
            message = urllib.parse.unquote(value)
    return status, message


def socket_path() -> str:
    override = os.environ.get("OMARCHY_NYMVPN_SOCKET")
    if override:
        return override
    for candidate in SOCKET_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    return SOCKET_CANDIDATES[0]


def grpc_unary(
    path: str,
    body: bytes,
    sock_path: str | None = None,
    *,
    timeout: float = RPC_TIMEOUT_SEC,
) -> tuple[bytes, list[tuple[str, str]]]:
    """One unary gRPC call. Returns the protobuf message and the trailers."""
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect(sock_path or socket_path())
        sock.sendall(b"\x01")
        try:
            auth = _recv_exact(sock, 1)
        except ConnectionError as exc:
            raise PermissionError("daemon closed connection during auth handshake") from exc
        if auth != b"\x01":
            raise PermissionError("daemon refused the connection")
        sock.sendall(b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n" + _frame(0x4, 0, 0))
        kind, flags, _stream, _payload = _read_frame(sock)
        if kind == 0x4 and not flags & 0x1:
            sock.sendall(_frame(0x4, 0x1, 0))
        block = b"".join(
            [
                _literal(":method", "POST"),
                _literal(":scheme", "http"),
                _literal(":path", path),
                _literal(":authority", "localhost"),
                _literal("content-type", "application/grpc"),
                _literal("te", "trailers"),
            ]
        )
        sock.sendall(_frame(0x1, 0x4, 1, block))
        message = b"\x00" + len(body).to_bytes(4, "big") + body
        sock.sendall(_frame(0x0, 0x1, 1, message))
        data = bytearray()
        header_buf = bytearray()
        trailers: list[tuple[str, str]] = []
        while True:
            kind, flags, stream, payload = _read_frame(sock)
            if kind == 0x4 and not flags & 0x1:
                sock.sendall(_frame(0x4, 0x1, 0))
            elif kind == 0x6 and not flags & 0x1:
                sock.sendall(_frame(0x6, 0x1, 0, payload))
            elif kind == 0x7:
                code = int.from_bytes(payload[4:8], "big") if len(payload) >= 8 else None
                suffix = f" (GOAWAY {code})" if code is not None else ""
                raise ConnectionError(f"daemon closed the RPC{suffix}")
            elif kind == 0x3:
                code = int.from_bytes(payload[:4], "big") if len(payload) >= 4 else None
                suffix = f" (RST_STREAM {code})" if code is not None else ""
                raise ConnectionError(f"daemon reset the RPC{suffix}")
            elif kind in (0x1, 0x9) and stream == 1:
                header_buf += _strip_header_payload(flags, payload)
                if flags & 0x4:
                    decoded = decode_header_block(bytes(header_buf))
                    header_buf.clear()
                    if flags & 0x1:
                        trailers = decoded
                        break
            elif kind == 0x0 and stream == 1:
                if flags & 0x08:
                    if not payload:
                        raise ValueError("malformed padded data frame")
                    pad = payload[0]
                    if pad > len(payload) - 1:
                        raise ValueError("malformed data frame padding")
                    payload = payload[1 : len(payload) - pad]
                data += payload
                if flags & 0x1 and not header_buf:
                    break
        status, _msg = _grpc_status_and_message(trailers)
        if not data and status != "0":
            return b"", trailers
        if len(data) < 5:
            raise ConnectionError("daemon returned an empty RPC body")
        if data[:1] != b"\x00":
            raise ValueError("daemon returned an unsupported compressed RPC body")
        size = int.from_bytes(data[1:5], "big")
        return bytes(data[5 : 5 + size]), trailers
    finally:
        sock.close()


def is_account_stored(sock_path: str | None = None) -> bool | None:
    """Return True/False from IsAccountStored, or None if the query fails."""
    try:
        payload, trailers = grpc_unary(
            IS_ACCOUNT_STORED, b"", sock_path, timeout=CHECK_TIMEOUT_SEC
        )
    except (OSError, TimeoutError, ValueError, IndexError, ConnectionError, PermissionError):
        return None
    status, _msg = _grpc_status_and_message(trailers)
    if status != "0":
        return None
    try:
        for field, value in _iter_fields(payload):
            if field == 1 and isinstance(value, int):
                return bool(value)
    except (ValueError, IndexError):
        return None
    return False


def store_account_result(phrase: bytes, sock_path: str | None = None) -> dict[str, Any]:
    """Store the phrase and return a structured result without leaking secrets."""
    try:
        payload, trailers = grpc_unary(STORE_ACCOUNT, encode_store_account(phrase), sock_path)
    except (FileNotFoundError, ConnectionRefusedError) as exc:
        return {
            "ok": False,
            "kind": "daemon_unavailable",
            "error": "NymVPN daemon isn't running",
            "detail": sanitize_detail(str(exc), phrase),
        }
    except PermissionError as exc:
        return {
            "ok": False,
            "kind": "permission_denied",
            "error": "Daemon refused access",
            "detail": AUTH_REFUSED_DETAIL if not str(exc) else AUTH_REFUSED_DETAIL,
        }
    except TimeoutError:
        return {
            "ok": False,
            "kind": "timeout",
            "error": "Daemon didn't respond",
            "detail": f"Timed out after {RPC_TIMEOUT_SEC}s",
        }
    except ConnectionError as exc:
        return {
            "ok": False,
            "kind": "connection_error",
            "error": "Connection to daemon dropped",
            "detail": sanitize_detail(str(exc), phrase),
        }
    except (ValueError, IndexError) as exc:
        return {
            "ok": False,
            "kind": "unexpected_reply",
            "error": "Unexpected daemon reply",
            "detail": sanitize_detail(str(exc) or "Plugin may need an update", phrase),
        }
    except OSError as exc:
        return {
            "ok": False,
            "kind": "socket_error",
            "error": "Socket error",
            "detail": sanitize_detail(str(exc), phrase),
        }

    status, grpc_msg = _grpc_status_and_message(trailers)
    if status != "0":
        status_name = GRPC_STATUS_NAMES.get(status, f"STATUS_{status}")
        msg_clean = sanitize_detail(grpc_msg, phrase)
        if status in ("7", "16"):
            return {
                "ok": False,
                "kind": "permission_denied",
                "error": "Daemon refused access",
                "detail": msg_clean or AUTH_REFUSED_DETAIL,
            }
        if status == "14":
            return {
                "ok": False,
                "kind": "daemon_unavailable",
                "error": "NymVPN daemon unavailable",
                "detail": msg_clean or status_name,
            }
        if status == "4":
            return {
                "ok": False,
                "kind": "timeout",
                "error": "Daemon didn't respond",
                "detail": msg_clean or status_name,
            }
        if status == "6":
            return {
                "ok": False,
                "kind": "already_signed_in",
                "error": "Already signed in",
                "detail": msg_clean or ALREADY_SIGNED_IN_DETAIL,
            }
        return {
            "ok": False,
            "kind": "grpc_error",
            "error": f"Daemon request failed ({status_name})",
            "detail": msg_clean,
        }

    try:
        decoded = decode_account_error(payload, phrase)
    except (ValueError, IndexError) as exc:
        return {
            "ok": False,
            "kind": "unexpected_reply",
            "error": "Unexpected daemon reply",
            "detail": sanitize_detail(str(exc) or "Plugin may need an update", phrase),
        }

    if decoded is not None:
        if decoded["kind"] not in ("already_signed_in", "invalid_phrase"):
            if is_account_stored(sock_path) is True:
                return {
                    "ok": False,
                    "kind": "already_signed_in",
                    "error": "Already signed in",
                    "detail": decoded["detail"] or ALREADY_SIGNED_IN_DETAIL,
                }
        return {"ok": False, **decoded}
    return {"ok": True}


def store_account(phrase: bytes, sock_path: str | None = None) -> tuple[int, str, str]:
    """Store the phrase. Returned text never includes the phrase."""
    res = store_account_result(phrase, sock_path)
    if res.get("ok"):
        return 0, "", ""
    error = str(res.get("error") or "Could not save account")
    detail = str(res.get("detail") or "")
    message = f"{error}: {detail}" if detail else error
    return 1, "", message
