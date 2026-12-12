#!/usr/bin/env python3
"""Read and update nym-vpnd config fields not exposed by nym-vpnc CLI.

Covers VpnServiceConfig.fronting_mode (field 31) and MixnetTrafficConfig
(field 25) over the nym-vpnd Unix domain socket using account_rpc.grpc_unary.
"""

from __future__ import annotations

import json
import sys
from typing import Any

import account_rpc

GET_CONFIG = "/nym_vpn_service.NymVpnService/GetConfig"
SET_FRONTING_MODE = "/nym_vpn_service.NymVpnService/SetFrontingMode"
SET_MIXNET_TRAFFIC_CONFIG = "/nym_vpn_service.NymVpnService/SetMixnetTrafficConfig"

FRONTING_TO_INT = {
    "onretry": 0,
    "on_retry": 0,
    "on-retry": 0,
    "always": 1,
    "off": 2,
}

INT_TO_FRONTING = {
    0: "onRetry",
    1: "always",
    2: "off",
}

LOOP_COVER_RANGE = (0, 200)
AVG_PACKET_DELAY_RANGE = (0, 200)
MSG_SENDING_DELAY_RANGE = (5, 50)
PERF_RANGE = (0, 100)


def _encode_uint_field(field: int, value: int) -> bytes:
    return account_rpc._encode_varint((field << 3) | 0) + account_rpc._encode_varint(int(value))


def _encode_bool_field(field: int, value: bool) -> bytes:
    return account_rpc._encode_varint((field << 3) | 0) + account_rpc._encode_varint(1 if value else 0)


def decode_mixnet_traffic(buf: bytes) -> dict[str, Any]:
    out: dict[str, Any] = {
        "loopCoverDelay": None,
        "averagePacketDelay": None,
        "messageSendingDelay": None,
        "disablePoissonRate": False,
        "disableBackgroundCoverTraffic": False,
        "minMixnodePerformance": None,
        "minGatewayMixnetPerformance": None,
    }
    if not buf:
        return out
    for field, value in account_rpc._iter_fields(buf):
        if isinstance(value, bytes):
            continue
        if field == 1:
            out["loopCoverDelay"] = int(value)
        elif field == 2:
            out["averagePacketDelay"] = int(value)
        elif field == 3:
            out["messageSendingDelay"] = int(value)
        elif field == 4:
            out["disablePoissonRate"] = bool(value)
        elif field == 5:
            out["disableBackgroundCoverTraffic"] = bool(value)
        elif field == 6:
            out["minMixnodePerformance"] = int(value)
        elif field == 7:
            out["minGatewayMixnetPerformance"] = int(value)
    return out


def decode_config_extras(payload: bytes) -> dict[str, Any]:
    fronting_mode = "onRetry"
    mixnet_traffic = decode_mixnet_traffic(b"")
    if not payload:
        return {"frontingMode": fronting_mode, "mixnetTraffic": mixnet_traffic}

    config_buf = b""
    for field, value in account_rpc._iter_fields(payload):
        if field == 1 and isinstance(value, bytes):
            config_buf = value
            break

    for field, value in account_rpc._iter_fields(config_buf):
        if field == 25 and isinstance(value, bytes):
            mixnet_traffic = decode_mixnet_traffic(value)
        elif field == 31 and isinstance(value, int):
            fronting_mode = INT_TO_FRONTING.get(value, "onRetry")

    return {
        "frontingMode": fronting_mode,
        "mixnetTraffic": mixnet_traffic,
    }


def encode_fronting_mode_request(mode: str) -> bytes:
    key = str(mode or "").strip().lower()
    if key not in FRONTING_TO_INT:
        raise ValueError(f"Unsupported fronting mode: {mode}")
    return _encode_uint_field(1, FRONTING_TO_INT[key])


def validate_mixnet_traffic(cfg: dict[str, Any]) -> None:
    checks = (
        ("loopCoverDelay", LOOP_COVER_RANGE, "poisson_parameter_for_loop_cover_stream", " ms"),
        ("averagePacketDelay", AVG_PACKET_DELAY_RANGE, "average_packet_delay", " ms"),
        ("messageSendingDelay", MSG_SENDING_DELAY_RANGE, "message_sending_average_delay", " ms"),
        ("minMixnodePerformance", PERF_RANGE, "min_mixnode_performance", ""),
        ("minGatewayMixnetPerformance", PERF_RANGE, "min_gateway_mixnet_performance", ""),
    )
    for key, (lo, hi), label, unit in checks:
        raw = cfg.get(key)
        if raw is None:
            continue
        if isinstance(raw, bool) or not isinstance(raw, (int, float)) or int(raw) != raw:
            raise ValueError(f"{label} must be an integer")
        val = int(raw)
        if val < lo or val > hi:
            raise ValueError(f"{label} must be between {lo} and {hi}{unit} (got {val})")


def encode_mixnet_traffic_config(cfg: dict[str, Any]) -> bytes:
    validate_mixnet_traffic(cfg)
    parts: list[bytes] = []
    if cfg.get("loopCoverDelay") is not None:
        parts.append(_encode_uint_field(1, int(cfg["loopCoverDelay"])))
    if cfg.get("averagePacketDelay") is not None:
        parts.append(_encode_uint_field(2, int(cfg["averagePacketDelay"])))
    if cfg.get("messageSendingDelay") is not None:
        parts.append(_encode_uint_field(3, int(cfg["messageSendingDelay"])))
    if cfg.get("disablePoissonRate"):
        parts.append(_encode_bool_field(4, True))
    if cfg.get("disableBackgroundCoverTraffic"):
        parts.append(_encode_bool_field(5, True))
    if cfg.get("minMixnodePerformance") is not None:
        parts.append(_encode_uint_field(6, int(cfg["minMixnodePerformance"])))
    if cfg.get("minGatewayMixnetPerformance") is not None:
        parts.append(_encode_uint_field(7, int(cfg["minGatewayMixnetPerformance"])))
    return b"".join(parts)


