#!/usr/bin/env python3
"""Wrap nym-vpnc output into stable JSON for the Omarchy NymVPN bar plugin."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# ISO 3166-1 alpha-2 plus XK (Kosovo). Unknown codes fall back to the code.
COUNTRY_NAMES = {
    "AD": "Andorra",
    "AE": "United Arab Emirates",
    "AF": "Afghanistan",
    "AG": "Antigua and Barbuda",
    "AI": "Anguilla",
    "AL": "Albania",
    "AM": "Armenia",
    "AO": "Angola",
    "AR": "Argentina",
    "AS": "American Samoa",
    "AT": "Austria",
    "AU": "Australia",
    "AW": "Aruba",
    "AZ": "Azerbaijan",
    "BA": "Bosnia and Herzegovina",
    "BB": "Barbados",
    "BD": "Bangladesh",
    "BE": "Belgium",
    "BF": "Burkina Faso",
    "BG": "Bulgaria",
    "BH": "Bahrain",
    "BI": "Burundi",
    "BJ": "Benin",
    "BM": "Bermuda",
    "BN": "Brunei",
    "BO": "Bolivia",
    "BR": "Brazil",
    "BS": "Bahamas",
    "BT": "Bhutan",
    "BW": "Botswana",
    "BY": "Belarus",
    "BZ": "Belize",
    "CA": "Canada",
    "CD": "DR Congo",
    "CF": "Central African Republic",
    "CG": "Congo",
    "CH": "Switzerland",
    "CI": "Côte d'Ivoire",
    "CL": "Chile",
    "CM": "Cameroon",
    "CN": "China",
    "CO": "Colombia",
    "CR": "Costa Rica",
    "CU": "Cuba",
    "CV": "Cabo Verde",
    "CY": "Cyprus",
    "CZ": "Czechia",
    "DE": "Germany",
    "DJ": "Djibouti",
    "DK": "Denmark",
    "DM": "Dominica",
    "DO": "Dominican Republic",
    "DZ": "Algeria",
    "EC": "Ecuador",
    "EE": "Estonia",
    "EG": "Egypt",
    "ER": "Eritrea",
    "ES": "Spain",
    "ET": "Ethiopia",
    "FI": "Finland",
    "FJ": "Fiji",
    "FO": "Faroe Islands",
    "FR": "France",
    "GA": "Gabon",
    "GB": "United Kingdom",
    "GD": "Grenada",
    "GE": "Georgia",
    "GH": "Ghana",
    "GI": "Gibraltar",
    "GL": "Greenland",
    "GM": "Gambia",
    "GN": "Guinea",
    "GQ": "Equatorial Guinea",
    "GR": "Greece",
    "GT": "Guatemala",
    "GU": "Guam",
    "GW": "Guinea-Bissau",
    "GY": "Guyana",
    "HK": "Hong Kong",
    "HN": "Honduras",
    "HR": "Croatia",
    "HT": "Haiti",
    "HU": "Hungary",
    "ID": "Indonesia",
    "IE": "Ireland",
    "IL": "Israel",
    "IM": "Isle of Man",
    "IN": "India",
    "IQ": "Iraq",
    "IR": "Iran",
    "IS": "Iceland",
    "IT": "Italy",
    "JE": "Jersey",
    "JM": "Jamaica",
    "JO": "Jordan",
    "JP": "Japan",
    "KE": "Kenya",
    "KG": "Kyrgyzstan",
    "KH": "Cambodia",
    "KR": "South Korea",
    "KW": "Kuwait",
    "KY": "Cayman Islands",
    "KZ": "Kazakhstan",
    "LA": "Laos",
    "LB": "Lebanon",
    "LC": "Saint Lucia",
    "LI": "Liechtenstein",
    "LK": "Sri Lanka",
    "LR": "Liberia",
    "LS": "Lesotho",
    "LT": "Lithuania",
    "LU": "Luxembourg",
    "LV": "Latvia",
    "LY": "Libya",
    "MA": "Morocco",
    "MC": "Monaco",
    "MD": "Moldova",
    "ME": "Montenegro",
    "MG": "Madagascar",
    "MK": "North Macedonia",
    "ML": "Mali",
    "MM": "Myanmar",
    "MN": "Mongolia",
    "MO": "Macao",
    "MQ": "Martinique",
    "MR": "Mauritania",
    "MT": "Malta",
    "MU": "Mauritius",
    "MV": "Maldives",
    "MW": "Malawi",
    "MX": "Mexico",
    "MY": "Malaysia",
    "MZ": "Mozambique",
    "NA": "Namibia",
    "NE": "Niger",
    "NG": "Nigeria",
    "NI": "Nicaragua",
    "NL": "Netherlands",
    "NO": "Norway",
    "NP": "Nepal",
    "NZ": "New Zealand",
    "OM": "Oman",
    "PA": "Panama",
    "PE": "Peru",
    "PG": "Papua New Guinea",
    "PH": "Philippines",
    "PK": "Pakistan",
    "PL": "Poland",
    "PR": "Puerto Rico",
    "PS": "Palestine",
    "PT": "Portugal",
    "PY": "Paraguay",
    "QA": "Qatar",
    "RE": "Réunion",
    "RO": "Romania",
    "RS": "Serbia",
    "RU": "Russia",
    "RW": "Rwanda",
    "SA": "Saudi Arabia",
    "SC": "Seychelles",
    "SD": "Sudan",
    "SE": "Sweden",
    "SG": "Singapore",
    "SI": "Slovenia",
    "SK": "Slovakia",
    "SL": "Sierra Leone",
    "SM": "San Marino",
    "SN": "Senegal",
    "SO": "Somalia",
    "SR": "Suriname",
    "SS": "South Sudan",
    "SV": "El Salvador",
    "SY": "Syria",
    "SZ": "Eswatini",
    "TC": "Turks and Caicos",
    "TD": "Chad",
    "TG": "Togo",
    "TH": "Thailand",
    "TJ": "Tajikistan",
    "TL": "Timor-Leste",
    "TM": "Turkmenistan",
    "TN": "Tunisia",
    "TO": "Tonga",
    "TR": "Turkey",
    "TT": "Trinidad and Tobago",
    "TW": "Taiwan",
    "TZ": "Tanzania",
    "UA": "Ukraine",
    "UG": "Uganda",
    "US": "United States",
    "UY": "Uruguay",
    "UZ": "Uzbekistan",
    "VA": "Vatican City",
    "VE": "Venezuela",
    "VG": "British Virgin Islands",
    "VI": "U.S. Virgin Islands",
    "VN": "Vietnam",
    "XK": "Kosovo",
    "YE": "Yemen",
    "ZA": "South Africa",
    "ZM": "Zambia",
    "ZW": "Zimbabwe",
}

import daemon_rpc  # noqa: E402

ISO_RE = re.compile(r"\[([A-Z]{2})\]")
CONNECTED_GW_IDS_RE = re.compile(r"\[([A-Za-z0-9]{20,})\].*?→.*?\[([A-Za-z0-9]{20,})\]")
GATEWAY_ROW_RE = re.compile(r"^\s*([A-Za-z0-9]{20,})\s*(?:\||\s).*?\[([A-Z]{2})\]")
GATEWAY_SCORE_RE = re.compile(
    r"\[([A-Z]{2})\][^\n]*?(?:\|\s*|\s{2,})(High|Medium|Low|Offline)\b",
    re.IGNORECASE,
)
COUNTRY_POINT_RE = re.compile(
    r"two_letter_iso_country_code:\s*\"([A-Z]{2})\"", re.IGNORECASE
)
USED_GB_RE = re.compile(r"(?:traffic_used_gb|usedGB|bandwidth_used_gb)\s*:\s*([0-9.]+)")
LIMIT_GB_RE = re.compile(
    r"(?:traffic_limit_gb|limitGB|bandwidth_allowance_gb)\s*:\s*([0-9.]+)"
)
RESET_SECONDS_RE = re.compile(
    r"traffic_reset_time:\s*Some\(\s*Time\s*\{\s*seconds:\s*(\d+)",
    re.IGNORECASE,
)
RESET_QUOTED_RE = re.compile(
    r"(?:resetsOnUtc|valid_until_utc)\s*:\s*\"([^\"]+)\""
)
RESET_BARE_RE = re.compile(
    r"traffic_reset_time:\s*Some\(\s*([0-9]{4}-[0-9]{1,2}-[0-9]{1,2}[^)\n]*)",
    re.IGNORECASE,
)
RESET_DT_RE = re.compile(
    r"(\d{4})-(\d{1,2})-(\d{1,2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?"
)
ACCOUNT_ID_RE = re.compile(r"n1[0-9a-z]{20,}", re.IGNORECASE)
UNAVAILABLE_RE = re.compile(
    r"fair_usage_data_unavailable\s*:\s*true", re.IGNORECASE
)
SUB_STATUS_RE = re.compile(r'status\s*:\s*"([^"]+)"')
SUB_VALID_UNTIL_RE = re.compile(r"valid_until_utc\s*:\s*(\d+)")
REMAINING_DEVICES_RE = re.compile(r"remaining_devices\s*:\s*(\d+)")
SUMMARY_USED_OF_RE = re.compile(
    r"^\s*Used:\s*([0-9.]+)\s*GB\s+of\s+([0-9.]+)\s*GB", re.M | re.I
)
SUMMARY_RESETS_RE = re.compile(
    r"^\s*Resets:\s*(\d{4}-\d{1,2}-\d{1,2}[ T]\d{1,2}:\d{2}(?::\d{2})?)", re.M
)
SUMMARY_DEVICES_RE = re.compile(r"^\s*Remaining devices:\s*(\d+)", re.M | re.I)
SUMMARY_NO_DATA_RE = re.compile(
    r"No (?:usage data|account summary) available", re.I
)
SUMMARY_SUB_HEADER_RE = re.compile(r"^Subscription:[ \t]*$", re.M | re.I)
SUMMARY_SUB_STATUS_RE = re.compile(r"^\s+Status:\s*(.+?)\s*$", re.M | re.I)
SUMMARY_SUB_VALID_UNTIL_RE = re.compile(
    r"^\s+Valid until:\s*(\d{4}-\d{1,2}-\d{1,2}[ T]\d{1,2}:\d{2}(?::\d{2})?)",
    re.M | re.I,
)
GATEWAY_COUNTRY_TOKEN_RE = re.compile(r"\b([A-Z]{2})\b")
MIX_MS_VALUE_RE = re.compile(r"^\s*([0-9]+)(?:\s*ms)?\s*$", re.I)
OPT_UINT_RE_FMT = r"{key}\s*:\s*(None|Some\(\s*(\d+)\s*\))"
MIX_LOOP_COVER_RE = re.compile(
    r"poisson_parameter_for_loop_cover_stream\s*:\s*(None|Some\(\s*(\d+)\s*\))"
)
MIX_AVG_DELAY_RE = re.compile(
    r"average_packet_delay\s*:\s*(None|Some\(\s*(\d+)\s*\))"
)
MIX_MSG_DELAY_RE = re.compile(
    r"message_sending_average_delay\s*:\s*(None|Some\(\s*(\d+)\s*\))"
)
MIX_DISABLE_POISSON_RE = re.compile(
    r"disable_poisson_rate\s*:\s*(true|false)", re.IGNORECASE
)
MIX_DISABLE_BG_RE = re.compile(
    r"disable_background_cover_traffic\s*:\s*(true|false)", re.IGNORECASE
)
LIST_TTL_SEC = 300


def country_name(code: str) -> str:
    value = str(code or "").upper()
    return COUNTRY_NAMES.get(value, value)


def _read_system_timezone() -> str:
    tz_env = os.environ.get("TZ", "").strip().lstrip(":")
    if tz_env and "/" in tz_env and not tz_env.startswith("/"):
        return tz_env
    try:
        etc_tz = Path("/etc/timezone").read_text(encoding="utf-8").strip()
        if etc_tz and "/" in etc_tz:
            return etc_tz
    except OSError:
        pass
    try:
        resolved = os.path.realpath("/etc/localtime")
        marker = "/zoneinfo/"
        idx = resolved.find(marker)
        if idx >= 0:
            tz_name = resolved[idx + len(marker) :].strip("/")
            if tz_name:
                return tz_name
    except OSError:
        pass
    return ""


def _country_from_zone_tab(tz_name: str, tab_path: Path, *, allow_multi: bool = False) -> str:
    if not tz_name:
        return ""
    try:
        content = tab_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""
    for line in content.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split("\t")
        if len(parts) < 3:
            continue
        if parts[2].strip() != tz_name:
            continue
        codes = [c.strip().upper() for c in parts[0].split(",") if c.strip()]
        if len(codes) == 1 and len(codes[0]) == 2 and codes[0].isalpha():
            return codes[0]
        if allow_multi and codes and len(codes[0]) == 2 and codes[0].isalpha():
            return codes[0]
    return ""


def _country_from_locale_env() -> str:
    for var in ("LC_ADDRESS", "LC_MEASUREMENT", "LC_TIME", "LANG"):
        raw = os.environ.get(var, "").strip()
        match = re.match(r"^[a-z]{2,3}_([A-Z]{2})(?:[.\@].*)?$", raw)
        if match:
            return match.group(1).upper()
    return ""


def detect_user_country(
    *,
    tz_name: str | None = None,
    zoneinfo_dir: Path = Path("/usr/share/zoneinfo"),
) -> str:
    """Detect the user's two-letter ISO country code offline from timezone/locale."""
    tz = _read_system_timezone() if tz_name is None else str(tz_name or "").strip()
    if tz:
        code = _country_from_zone_tab(tz, zoneinfo_dir / "zone.tab", allow_multi=False)
        if code:
            return code
        code = _country_from_zone_tab(tz, zoneinfo_dir / "zone1970.tab", allow_multi=False)
        if code:
            return code
    return _country_from_locale_env()


def redact(text: str) -> str:
    """Strip Nym account addresses from CLI text before it reaches the UI."""
    return ACCOUNT_ID_RE.sub("n1…", str(text or ""))


def cache_dir() -> Path:
    override = os.environ.get("OMARCHY_NYMVPN_CACHE")
    if override:
        return Path(override)
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base else Path.home() / ".cache"
    return root / "omarchy-nymvpn"


def list_ttl_sec() -> int:
    raw = os.environ.get("OMARCHY_NYMVPN_LIST_TTL", str(LIST_TTL_SEC))
    try:
        return max(0, int(raw))
    except ValueError:
        return LIST_TTL_SEC


def _empty_status() -> dict[str, Any]:
    return {
        "running": False,
        "connecting": False,
        "state": "Unknown",
        "statusText": "Unknown",
        "bandwidthExceeded": False,
        "connectedEntryId": "",
        "connectedExitId": "",
        "lastError": "",
    }


def classify_tunnel_error(state_line: str) -> str:
    compact = "".join(ch for ch in str(state_line or "").lower() if ch.isalnum())
    if "maxdevicesreached" in compact:
        return "Device limit reached"
    if "bandwidthexceeded" in compact:
        return "Data allowance exceeded"
    if "connectionattemptsexceeded" in compact:
        return "Connection failed (network drop or unreachable)"
    text = redact(state_line)
    lower = text.lower()
    if not lower.startswith("error"):
        return text
    detail = text
    for prefix in ("error state:", "error:"):
        if lower.startswith(prefix):
            detail = text[len(prefix) :].strip()
            break
    return detail or text