def _grpc_status(trailers: list[tuple[str, str]]) -> tuple[str, str]:
    code = "0"
    msg = ""
    for name, value in trailers:
        if name == "grpc-status":
            code = value
        elif name == "grpc-message":
            msg = value
    return code, msg


def get_config_extras(sock_path: str | None = None) -> dict[str, Any] | None:
    try:
        payload, trailers = account_rpc.grpc_unary(GET_CONFIG, b"", sock_path)
    except (OSError, TimeoutError, ValueError, ConnectionError, PermissionError):
        return None
    status, _msg = _grpc_status(trailers)
    if status != "0":
        return None
    try:
        return decode_config_extras(payload)
    except (ValueError, IndexError):
        return None


def set_fronting_mode(mode: str, sock_path: str | None = None) -> tuple[bool, str]:
    try:
        body = encode_fronting_mode_request(mode)
        _payload, trailers = account_rpc.grpc_unary(SET_FRONTING_MODE, body, sock_path)
    except (OSError, TimeoutError, ValueError, ConnectionError, PermissionError) as exc:
        return False, str(exc) or "Could not set fronting mode"
    status, msg = _grpc_status(trailers)
    if status != "0":
        return False, msg or f"gRPC error {status}"
    return True, ""


def set_mixnet_traffic(cfg: dict[str, Any], sock_path: str | None = None) -> tuple[bool, str]:
    try:
        current = get_config_extras(sock_path)
        current_mix = current.get("mixnetTraffic", {}) if isinstance(current, dict) else {}
        merged: dict[str, Any] = {
            "minMixnodePerformance": current_mix.get("minMixnodePerformance"),
            "minGatewayMixnetPerformance": current_mix.get("minGatewayMixnetPerformance"),
        }
        if cfg.get("restore"):
            merged.update(
                {
                    "loopCoverDelay": None,
                    "averagePacketDelay": None,
                    "messageSendingDelay": None,
                    "disablePoissonRate": False,
                    "disableBackgroundCoverTraffic": False,
                }
            )
        else:
            merged.update(
                {
                    "loopCoverDelay": cfg.get("loopCoverDelay"),
                    "averagePacketDelay": cfg.get("averagePacketDelay"),
                    "messageSendingDelay": cfg.get("messageSendingDelay"),
                    "disablePoissonRate": bool(cfg.get("disablePoissonRate", False)),
                    "disableBackgroundCoverTraffic": bool(
                        cfg.get("disableBackgroundCoverTraffic", False)
                    ),
                }
            )
        if cfg.get("minMixnodePerformance") is not None:
            merged["minMixnodePerformance"] = cfg["minMixnodePerformance"]
        if cfg.get("minGatewayMixnetPerformance") is not None:
            merged["minGatewayMixnetPerformance"] = cfg["minGatewayMixnetPerformance"]

        body = encode_mixnet_traffic_config(merged)
        _payload, trailers = account_rpc.grpc_unary(SET_MIXNET_TRAFFIC_CONFIG, body, sock_path)
    except (OSError, TimeoutError, ValueError, ConnectionError, PermissionError) as exc:
        return False, str(exc) or "Could not set mixnet traffic configuration"
    status, msg = _grpc_status(trailers)
    if status != "0":
        return False, msg or f"gRPC error {status}"
    return True, ""


def _emit(payload: dict[str, Any]) -> None:
    json.dump(payload, sys.stdout)
    sys.stdout.write("\n")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        _emit(
            {
                "ok": False,
                "error": "Usage: daemon_rpc.py get-extras | set-fronting MODE | set-mixnet (--json JSON | --restore)",
            }
        )
        return 2

    cmd = args[0]
    if cmd == "get-extras":
        extras = get_config_extras()
        if extras is None:
            _emit({"ok": False, "error": "Could not read daemon config"})
            return 1
        _emit({"ok": True, **extras})
        return 0

    if cmd == "set-fronting":
        if len(args) < 2:
            _emit({"ok": False, "error": "Missing fronting mode"})
            return 2
        ok, err = set_fronting_mode(args[1])
        _emit({"ok": ok, **({"error": err} if err else {})})
        return 0 if ok else 1

    if cmd == "set-mixnet":
        if "--restore" in args[1:]:
            ok, err = set_mixnet_traffic({"restore": True})
            _emit({"ok": ok, **({"error": err} if err else {})})
            return 0 if ok else 1
        raw_json = ""
        rest = args[1:]
        for i, tok in enumerate(rest):
            if tok == "--json" and i + 1 < len(rest):
                raw_json = rest[i + 1]
                break
            if tok.startswith("--json="):
                raw_json = tok[7:]
                break
        if not raw_json:
            _emit({"ok": False, "error": "Missing --json payload or --restore"})
            return 2
        try:
            cfg = json.loads(raw_json)
            if not isinstance(cfg, dict):
                raise ValueError("Payload must be a JSON object")
        except (json.JSONDecodeError, ValueError) as exc:
            _emit({"ok": False, "error": str(exc)})
            return 2
        ok, err = set_mixnet_traffic(cfg)
        _emit({"ok": ok, **({"error": err} if err else {})})
        return 0 if ok else 1

    _emit({"ok": False, "error": "Unknown command"})
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