def parse_status_line(raw: str) -> dict[str, Any]:
    text = str(raw or "").strip()
    parsed = _empty_status()
    if not text:
        return parsed

    state_line = text
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("state:"):
            state_line = stripped.split(":", 1)[1].strip()
            break
        if stripped.lower().startswith("configuration changed"):
            parsed["statusText"] = "Configuration changed"
            parsed["state"] = "Config"
            return parsed

    if state_line.lower().startswith("state:"):
        state_line = state_line.split(":", 1)[1].strip()

    parsed["statusText"] = redact(state_line)
    gw_match = CONNECTED_GW_IDS_RE.search(state_line)
    if gw_match:
        parsed["connectedEntryId"] = gw_match.group(1)
        parsed["connectedExitId"] = gw_match.group(2)
    lower = state_line.lower()
    if "bandwidthexceeded" in lower.replace(" ", ""):
        parsed["bandwidthExceeded"] = True
    if lower.startswith("connected"):
        parsed["running"] = True
        parsed["state"] = "Connected"
    elif lower.startswith("connecting"):
        parsed["connecting"] = True
        parsed["state"] = "Connecting"
    elif lower.startswith("disconnecting"):
        parsed["state"] = "Disconnecting"
    elif lower.startswith("error"):
        parsed["state"] = "Error"
        parsed["lastError"] = classify_tunnel_error(state_line)
        parsed["statusText"] = parsed["lastError"]
    elif lower.startswith("offline"):
        parsed["state"] = "Offline"
    elif lower.startswith("disconnected"):
        parsed["state"] = "Disconnected"
    return parsed


def parse_gateway_get(raw: str) -> dict[str, Any]:
    text = str(raw or "")
    entry = ""
    exit_country = ""
    entry_random = False
    exit_random = False
    entry_auto = False
    exit_auto = False
    entry_exclude_user = False
    exit_exclude_user = False
    exit_exclude_entry = False
    residential = False
    for line in text.splitlines():
        stripped = line.strip()
        lower = stripped.lower()
        match = COUNTRY_POINT_RE.search(line)
        if "entry point:" in lower:
            if match:
                entry = match.group(1).upper()
            elif "random" in lower:
                entry_random = True
            elif "auto" in lower:
                entry_auto = True
                entry_exclude_user = "exclude_user_country: true" in lower
        elif "exit point:" in lower:
            if match:
                exit_country = match.group(1).upper()
            elif "random" in lower:
                exit_random = True
            elif "auto" in lower:
                exit_auto = True
                exit_exclude_user = "exclude_user_country: true" in lower
                exit_exclude_entry = "exclude_entry_point_country: true" in lower
        elif lower.startswith("entry:"):
            val = stripped.split(":", 1)[1].strip()
            val_lower = val.lower()
            if val_lower == "random":
                entry_random = True
            elif val_lower.startswith("auto"):
                entry_auto = True
                entry_exclude_user = "excluding" in val_lower
            else:
                iso_m = ISO_RE.search(val) or GATEWAY_COUNTRY_TOKEN_RE.search(val)
                if iso_m and iso_m.group(1).upper() not in {"ID", "OK"}:
                    entry = iso_m.group(1).upper()
        elif lower.startswith("exit:"):
            val = stripped.split(":", 1)[1].strip()
            val_lower = val.lower()
            if val_lower == "random":
                exit_random = True
            elif val_lower.startswith("auto"):
                exit_auto = True
                exit_exclude_user = "excluding" in val_lower
                exit_exclude_entry = "entry gateway" in val_lower
            else:
                iso_m = ISO_RE.search(val) or GATEWAY_COUNTRY_TOKEN_RE.search(val)
                if iso_m and iso_m.group(1).upper() not in {"ID", "OK"}:
                    exit_country = iso_m.group(1).upper()
        elif "residential exit:" in lower:
            residential = _is_on(line.split(":", 1)[-1])
    return {
        "entryCountry": entry,
        "exitCountry": exit_country,
        "entryRandom": entry_random,
        "exitRandom": exit_random,
        "entryAuto": entry_auto,
        "exitAuto": exit_auto,
        "entryExcludeUser": entry_exclude_user,
        "exitExcludeUser": exit_exclude_user,
        "exitExcludeEntry": exit_exclude_entry,
        "residentialExit": residential,
    }


def parse_gateway_list_countries(raw: str) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    high_counts: dict[str, int] = {}
    for line in str(raw or "").splitlines():
        score_match = GATEWAY_SCORE_RE.search(line)
        if score_match:
            key = score_match.group(1).upper()
            counts[key] = counts.get(key, 0) + 1
            if score_match.group(2).lower() == "high":
                high_counts[key] = high_counts.get(key, 0) + 1
            continue
        for code in ISO_RE.findall(line):
            key = code.upper()
            counts[key] = counts.get(key, 0) + 1
    return [
        {
            "code": code,
            "name": country_name(code),
            "count": counts[code],
            "highCount": high_counts.get(code, 0),
        }
        for code in sorted(counts)
    ]


def parse_gateway_id_map(raw: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for line in str(raw or "").splitlines():
        match = GATEWAY_ROW_RE.match(line)
        if match:
            mapping[match.group(1)] = match.group(2).upper()
    return mapping


def _parse_bridge_mode(raw: str) -> str:
    token = str(raw or "").strip().lower()
    if token.startswith("auto"):
        return "auto"
    if token.startswith("on") or _is_on(token):
        return "on"
    return "off"


def _parse_transport_preference(raw: str) -> str:
    token = str(raw or "").strip().lower()
    if token.startswith("some(") and token.endswith(")"):
        token = token[5:-1].strip()
    if token in {"quic", "tls", "ssh"}:
        return token
    return "auto"


def _parse_optional_ms(value: str) -> int | None:
    stripped = str(value or "").strip()
    if not stripped or stripped.lower() in {"default", "none"}:
        return None
    match = MIX_MS_VALUE_RE.match(stripped)
    return int(match.group(1)) if match else None


def parse_tunnel_get(raw: str) -> dict[str, Any]:
    text = str(raw or "")
    two_hop = False
    ipv6 = True
    bridge_mode = "off"
    transport_pref = "auto"
    independence = False
    loop_delay: int | None = None
    avg_delay: int | None = None
    msg_delay: int | None = None
    disable_poisson: bool | None = None
    disable_bg: bool | None = None
    for line in text.splitlines():
        stripped = line.strip()
        lower = stripped.lower()
        value = stripped.split(":", 1)[-1].strip() if ":" in stripped else ""
        if lower.startswith("two-hop:"):
            two_hop = _is_on(value)
        elif lower.startswith("ipv6:"):
            ipv6 = _is_on(value)
        elif lower.startswith("circumvention") or lower.startswith("bridge mode:"):
            bridge_mode = _parse_bridge_mode(value)
        elif lower.startswith("transport preference:"):
            transport_pref = _parse_transport_preference(value)
        elif lower.startswith("gateway independence:"):
            independence = _is_on(value)
        elif lower.startswith("loop cover stream delay:"):
            loop_delay = _parse_optional_ms(value)
        elif lower.startswith("average packet delay:"):
            avg_delay = _parse_optional_ms(value)
        elif lower.startswith("message sending delay:"):
            msg_delay = _parse_optional_ms(value)
        elif lower.startswith("real traffic poisson rate:"):
            disable_poisson = not _is_on(value)
        elif lower.startswith("background cover traffic:"):
            disable_bg = not _is_on(value)

    loop_match = MIX_LOOP_COVER_RE.search(text)
    avg_match = MIX_AVG_DELAY_RE.search(text)
    msg_match = MIX_MSG_DELAY_RE.search(text)
    poisson_match = MIX_DISABLE_POISSON_RE.search(text)
    bg_match = MIX_DISABLE_BG_RE.search(text)

    if loop_match:
        loop_delay = int(loop_match.group(2)) if loop_match.group(2) else None
    if avg_match:
        avg_delay = int(avg_match.group(2)) if avg_match.group(2) else None
    if msg_match:
        msg_delay = int(msg_match.group(2)) if msg_match.group(2) else None
    if poisson_match:
        disable_poisson = poisson_match.group(1).lower() == "true"
    if bg_match:
        disable_bg = bg_match.group(1).lower() == "true"

    return {
        "twoHop": two_hop,
        "ipv6": ipv6,
        "circumvention": bridge_mode != "off",
        "bridgeMode": bridge_mode,
        "transportPreference": transport_pref,
        "gatewayIndependence": independence,
        "mixnetLoopCoverDelay": loop_delay,
        "mixnetAveragePacketDelay": avg_delay,
        "mixnetMessageSendingDelay": msg_delay,
        "mixnetDisablePoissonRate": bool(disable_poisson) if disable_poisson is not None else False,
        "mixnetDisableBackgroundCover": bool(disable_bg) if disable_bg is not None else False,
    }


def parse_lan_get(raw: str) -> dict[str, Any]:
    allow = True
    for line in str(raw or "").splitlines():
        if "local network" in line.lower() and ":" in line:
            allow = _is_on(line.split(":", 1)[-1])
            break
    return {"lanAllow": allow}


def parse_adblock_get(raw: str) -> dict[str, Any]:
    enabled = False
    for line in str(raw or "").splitlines():
        if "ad block" in line.lower() and ":" in line:
            enabled = _is_on(line.split(":", 1)[-1])
            break
    return {"adBlock": enabled}


def _normalize_dns_url(raw: str) -> str:
    value = raw.strip()
    if not value:
        return ""
    if "://" not in value:
        return value
    scheme, rest = value.split("://", 1)
    scheme = scheme.lower()
    if scheme == "udp+tcp":
        host = rest.split("/", 1)[0].split("#", 1)[0].strip()
        if host.startswith("[") and host.endswith("]"):
            host = host[1:-1]
        return host
    if scheme in {"udp", "tcp"}:
        return f"{scheme}://{rest}"
    if scheme in {"tls", "https", "quic", "h3"}:
        fragment = ""
        if "#" in rest:
            rest, fragment = rest.split("#", 1)
            fragment = f"#{fragment}"
        path = ""
        if "/" in rest:
            hostport, path_part = rest.split("/", 1)
            path = f"/{path_part}"
        else:
            hostport = rest
        default_port = "853" if scheme in {"tls", "quic"} else "443"
        if hostport.startswith("["):
            bracket_end = hostport.find("]")
            if bracket_end != -1:
                host = hostport[: bracket_end + 1]
                tail = hostport[bracket_end + 1 :]
                if tail == f":{default_port}":
                    hostport = host
        elif hostport.count(":") == 1:
            host, port = hostport.rsplit(":", 1)
            if port == default_port:
                hostport = host
        return f"{scheme}://{hostport}{path}{fragment}"
    return value


def _format_dns_line(line: str) -> str:
    stripped = line.strip()
    if not stripped:
        return ""
    if stripped.startswith("- "):
        return _normalize_dns_url(stripped[2:])
    if ":" not in stripped:
        return ""
    scheme, rest = stripped.split(":", 1)
    scheme = scheme.strip().lower()
    rest = rest.strip()
    if scheme == "plain":
        parts = rest.split()
        if not parts:
            return ""
        host = parts[0]
        proto = parts[1].lower() if len(parts) > 1 else "udp/tcp"
        if proto == "udp":
            return f"udp://{host}"
        if proto == "tcp":
            return f"tcp://{host}"
        return host
    if scheme in {"tls", "https", "quic", "h3"}:
        # e.g. "9.9.9.9, port = 853, server-name: dns.quad9.net"
        host = rest.split(",", 1)[0].strip()
        port_m = re.search(r"port\s*=\s*(\d+)", rest)
        name_m = re.search(r"server-name\s*:\s*([^,\s]+)", rest)
        path_m = re.search(r"query-path\s*:\s*([^,\s]+)", rest)
        default_port = "853" if scheme in {"tls", "quic"} else "443"
        port = port_m.group(1) if port_m else ""
        host_fmt = f"[{host}]" if ":" in host and not host.startswith("[") else host
        if port and port != default_port:
            host_fmt = f"{host_fmt}:{port}"
        url = f"{scheme}://{host_fmt}"
        if path_m and scheme in {"https", "h3"}:
            path = path_m.group(1)
            if not path.startswith("/"):
                path = "/" + path
            url += path
        if name_m:
            url += f"#{name_m.group(1)}"
        return url
    return ""


def parse_dns_get(raw: str) -> dict[str, Any]:
    enabled = False
    servers: list[str] = []
    for line in str(raw or "").splitlines():
        stripped = line.strip()
        lower = stripped.lower()
        if lower == "servers:":
            continue
        if "custom dns" in lower:
            enabled = "enabled" in lower or _is_on(
                stripped.split(":", 1)[-1] if ":" in stripped else stripped
            )
            bracket = re.search(r"\[([^\]]+)\]", stripped)
            if bracket:
                for token in bracket.group(1).split():
                    if token and token not in servers:
                        servers.append(token)
        else:
            formatted = _format_dns_line(stripped)
            if formatted and formatted not in servers:
                servers.append(formatted)
    return {"customDns": enabled, "customDnsList": servers}


def parse_default_dns_get(raw: str) -> list[str]:
    servers: list[str] = []
    for line in str(raw or "").splitlines():
        stripped = line.strip()
        lower = stripped.lower()
        if (
            not stripped
            or lower.startswith("default dns")
            or lower.startswith("quad9:")
            or lower == "servers:"
        ):
            continue
        formatted = _format_dns_line(stripped)
        if formatted and formatted not in servers:
            servers.append(formatted)
    return servers


def parse_quad9_get(raw: str) -> dict[str, Any]:
    enabled = True
    found = False
    for line in str(raw or "").splitlines():
        if "quad9" in line.lower() and ":" in line:
            enabled = _is_on(line.split(":", 1)[-1])
            found = True
            break
    return {"defaultDnsQuad9": enabled if found else True}


def parse_socks5_status(raw: str) -> dict[str, Any]:
    state = "Disabled"
    socks_listen = ""
    rpc_listen = ""
    err = ""
    connections = 0
    for line in str(raw or "").splitlines():
        stripped = line.strip()
        lower = stripped.lower()
        if ":" not in stripped:
            continue
        val = stripped.split(":", 1)[1].strip()
        if lower.startswith("state:"):
            state = val or "Disabled"
        elif lower.startswith("socks5 listen address:") or lower.startswith("socks5 address:"):
            if val.lower() not in {"none", ""}:
                socks_listen = val.removeprefix("Some(").removesuffix(")")
        elif lower.startswith("http rpc listen address:") or lower.startswith("http rpc address:"):
            if val.lower() not in {"none", ""}:
                rpc_listen = val.removeprefix("Some(").removesuffix(")")
        elif lower.startswith("error:"):
            if val.lower() not in {"none", ""}:
                err = val
        elif lower.startswith("active connections:"):
            try:
                connections = max(0, int(val))
            except ValueError:
                connections = 0
    enabled = state.lower() not in {"disabled", "off", "unknown", ""}
    return {
        "socks5State": state,
        "socks5Enabled": enabled,
        "socks5Listen": socks_listen,
        "httpRpcListen": rpc_listen,
        "socks5Error": redact(err),
        "socks5Connections": connections,
    }


def parse_auto_connect_get(raw: str) -> dict[str, Any]:
    enabled = False
    for line in str(raw or "").splitlines():
        if "auto-connect" in line.lower() and ":" in line:
            enabled = _is_on(line.split(":", 1)[-1])
            break
    return {"autoConnect": enabled}


def parse_geo_exclusion_get(raw: str) -> dict[str, Any]:
    enabled = False
    countries = ""
    for line in str(raw or "").splitlines():
        stripped = line.strip()
        lower = stripped.lower()
        if lower.startswith("geo exclusion enabled:") or lower.startswith("geo exclusion:"):
            enabled = _is_on(stripped.split(":", 1)[-1])
        elif lower.startswith("excluded countries:"):
            val = stripped.split(":", 1)[-1].strip()
            if val and val.lower() not in {"(none)", "none"}:
                countries = " ".join(val.replace(",", " ").split())
    return {"geoExclusion": enabled, "geoExclusionCountries": countries}


def parse_sentry_get(raw: str) -> dict[str, Any]:
    enabled = False
    for line in str(raw or "").splitlines():
        if "sentry integration:" in line.lower():
            enabled = _is_on(line.split(":", 1)[-1])
            break
    return {"sentry": enabled}


def parse_network_stats_get(raw: str) -> dict[str, Any]:
    enabled = False
    for line in str(raw or "").splitlines():
        lower = line.strip().lower()
        if lower.startswith("anonymous network statistics collection:") or lower.startswith("network statistics:"):
            enabled = _is_on(line.split(":", 1)[-1])
            break
    return {"networkStats": enabled}


def derive_profile(
    two_hop: bool,
    circumvention: bool,
    entry_point: str = "",
    exit_point: str = "",
    *,
    fronting_mode: str = "",
    entry_auto: bool | None = None,
    exit_auto: bool | None = None,
    entry_exclude_user: bool | None = None,
    exit_exclude_user: bool | None = None,
    entry_random: bool | None = None,
    exit_random: bool | None = None,
    entry_country: str = "",
    exit_country: str = "",
) -> str:
    if entry_country or exit_country:
        return "custom"

    has_detailed_gateway = (
        entry_auto is not None
        or exit_auto is not None
        or entry_random is not None
        or exit_random is not None
    )
    if has_detailed_gateway and (entry_auto or exit_auto or entry_random or exit_random):
        e_auto = bool(entry_auto)
        x_auto = bool(exit_auto)
        e_ex = bool(entry_exclude_user)
        x_ex = bool(exit_exclude_user)
        e_rand = bool(entry_random)
        x_rand = bool(exit_random)
        f_always = str(fronting_mode or "").lower() == "always"

        if not two_hop:
            if e_auto and x_auto and e_ex and x_ex and not f_always:
                return "most-private"
            return "custom"

        if e_rand and (x_rand or (x_auto and x_ex)) and not f_always:
            return "random"
        if e_auto and x_auto and e_ex and x_ex:
            if f_always or circumvention:
                return "safest"
            return "custom"
        if e_auto and x_auto and not e_ex and not x_ex:
            if not f_always:
                return "fastest"
            return "custom"
        return "custom"

    if not two_hop:
        return "most-private"
    entry_lower = str(entry_point or "").lower()
    exit_lower = str(exit_point or "").lower()
    if "random" in entry_lower or "random" in exit_lower:
        return "random"
    if circumvention or str(fronting_mode or "").lower() == "always":
        return "safest"
    return "fastest"


_PROFILE_SUPPORTED: bool | None = None


def is_profile_supported() -> bool:
    global _PROFILE_SUPPORTED
    if _PROFILE_SUPPORTED is not None:
        return _PROFILE_SUPPORTED
    code, _, _ = run_vpnc(["profile", "--help"], timeout=5)
    _PROFILE_SUPPORTED = (code == 0)
    return _PROFILE_SUPPORTED




def _is_on(value: str) -> bool:
    token = str(value or "").strip().split()[0].lower() if str(value or "").strip() else ""
    return token in {"on", "true", "1", "yes", "allow", "enabled"}


def _to_number(value: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    if number.is_integer():
        return float(int(number))
    return number


def _iso_from_seconds(seconds: str) -> str:
    try:
        ts = int(seconds)
    except (TypeError, ValueError):
        return ""
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _iso_from_datetime(raw: str) -> str:
    text = str(raw or "").strip().rstrip(",")
    if not text:
        return ""
    match = RESET_DT_RE.search(text)
    if not match:
        return ""
    try:
        dt = datetime(
            int(match.group(1)),
            int(match.group(2)),
            int(match.group(3)),
            int(match.group(4)),
            int(match.group(5)),
            int(match.group(6) or 0),
            tzinfo=timezone.utc,
        )
    except ValueError:
        return ""
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_reset_utc(raw: str) -> str:
    text = str(raw or "")
    seconds = RESET_SECONDS_RE.search(text)
    if seconds:
        return _iso_from_seconds(seconds.group(1))
    quoted = RESET_QUOTED_RE.search(text)
    if quoted:
        parsed = _iso_from_datetime(quoted.group(1))
        return parsed or quoted.group(1).strip()
    bare = RESET_BARE_RE.search(text)
    if bare:
        return _iso_from_datetime(bare.group(1))
    return ""


def _subscription_section(text: str) -> str:
    header = SUMMARY_SUB_HEADER_RE.search(text)
    if not header:
        return ""
    lines: list[str] = []
    for line in text[header.end() :].lstrip("\r\n").splitlines():
        if not line.strip():
            break
        if not line[:1].isspace():
            break
        lines.append(line)
    return "\n".join(lines)


def parse_account_summary(raw: str) -> dict[str, Any]:
    text = str(raw or "")
    used_match = USED_GB_RE.search(text)
    limit_match = LIMIT_GB_RE.search(text)
    used_of_match = SUMMARY_USED_OF_RE.search(text)
    if used_match:
        used = _to_number(used_match.group(1))
    elif used_of_match:
        used = _to_number(used_of_match.group(1))
    else:
        used = 0.0
    if limit_match:
        limit = _to_number(limit_match.group(1))
    elif used_of_match:
        limit = _to_number(used_of_match.group(2))
    else:
        limit = 0.0
    unavailable = bool(UNAVAILABLE_RE.search(text) or SUMMARY_NO_DATA_RE.search(text))
    quota_known = (not unavailable) and limit > 0
    reset_utc = parse_reset_utc(text)
    if not reset_utc:
        resets_m = SUMMARY_RESETS_RE.search(text)
        if resets_m:
            reset_utc = _iso_from_datetime(resets_m.group(1))
    sub_status_m = SUB_STATUS_RE.search(text)
    sub_valid_m = SUB_VALID_UNTIL_RE.search(text)
    sub_section = _subscription_section(text)
    sub_status = sub_status_m.group(1).strip() if sub_status_m else ""
    sub_valid_until = _iso_from_seconds(sub_valid_m.group(1)) if sub_valid_m else ""
    if sub_section:
        if not sub_status:
            m = SUMMARY_SUB_STATUS_RE.search(sub_section)
            if m:
                sub_status = m.group(1).strip()
        if not sub_valid_until:
            m = SUMMARY_SUB_VALID_UNTIL_RE.search(sub_section)
            if m:
                sub_valid_until = _iso_from_datetime(m.group(1))
    rem_dev_m = REMAINING_DEVICES_RE.search(text) or SUMMARY_DEVICES_RE.search(text)
    return {
        "usedGb": used,
        "limitGb": limit,
        "resetUtc": reset_utc,
        "quotaKnown": quota_known,
        "subscriptionStatus": sub_status,
        "subscriptionValidUntilUtc": sub_valid_until,
        "remainingDevices": int(rem_dev_m.group(1)) if rem_dev_m else 0,
    }


def parse_account_usage(raw: str) -> dict[str, Any]:
    return parse_account_summary(raw)


def parse_account_get(raw: str) -> dict[str, Any]:
    text = str(raw or "")
    identity = ""
    for line in text.splitlines():
        stripped = line.strip()
        lower = stripped.lower()
        if lower.startswith("account identity:") or lower.startswith("identity:"):
            identity = stripped.split(":", 1)[1].strip()
            break
    account_set = identity.lower() not in {"", "unset", "none"}
    compact = text.replace(" ", "")
    return {
        "accountSet": account_set,
        "bandwidthExceeded": "BandwidthExceeded" in compact or "bandwidth exceeded" in text.lower(),
    }


def default_snapshot() -> dict[str, Any]:
    return {
        "ok": True,
        "installed": False,
        "daemon": False,
        "running": False,
        "connecting": False,
        "statusText": "Unavailable",
        "state": "Unknown",
        "twoHop": False,
        "ipv6": True,
        "circumvention": False,
        "bridgeMode": "off",
        "transportPreference": "auto",
        "frontingMode": "onRetry",
        "gatewayIndependence": False,
        "lanAllow": True,
        "adBlock": False,
        "customDns": False,
        "customDnsList": [],
        "defaultDnsList": [],
        "defaultDnsQuad9": True,
        "entryCountry": "",
        "exitCountry": "",
        "connectedEntryCountry": "",
        "connectedExitCountry": "",
        "userCountry": "",
        "entryAuto": False,
        "exitAuto": False,
        "entryExcludeUser": False,
        "exitExcludeUser": False,
        "entryRandom": False,
        "exitRandom": False,
        "residentialExit": False,
        "accountSet": False,
        "bandwidthExceeded": False,
        "usedGb": 0,
        "limitGb": 0,
        "resetUtc": "",
        "quotaKnown": False,
        "quotaPercent": 0,
        "subscriptionStatus": "",
        "subscriptionValidUntilUtc": "",
        "remainingDevices": 0,
        "entryCountries": [],
        "exitCountries": [],
        "recentEntry": [],
        "recentExit": [],
        "profile": "fastest",
        "profileSupported": False,
        "geoExclusion": False,
        "geoExclusionCountries": "",
        "sentry": False,
        "networkStats": False,
        "autoConnect": False,
        "mixnetLoopCoverDelay": None,
        "mixnetAveragePacketDelay": None,
        "mixnetMessageSendingDelay": None,
        "mixnetDisablePoissonRate": False,
        "mixnetDisableBackgroundCover": False,
        "socks5State": "Disabled",
        "socks5Enabled": False,
        "socks5Listen": "",
        "httpRpcListen": "",
        "socks5Error": "",
        "socks5Connections": 0,
        "lastError": "",
    }


def merge_snapshot(
    *,
    installed: bool,
    daemon: bool = False,
    status: dict[str, Any] | None = None,
    gateway: dict[str, Any] | None = None,
    tunnel: dict[str, Any] | None = None,
    lan: dict[str, Any] | None = None,
    adblock: dict[str, Any] | None = None,
    dns: dict[str, Any] | None = None,
    default_dns: list[str] | None = None,
    quad9: dict[str, Any] | None = None,
    account: dict[str, Any] | None = None,
    summary: dict[str, Any] | None = None,
    geo_exclusion: dict[str, Any] | None = None,
    sentry: dict[str, Any] | None = None,
    network_stats: dict[str, Any] | None = None,
    auto_connect: dict[str, Any] | None = None,
    socks5: dict[str, Any] | None = None,
    extras: dict[str, Any] | None = None,
    entry_countries: list[dict[str, Any]] | None = None,
    exit_countries: list[dict[str, Any]] | None = None,
    entry_id_map: dict[str, str] | None = None,
    exit_id_map: dict[str, str] | None = None,
    user_country: str = "",
    recent_entry: list[str] | None = None,
    recent_exit: list[str] | None = None,
    last_error: str = "",
) -> dict[str, Any]:
    snap = default_snapshot()
    snap["installed"] = bool(installed)
    snap["daemon"] = bool(daemon)
    if not installed:
        snap["statusText"] = "Not installed"
        snap["state"] = "Unavailable"
        return snap
    if not daemon and last_error:
        snap["statusText"] = "Daemon unavailable"
        snap["state"] = "Unavailable"
        snap["lastError"] = redact(last_error)
        snap["ok"] = False
        return snap

    status = status or {}
    gateway = gateway or {}
    tunnel = tunnel or {}
    lan = lan or {}
    adblock = adblock or {}
    dns = dns or {}
    quad9 = quad9 or {}
    account = account or {}
    summary = summary or {}
    auto_connect = auto_connect or {}
    socks5 = socks5 or {}
    extras = extras or {}

    snap["running"] = bool(status.get("running"))
    snap["connecting"] = bool(status.get("connecting"))
    snap["state"] = str(status.get("state") or snap["state"])
    snap["statusText"] = redact(str(status.get("statusText") or snap["statusText"]))
    snap["twoHop"] = bool(tunnel.get("twoHop"))
    snap["ipv6"] = bool(tunnel.get("ipv6", True))
    snap["bridgeMode"] = str(tunnel.get("bridgeMode") or ("on" if tunnel.get("circumvention") else "off"))
    snap["circumvention"] = snap["bridgeMode"] != "off" or bool(tunnel.get("circumvention"))
    snap["transportPreference"] = str(tunnel.get("transportPreference") or "auto")
    snap["frontingMode"] = str(extras.get("frontingMode") or "onRetry")
    snap["gatewayIndependence"] = bool(tunnel.get("gatewayIndependence"))
    snap["mixnetLoopCoverDelay"] = tunnel.get("mixnetLoopCoverDelay")
    snap["mixnetAveragePacketDelay"] = tunnel.get("mixnetAveragePacketDelay")
    snap["mixnetMessageSendingDelay"] = tunnel.get("mixnetMessageSendingDelay")
    snap["mixnetDisablePoissonRate"] = bool(tunnel.get("mixnetDisablePoissonRate", False))
    snap["mixnetDisableBackgroundCover"] = bool(tunnel.get("mixnetDisableBackgroundCover", False))

    mix_extra = extras.get("mixnetTraffic") if isinstance(extras.get("mixnetTraffic"), dict) else None
    if mix_extra:
        if snap["mixnetLoopCoverDelay"] is None:
            snap["mixnetLoopCoverDelay"] = mix_extra.get("loopCoverDelay")
        if snap["mixnetAveragePacketDelay"] is None:
            snap["mixnetAveragePacketDelay"] = mix_extra.get("averagePacketDelay")
        if snap["mixnetMessageSendingDelay"] is None:
            snap["mixnetMessageSendingDelay"] = mix_extra.get("messageSendingDelay")
        snap["mixnetDisablePoissonRate"] = bool(
            mix_extra.get("disablePoissonRate", snap["mixnetDisablePoissonRate"])
        )
        snap["mixnetDisableBackgroundCover"] = bool(
            mix_extra.get("disableBackgroundCoverTraffic", snap["mixnetDisableBackgroundCover"])
        )

    snap["lanAllow"] = bool(lan.get("lanAllow", True))
    snap["adBlock"] = bool(adblock.get("adBlock"))
    snap["customDns"] = bool(dns.get("customDns"))
    snap["customDnsList"] = list(dns.get("customDnsList") or [])
    snap["defaultDnsList"] = list(default_dns or [])
    snap["defaultDnsQuad9"] = bool(quad9.get("defaultDnsQuad9", True))

    snap["entryCountry"] = str(gateway.get("entryCountry") or "")
    snap["exitCountry"] = str(gateway.get("exitCountry") or "")
    conn_entry_id = str(status.get("connectedEntryId") or "")
    conn_exit_id = str(status.get("connectedExitId") or "")
    conn_entry_cc = (entry_id_map or {}).get(conn_entry_id, "")
    conn_exit_cc = (exit_id_map or {}).get(conn_exit_id, "")
    if snap["running"]:
        if not conn_entry_cc and snap["entryCountry"]:
            conn_entry_cc = snap["entryCountry"]
        if not conn_exit_cc and snap["exitCountry"]:
            conn_exit_cc = snap["exitCountry"]
    snap["connectedEntryCountry"] = conn_entry_cc
    snap["connectedExitCountry"] = conn_exit_cc
    snap["userCountry"] = str(user_country or "").upper()
    snap["entryAuto"] = bool(gateway.get("entryAuto"))
    snap["exitAuto"] = bool(gateway.get("exitAuto"))
    snap["entryExcludeUser"] = bool(gateway.get("entryExcludeUser"))
    snap["exitExcludeUser"] = bool(gateway.get("exitExcludeUser"))
    snap["entryRandom"] = bool(gateway.get("entryRandom"))
    snap["exitRandom"] = bool(gateway.get("exitRandom"))
    snap["residentialExit"] = bool(gateway.get("residentialExit"))

    snap["accountSet"] = bool(account.get("accountSet"))
    snap["bandwidthExceeded"] = bool(
        status.get("bandwidthExceeded") or account.get("bandwidthExceeded")
    )
    snap["usedGb"] = summary.get("usedGb", 0) or 0
    snap["limitGb"] = summary.get("limitGb", 0) or 0
    snap["resetUtc"] = str(summary.get("resetUtc") or "")
    snap["quotaKnown"] = bool(summary.get("quotaKnown"))
    snap["subscriptionStatus"] = str(summary.get("subscriptionStatus") or "")
    snap["subscriptionValidUntilUtc"] = str(summary.get("subscriptionValidUntilUtc") or "")
    snap["remainingDevices"] = int(summary.get("remainingDevices") or 0)
    limit = float(snap["limitGb"] or 0)
    used = float(snap["usedGb"] or 0)
    snap["quotaPercent"] = round((used / limit) * 100, 1) if limit > 0 else 0
    snap["entryCountries"] = entry_countries or []
    snap["exitCountries"] = exit_countries or []
    snap["recentEntry"] = recent_entry or []
    snap["recentExit"] = recent_exit or []

    geo_exclusion = geo_exclusion or {}
    sentry = sentry or {}
    network_stats = network_stats or {}
    snap["geoExclusion"] = bool(geo_exclusion.get("geoExclusion"))
    snap["geoExclusionCountries"] = str(geo_exclusion.get("geoExclusionCountries") or "")
    snap["sentry"] = bool(sentry.get("sentry", False))
    snap["networkStats"] = bool(network_stats.get("networkStats", False))
    snap["autoConnect"] = bool(auto_connect.get("autoConnect", False))
    snap["socks5State"] = str(socks5.get("socks5State") or "Disabled")
    snap["socks5Enabled"] = bool(socks5.get("socks5Enabled", False))
    snap["socks5Listen"] = str(socks5.get("socks5Listen") or "")
    snap["httpRpcListen"] = str(socks5.get("httpRpcListen") or "")
    snap["socks5Error"] = str(socks5.get("socks5Error") or "")
    snap["socks5Connections"] = int(socks5.get("socks5Connections") or 0)

    snap["profile"] = derive_profile(
        snap["twoHop"],
        snap["circumvention"],
        "Random" if gateway.get("entryRandom") else snap["entryCountry"],
        "Random" if gateway.get("exitRandom") else snap["exitCountry"],
        fronting_mode=snap["frontingMode"],
        entry_auto=gateway.get("entryAuto"),
        exit_auto=gateway.get("exitAuto"),
        entry_exclude_user=gateway.get("entryExcludeUser"),
        exit_exclude_user=gateway.get("exitExcludeUser"),
        entry_random=gateway.get("entryRandom"),
        exit_random=gateway.get("exitRandom"),
        entry_country=snap["entryCountry"],
        exit_country=snap["exitCountry"],
    )
    snap["profileSupported"] = bool(is_profile_supported())

    snap["lastError"] = redact(last_error) or str(status.get("lastError") or "")
    if last_error:
        snap["ok"] = False
    return snap


def run_vpnc(args: list[str], timeout: int = 20) -> tuple[int, str, str]:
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


def _read_list_cache(kind: str) -> tuple[list[dict[str, Any]] | None, bool]:
    path = cache_dir() / f"gateways-{kind}.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None, False
    rows = payload.get("countries") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        return None, False
    if rows and not all(isinstance(row, dict) and "highCount" in row for row in rows):
        return rows, False
    try:
        age = datetime.now(tz=timezone.utc).timestamp() - path.stat().st_mtime
    except OSError:
        return rows, False
    return rows, age <= list_ttl_sec()


def _write_list_cache(kind: str, rows: list[dict[str, Any]]) -> None:
    path = cache_dir() / f"gateways-{kind}.json"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"kind": kind, "countries": rows}, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp.replace(path)
    except OSError:
        return


def _read_id_cache(kind: str) -> tuple[dict[str, str] | None, bool]:
    path = cache_dir() / f"gateway-ids-{kind}.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None, False
    ids = payload.get("ids") if isinstance(payload, dict) else None
    if not isinstance(ids, dict):
        return None, False
    try:
        age = datetime.now(tz=timezone.utc).timestamp() - path.stat().st_mtime
    except OSError:
        return ids, False
    return ids, age <= list_ttl_sec()


def _write_id_cache(kind: str, ids: dict[str, str]) -> None:
    path = cache_dir() / f"gateway-ids-{kind}.json"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"kind": kind, "ids": ids}, ensure_ascii=False),
            encoding="utf-8",
        )
        tmp.replace(path)
    except OSError:
        return


def fetch_gateway_countries(kind: str, *, force: bool = False) -> list[dict[str, Any]]:
    cached, fresh = _read_list_cache(kind)
    cached_ids, fresh_ids = _read_id_cache(kind)
    if cached is not None and fresh and cached_ids is not None and fresh_ids and not force:
        return cached
    _code, out, _err = run_vpnc(["gateway", "list", kind], timeout=40)
    rows = parse_gateway_list_countries(out)
    id_map = parse_gateway_id_map(out)
    if rows:
        _write_list_cache(kind, rows)
        if id_map:
            _write_id_cache(kind, id_map)
        return rows
    return cached or []


def collect_gateway_id_maps(two_hop: bool) -> tuple[dict[str, str], dict[str, str]]:
    if two_hop:
        ids, _fresh = _read_id_cache("wg")
        mapping = ids or {}
        return mapping, mapping
    entry_ids, _ = _read_id_cache("mixnet-entry")
    exit_ids, _ = _read_id_cache("mixnet-exit")
    return entry_ids or {}, exit_ids or {}


def collect_gateway_countries(
    two_hop: bool, *, force: bool = False
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if two_hop:
        rows = fetch_gateway_countries("wg", force=force)
        return rows, rows
    with ThreadPoolExecutor(max_workers=2) as pool:
        entry_future = pool.submit(
            fetch_gateway_countries, "mixnet-entry", force=force
        )
        exit_future = pool.submit(
            fetch_gateway_countries, "mixnet-exit", force=force
        )
        return entry_future.result(), exit_future.result()


def collect_snapshot(*, refresh_lists: bool = False) -> dict[str, Any]:
    if not shutil.which("nym-vpnc"):
        return merge_snapshot(installed=False)

    status_code, status_out, status_err = run_vpnc(["status"])
    daemon_error = _combined(status_out, status_err)
    if status_code != 0:
        return merge_snapshot(
            installed=True,
            daemon=False,
            last_error=daemon_error.strip() or "Daemon unavailable",
        )

    daemon = True
    with ThreadPoolExecutor(max_workers=15) as pool:
        gateway_future = pool.submit(run_vpnc, ["gateway", "get"])
        tunnel_future = pool.submit(run_vpnc, ["tunnel", "get"])
        lan_future = pool.submit(run_vpnc, ["lan", "get"])
        adblock_future = pool.submit(run_vpnc, ["ad-block", "get"])
        dns_custom_future = pool.submit(run_vpnc, ["dns", "custom", "get"])
        default_dns_future = pool.submit(run_vpnc, ["dns", "default", "get"])
        quad9_future = pool.submit(run_vpnc, ["dns", "default", "quad9", "get"])
        account_future = pool.submit(run_vpnc, ["account", "get"])
        summary_future = pool.submit(run_vpnc, ["account", "summary"])
        geo_future = pool.submit(run_vpnc, ["geo-exclusion", "get"])
        sentry_future = pool.submit(run_vpnc, ["sentry", "get"])
        stats_future = pool.submit(run_vpnc, ["network-stats", "get"])
        auto_connect_future = pool.submit(run_vpnc, ["auto-connect", "get"])
        socks5_future = pool.submit(run_vpnc, ["socks5", "status"])
        extras_future = pool.submit(daemon_rpc.get_config_extras)

        gateway_code, gateway_out, gateway_err = gateway_future.result()
        tunnel_code, tunnel_out, tunnel_err = tunnel_future.result()
        lan_code, lan_out, lan_err = lan_future.result()
        adblock_code, adblock_out, adblock_err = adblock_future.result()
        dns_code, dns_out, dns_err = dns_custom_future.result()
        _ddns_code, ddns_out, ddns_err = default_dns_future.result()
        _q9_code, q9_out, q9_err = quad9_future.result()
        account_code, account_out, account_err = account_future.result()
        summary_code, summary_out, summary_err = summary_future.result()
        geo_code, geo_out, geo_err = geo_future.result()
        sentry_code, sentry_out, sentry_err = sentry_future.result()
        stats_code, stats_out, stats_err = stats_future.result()
        _ac_code, ac_out, ac_err = auto_connect_future.result()
        _s5_code, s5_out, s5_err = socks5_future.result()
        extras = extras_future.result()

    if dns_code != 0 and not dns_out.strip():
        dns_code, dns_out, dns_err = run_vpnc(["dns", "get"])

    summary = parse_account_summary(_combined(summary_out, summary_err))
    if not summary.get("quotaKnown"):
        usage_code, usage_out, usage_err = run_vpnc(["account", "usage"])
        if usage_code == 0 or usage_out.strip():
            fallback = parse_account_usage(_combined(usage_out, usage_err))
            if fallback.get("quotaKnown"):
                summary = fallback

    tunnel = parse_tunnel_get(_combined(tunnel_out, tunnel_err))
    two_hop = bool(tunnel.get("twoHop"))
    entry_countries, exit_countries = collect_gateway_countries(
        two_hop,
        force=refresh_lists,
    )
    entry_id_map, exit_id_map = collect_gateway_id_maps(two_hop)

    errors = []
    for code, err, out, label in (
        (status_code, status_err, status_out, "status"),
        (gateway_code, gateway_err, gateway_out, "gateway"),
        (tunnel_code, tunnel_err, tunnel_out, "tunnel"),
        (lan_code, lan_err, lan_out, "lan"),
        (adblock_code, adblock_err, adblock_out, "ad-block"),
        (dns_code, dns_err, dns_out, "dns"),
        (account_code, account_err, account_out, "account"),
        (summary_code, summary_err, summary_out, "summary"),
        (geo_code, geo_err, geo_out, "geo-exclusion"),
        (sentry_code, sentry_err, sentry_out, "sentry"),
        (stats_code, stats_err, stats_out, "network-stats"),
    ):
        if code not in (0, 127) and not out.strip():
            message = redact((err or out).strip())
            if message:
                errors.append(f"{label}: {message}")

    return merge_snapshot(
        installed=True,
        daemon=daemon,
        status=parse_status_line(status_out or status_err),
        gateway=parse_gateway_get(gateway_out),
        tunnel=tunnel,
        lan=parse_lan_get(_combined(lan_out, lan_err)),
        adblock=parse_adblock_get(_combined(adblock_out, adblock_err)),
        dns=parse_dns_get(_combined(dns_out, dns_err)),
        default_dns=parse_default_dns_get(_combined(ddns_out, ddns_err)),
        quad9=parse_quad9_get(_combined(q9_out, q9_err)),
        account=parse_account_get(account_out or account_err),
        summary=summary,
        geo_exclusion=parse_geo_exclusion_get(_combined(geo_out, geo_err)),
        sentry=parse_sentry_get(_combined(sentry_out, sentry_err)),
        network_stats=parse_network_stats_get(_combined(stats_out, stats_err)),
        auto_connect=parse_auto_connect_get(_combined(ac_out, ac_err)),
        socks5=parse_socks5_status(_combined(s5_out, s5_err)),
        extras=extras,
        entry_countries=entry_countries,
        exit_countries=exit_countries,
        entry_id_map=entry_id_map,
        exit_id_map=exit_id_map,
        user_country=detect_user_country(),
        last_error="; ".join(errors),
    )


def listen() -> int:
    binary = shutil.which("nym-vpnc")
    if not binary:
        json.dump(merge_snapshot(installed=False), sys.stdout)
        sys.stdout.write("\n")
        return 1
    try:
        proc = subprocess.Popen(
            [binary, "status", "--listen"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
    except OSError as exc:
        json.dump({"ok": False, "lastError": str(exc)}, sys.stdout)
        sys.stdout.write("\n")
        return 1
    if proc.stdout is None:
        json.dump({"ok": False, "lastError": "status listen produced no output"}, sys.stdout)
        sys.stdout.write("\n")
        return 1
    for line in proc.stdout:
        parsed = parse_status_line(line)
        if parsed.get("state") in {"Unknown", "Config"} and "State:" not in line:
            continue
        json.dump(parsed, sys.stdout)
        sys.stdout.write("\n")
        sys.stdout.flush()
    return proc.wait() or 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    refresh_lists = False
    listen_mode = False
    for arg in args:
        if arg in {"-h", "--help"}:
            print("Usage: status.py [--refresh-lists] [listen]")
            return 0
        if arg == "--refresh-lists":
            refresh_lists = True
        elif arg == "listen":
            listen_mode = True
        else:
            print(f"status.py: unknown argument: {arg}", file=sys.stderr)
            return 2
    if listen_mode:
        return listen()
    snapshot = collect_snapshot(refresh_lists=refresh_lists)
    json.dump(snapshot, sys.stdout)
    sys.stdout.write("\n")
    return 0 if snapshot.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
