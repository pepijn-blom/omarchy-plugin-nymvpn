import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import status as nymstatus  # noqa: E402


STATUS_CONNECTED = """State: Connected wg to 1.2.3.4:51820 [GWENTRY] → 5.6.7.8:51820 [GWEXIT]
"""

STATUS_DISCONNECTED = """State: Disconnected
"""

STATUS_CONNECTING = """State: Connecting wg, Establishing, try #1
"""

STATUS_ERROR_BANDWIDTH = """State: Error state: BandwidthExceeded
"""

STATUS_ERROR_MAX_DEVICES = """State: Error state: MaxDevicesReached
"""

STATUS_ERROR_CONNECTION_ATTEMPTS = """State: Error state: ConnectionAttemptsExceeded
"""

GATEWAY_GET = """Entry point: Country { two_letter_iso_country_code: "US" }
Exit point: Country { two_letter_iso_country_code: "JP" }
Residential exit: off
"""

GATEWAY_GET_RANDOM = """Entry point: Random
Exit point: Auto { exclude_entry_point_country: true, exclude_user_country: true }
Residential exit: on
"""

GATEWAY_LIST = """Gateways available for: Wg (3)
ID                                   Name                 Location                    Performance
abc                                  Berlin One           Berlin, Brandenburg [DE]    High
def                                  Tokyo Node           Tokyo [JP]                  Medium
ghi                                  Frankfurt Two        Frankfurt, Hesse [DE]       High
"""

TUNNEL_GET = """IPv6: on
Two-hop: on
Netstack: off
Circumvention transports: off
"""

ACCOUNT_SUMMARY = """VpnAccountSummary {
    traffic_used_gb: 12,
    traffic_limit_gb: 50,
    traffic_reset_time: Some(Time { seconds: 1781808000, nanos: 0 }),
    account_addr: "n1abcnotarealaddress000000000000000000",
    fair_usage_data_unavailable: false,
}
"""

ACCOUNT_SUMMARY_LIVE = """Some(
    VpnAccountSummary {
        traffic_used_gb: 0,
        traffic_limit_gb: 25000,
        traffic_reset_time: Some(
            2026-08-17 0:00:00.0 +00:00:00,
        ),
        fair_usage_data_unavailable: false,
        account_addr: "n1vqkyeuuw24yfdh54d3qz3dcpa0vd6m9puja2g0",
    },
)
"""

ACCOUNT_USAGE = """[
    NymVpnUsage {
        bandwidth_allowance_gb: 40.0,
        bandwidth_used_gb: 8.5,
        valid_until_utc: "2026-08-18T00:00:00Z",
    },
]
"""

ACCOUNT_GET_UNSET = """Account identity: unset
Canonical Account identity: unset
Account mode: None
Account state: LoggedOut
"""

ACCOUNT_GET_EXCEEDED = """Account identity: n1wlmrpa7ts7znz7nxvmxevaw65796cr6q6pht69
Canonical Account identity: n1wlmrpa7ts7znz7nxvmxevaw65796cr6q6pht69
Account mode: Some(Api)
Account state: Error(BandwidthExceeded { context: "SYNCING_STATE" })
"""


class ParseStatusLineTests(unittest.TestCase):
    def test_connected(self):
        parsed = nymstatus.parse_status_line(STATUS_CONNECTED)
        self.assertTrue(parsed["running"])
        self.assertFalse(parsed["connecting"])
        self.assertEqual(parsed["state"], "Connected")
        self.assertIn("Connected", parsed["statusText"])

    def test_disconnected(self):
        parsed = nymstatus.parse_status_line(STATUS_DISCONNECTED)
        self.assertFalse(parsed["running"])
        self.assertFalse(parsed["connecting"])
        self.assertEqual(parsed["state"], "Disconnected")

    def test_connecting(self):
        parsed = nymstatus.parse_status_line(STATUS_CONNECTING)
        self.assertFalse(parsed["running"])
        self.assertTrue(parsed["connecting"])
        self.assertEqual(parsed["state"], "Connecting")

    def test_bandwidth_error(self):
        parsed = nymstatus.parse_status_line(STATUS_ERROR_BANDWIDTH)
        self.assertFalse(parsed["running"])
        self.assertFalse(parsed["connecting"])
        self.assertTrue(parsed["bandwidthExceeded"])
        self.assertEqual(parsed["state"], "Error")
        self.assertEqual(parsed["lastError"], "Data allowance exceeded")

    def test_max_devices_error(self):
        parsed = nymstatus.parse_status_line(STATUS_ERROR_MAX_DEVICES)
        self.assertFalse(parsed["running"])
        self.assertFalse(parsed["connecting"])
        self.assertEqual(parsed["state"], "Error")
        self.assertEqual(parsed["lastError"], "Device limit reached")
        self.assertEqual(parsed["statusText"], "Device limit reached")

    def test_connection_attempts_error(self):
        parsed = nymstatus.parse_status_line(STATUS_ERROR_CONNECTION_ATTEMPTS)
        self.assertFalse(parsed["running"])
        self.assertFalse(parsed["connecting"])
        self.assertEqual(parsed["state"], "Error")
        self.assertEqual(parsed["lastError"], "Connection failed (network drop or unreachable)")
        self.assertEqual(parsed["statusText"], "Connection failed (network drop or unreachable)")


class ParseGatewayTests(unittest.TestCase):
    def test_country_points(self):
        parsed = nymstatus.parse_gateway_get(GATEWAY_GET)
        self.assertEqual(parsed["entryCountry"], "US")
        self.assertEqual(parsed["exitCountry"], "JP")
        self.assertFalse(parsed["residentialExit"])

    def test_non_country_points(self):
        parsed = nymstatus.parse_gateway_get(GATEWAY_GET_RANDOM)
        self.assertEqual(parsed["entryCountry"], "")
        self.assertEqual(parsed["exitCountry"], "")
        self.assertTrue(parsed["residentialExit"])
        self.assertTrue(parsed["entryRandom"])
        self.assertFalse(parsed["exitRandom"])

    def test_random_profile_derived(self):
        snap = nymstatus.merge_snapshot(
            installed=True,
            daemon=True,
            status=nymstatus.parse_status_line(STATUS_DISCONNECTED),
            gateway=nymstatus.parse_gateway_get(GATEWAY_GET_RANDOM),
            tunnel=nymstatus.parse_tunnel_get(TUNNEL_GET),
        )
        self.assertEqual(snap["profile"], "random")

    def test_list_unique_countries(self):
        countries = nymstatus.parse_gateway_list_countries(GATEWAY_LIST)
        codes = [row["code"] for row in countries]
        self.assertEqual(codes, ["DE", "JP"])
        self.assertEqual(countries[0]["count"], 2)
        self.assertEqual(countries[0]["name"], "Germany")
        self.assertEqual(countries[1]["name"], "Japan")

    def test_unknown_iso_falls_back_to_code(self):
        rows = nymstatus.parse_gateway_list_countries("Somewhere [ZZ]")
        self.assertEqual(rows[0]["name"], "ZZ")

    def test_live_missing_names_are_resolved(self):
        rows = nymstatus.parse_gateway_list_countries("Tirana [AL]\nYerevan [AM]\nPristina [XK]")
        names = {row["code"]: row["name"] for row in rows}
        self.assertEqual(names["AL"], "Albania")
        self.assertEqual(names["AM"], "Armenia")
        self.assertEqual(names["XK"], "Kosovo")


LAN_GET = """Local network policy: allow
"""

LAN_GET_BLOCK = """Local network policy: block
"""

ADBLOCK_GET = """Ad blocking: on
"""

DNS_GET = """Custom DNS: Enabled [1.1.1.1 1.0.0.1]
"""

DNS_GET_OFF = """Custom DNS: Disabled
"""


class ParseTunnelAndAccountTests(unittest.TestCase):
    def test_two_hop_on(self):
        parsed = nymstatus.parse_tunnel_get(TUNNEL_GET)
        self.assertTrue(parsed["twoHop"])
        self.assertTrue(parsed["ipv6"])
        self.assertFalse(parsed["circumvention"])

    def test_lan_allow(self):
        self.assertTrue(nymstatus.parse_lan_get(LAN_GET)["lanAllow"])
        self.assertFalse(nymstatus.parse_lan_get(LAN_GET_BLOCK)["lanAllow"])

    def test_adblock(self):
        self.assertTrue(nymstatus.parse_adblock_get(ADBLOCK_GET)["adBlock"])
        self.assertFalse(nymstatus.parse_adblock_get("Ad blocking: off")["adBlock"])

    def test_dns(self):
        self.assertTrue(nymstatus.parse_dns_get(DNS_GET)["customDns"])
        self.assertFalse(nymstatus.parse_dns_get(DNS_GET_OFF)["customDns"])

    def test_account_summary_quota(self):
        parsed = nymstatus.parse_account_summary(ACCOUNT_SUMMARY)
        self.assertEqual(parsed["usedGb"], 12)
        self.assertEqual(parsed["limitGb"], 50)
        self.assertTrue(parsed["quotaKnown"])
        self.assertEqual(parsed["resetUtc"], "2026-06-18T18:40:00Z")

    def test_live_account_summary_reset_time(self):
        parsed = nymstatus.parse_account_summary(ACCOUNT_SUMMARY_LIVE)
        self.assertEqual(parsed["usedGb"], 0)
        self.assertEqual(parsed["limitGb"], 25000)
        self.assertTrue(parsed["quotaKnown"])
        self.assertEqual(parsed["resetUtc"], "2026-08-17T00:00:00Z")

    def test_account_usage_fallback(self):
        parsed = nymstatus.parse_account_usage(ACCOUNT_USAGE)
        self.assertEqual(parsed["usedGb"], 8.5)
        self.assertEqual(parsed["limitGb"], 40.0)
        self.assertTrue(parsed["quotaKnown"])
        self.assertEqual(parsed["resetUtc"], "2026-08-18T00:00:00Z")

    def test_account_unset(self):
        parsed = nymstatus.parse_account_get(ACCOUNT_GET_UNSET)
        self.assertFalse(parsed["accountSet"])
        self.assertNotIn("accountIdentity", parsed)

    def test_account_bandwidth_exceeded(self):
        parsed = nymstatus.parse_account_get(ACCOUNT_GET_EXCEEDED)
        self.assertTrue(parsed["accountSet"])
        self.assertTrue(parsed["bandwidthExceeded"])
        self.assertNotIn("accountIdentity", parsed)


class PrivacyTests(unittest.TestCase):
    def test_redact_account_address(self):
        raw = "account_addr: n1vqkyeuuw24yfdh54d3qz3dcpa0vd6m9puja2g0 failed"
        self.assertNotIn("n1vqkyeuuw24yfdh54d3qz3dcpa0vd6m9puja2g0", nymstatus.redact(raw))
        self.assertIn("n1…", nymstatus.redact(raw))


class MergeSnapshotTests(unittest.TestCase):
    def test_not_installed(self):
        snap = nymstatus.merge_snapshot(installed=False)
        self.assertTrue(snap["ok"])
        self.assertFalse(snap["installed"])
        self.assertEqual(snap["statusText"], "Not installed")
        self.assertNotIn("accountIdentity", snap)

    def test_connected_with_quota(self):
        snap = nymstatus.merge_snapshot(
            installed=True,
            daemon=True,
            status=nymstatus.parse_status_line(STATUS_CONNECTED),
            gateway=nymstatus.parse_gateway_get(GATEWAY_GET),
            tunnel=nymstatus.parse_tunnel_get(TUNNEL_GET),
            account=nymstatus.parse_account_get(ACCOUNT_GET_EXCEEDED),
            summary=nymstatus.parse_account_summary(ACCOUNT_SUMMARY),
            entry_countries=nymstatus.parse_gateway_list_countries(GATEWAY_LIST),
            exit_countries=nymstatus.parse_gateway_list_countries(GATEWAY_LIST),
        )
        self.assertTrue(snap["running"])
        self.assertTrue(snap["twoHop"])
        self.assertEqual(snap["entryCountry"], "US")
        self.assertEqual(snap["exitCountry"], "JP")
        self.assertEqual(snap["usedGb"], 12)
        self.assertEqual(snap["limitGb"], 50)
        self.assertAlmostEqual(snap["quotaPercent"], 24.0)
        self.assertTrue(snap["bandwidthExceeded"])
        self.assertNotIn("accountIdentity", snap)
        self.assertNotIn("n1wlmrpa7ts7znz7nxvmxevaw65796cr6q6pht69", json.dumps(snap))

    def test_max_devices_error_is_not_running(self):
        snap = nymstatus.merge_snapshot(
            installed=True,
            daemon=True,
            status=nymstatus.parse_status_line(STATUS_ERROR_MAX_DEVICES),
            account=nymstatus.parse_account_get(ACCOUNT_GET_EXCEEDED),
        )
        self.assertFalse(snap["running"])
        self.assertFalse(snap["connecting"])
        self.assertEqual(snap["state"], "Error")
        self.assertEqual(snap["lastError"], "Device limit reached")
        self.assertEqual(snap["statusText"], "Device limit reached")


class CollectSnapshotTests(unittest.TestCase):
    def test_status_failure_does_not_call_child_commands(self):
        calls: list[list[str]] = []

        def fake_run_vpnc(args: list[str], timeout: int = 20):
            calls.append(args)
            if args == ["status"]:
                return 1, "", "Failed to connect to daemon"
            return 0, "", ""

        with mock.patch.object(nymstatus.shutil, "which", return_value="/usr/bin/nym-vpnc"), \
             mock.patch.object(nymstatus, "run_vpnc", side_effect=fake_run_vpnc):
            snap = nymstatus.collect_snapshot()

        self.assertEqual(calls, [["status"]])
        self.assertFalse(snap["ok"])
        self.assertFalse(snap["daemon"])
        self.assertEqual(snap["statusText"], "Daemon unavailable")
    def test_two_hop_reuses_one_wg_list(self):
        calls: list[str] = []

        def fake_fetch(kind: str, *, force: bool = False):
            calls.append(kind)
            return [{"code": "US", "name": "United States", "count": 1}]

        with mock.patch.object(nymstatus, "fetch_gateway_countries", side_effect=fake_fetch):
            entry, exit_rows = nymstatus.collect_gateway_countries(True)

        self.assertEqual(calls, ["wg"])
        self.assertEqual(entry, exit_rows)

    def test_mixnet_fetches_both_lists(self):
        calls: list[str] = []

        def fake_fetch(kind: str, *, force: bool = False):
            calls.append(kind)
            return [{"code": "NL", "name": "Netherlands", "count": 1}]

        with mock.patch.object(nymstatus, "fetch_gateway_countries", side_effect=fake_fetch):
            nymstatus.collect_gateway_countries(False)

        self.assertEqual(sorted(calls), ["mixnet-entry", "mixnet-exit"])

    def test_cache_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict("os.environ", {"OMARCHY_NYMVPN_CACHE": tmp, "OMARCHY_NYMVPN_LIST_TTL": "60"}):
                rows = [{"code": "NL", "name": "Netherlands", "count": 2, "highCount": 2}]
                nymstatus._write_list_cache("wg", rows)
                cached, fresh = nymstatus._read_list_cache("wg")
                self.assertTrue(fresh)
                self.assertEqual(cached, rows)


class MainTests(unittest.TestCase):
    def test_unknown_argument(self):
        stderr = io.StringIO()
        with mock.patch.object(sys, "stderr", stderr):
            code = nymstatus.main(["--wat"])
        self.assertEqual(code, 2)
        self.assertIn("unknown argument", stderr.getvalue())

    def test_help(self):
        stdout = io.StringIO()
        with mock.patch.object(sys, "stdout", stdout):
            code = nymstatus.main(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("Usage:", stdout.getvalue())


class ParseNewFeaturesTests(unittest.TestCase):
    def test_geo_exclusion(self):
        raw = "Geo Exclusion enabled:    yes\nListen port:      1081\nExcluded countries: CN, RU\n"
        parsed = nymstatus.parse_geo_exclusion_get(raw)
        self.assertTrue(parsed["geoExclusion"])
        self.assertEqual(parsed["geoExclusionCountries"], "CN RU")

        raw_off = "Geo Exclusion enabled:    no\nListen port:      1081\nExcluded countries: (none)\n"
        parsed_off = nymstatus.parse_geo_exclusion_get(raw_off)
        self.assertFalse(parsed_off["geoExclusion"])
        self.assertEqual(parsed_off["geoExclusionCountries"], "")

    def test_sentry(self):
        self.assertTrue(nymstatus.parse_sentry_get("Sentry integration: on\n")["sentry"])
        self.assertFalse(nymstatus.parse_sentry_get("Sentry integration: off\n")["sentry"])
        self.assertFalse(nymstatus.parse_sentry_get("")["sentry"])
        self.assertFalse(nymstatus.parse_sentry_get("unknown output")["sentry"])

    def test_network_stats(self):
        self.assertTrue(nymstatus.parse_network_stats_get("Anonymous network statistics collection: on\n")["networkStats"])
        self.assertFalse(nymstatus.parse_network_stats_get("Anonymous network statistics collection: off\n")["networkStats"])
        self.assertFalse(nymstatus.parse_network_stats_get("")["networkStats"])
        self.assertFalse(nymstatus.parse_network_stats_get("unknown output")["networkStats"])

    def test_default_snapshot_telemetry_defaults_off(self):
        snap = nymstatus.default_snapshot()
        self.assertFalse(snap["sentry"])
        self.assertFalse(snap["networkStats"])

    def test_merge_snapshot_telemetry_defaults_off(self):
        snap = nymstatus.merge_snapshot(installed=True, daemon=True)
        self.assertFalse(snap["sentry"])
        self.assertFalse(snap["networkStats"])

    def test_derive_profile(self):
        self.assertEqual(nymstatus.derive_profile(two_hop=False, circumvention=False), "most-private")
        self.assertEqual(nymstatus.derive_profile(two_hop=True, circumvention=True), "safest")
        self.assertEqual(nymstatus.derive_profile(two_hop=True, circumvention=False), "fastest")
        self.assertEqual(nymstatus.derive_profile(two_hop=True, circumvention=False, entry_point="Random"), "random")

    def test_derive_profile_custom_and_detailed_gateways(self):
        self.assertEqual(
            nymstatus.derive_profile(
                two_hop=True,
                circumvention=False,
                fronting_mode="onRetry",
                entry_auto=True,
                exit_auto=True,
                entry_exclude_user=False,
                exit_exclude_user=False,
            ),
            "fastest",
        )
        # MostPrivate preset flipped to Fast (two_hop=True) becomes custom!
        self.assertEqual(
            nymstatus.derive_profile(
                two_hop=True,
                circumvention=False,
                fronting_mode="onRetry",
                entry_auto=True,
                exit_auto=True,
                entry_exclude_user=True,
                exit_exclude_user=True,
            ),
            "custom",
        )
        # Safest with fronting_mode="always" matches safest
        self.assertEqual(
            nymstatus.derive_profile(
                two_hop=True,
                circumvention=False,
                fronting_mode="always",
                entry_auto=True,
                exit_auto=True,
                entry_exclude_user=True,
                exit_exclude_user=True,
            ),
            "safest",
        )
        # Explicit country makes profile custom
        self.assertEqual(
            nymstatus.derive_profile(
                two_hop=True,
                circumvention=False,
                entry_country="NL",
            ),
            "custom",
        )

    def test_parse_tunnel_get_2026_17_fields(self):
        raw = """IPv6: off
Two-hop: off
Netstack: off
Circumvention transports: Auto
Transport preference: Some(Quic)
Mixnet traffic configuration: poisson_parameter_for_loop_cover_stream: Some(40), average_packet_delay: Some(15), message_sending_average_delay: Some(10)
disable_poisson_rate: false, disable_background_cover_traffic: true
min_mixnode_performance: None, min_gateway_mixnet_performance: None
Gateway independence: enabled notifications: true; different node family: true; different asn: true; different subnet: true
"""
        parsed = nymstatus.parse_tunnel_get(raw)
        self.assertFalse(parsed["twoHop"])
        self.assertFalse(parsed["ipv6"])
        self.assertEqual(parsed["bridgeMode"], "auto")
        self.assertTrue(parsed["circumvention"])
        self.assertEqual(parsed["transportPreference"], "quic")
        self.assertTrue(parsed["gatewayIndependence"])
        self.assertEqual(parsed["mixnetLoopCoverDelay"], 40)
        self.assertEqual(parsed["mixnetAveragePacketDelay"], 15)
        self.assertEqual(parsed["mixnetMessageSendingDelay"], 10)
        self.assertFalse(parsed["mixnetDisablePoissonRate"])
        self.assertTrue(parsed["mixnetDisableBackgroundCover"])

    def test_parse_dns_2026_17_and_default_dns(self):
        raw_custom = """Custom DNS: enabled
plain: 1.1.1.1 udp/tcp
tls: 9.9.9.9, port = 853, server-name: dns.quad9.net
https: 8.8.8.8, port = 443, server-name: dns.google, query-path: /dns-query
"""
        parsed = nymstatus.parse_dns_get(raw_custom)
        self.assertTrue(parsed["customDns"])
        self.assertEqual(
            parsed["customDnsList"],
            [
                "1.1.1.1",
                "tls://9.9.9.9#dns.quad9.net",
                "https://8.8.8.8/dns-query#dns.google",
            ],
        )
        raw_default = """Default DNS:
tls: 9.9.9.9, port = 853, server-name: dns.quad9.net
"""
        self.assertEqual(nymstatus.parse_default_dns_get(raw_default), ["tls://9.9.9.9#dns.quad9.net"])
        self.assertTrue(nymstatus.parse_quad9_get("Quad9: on\n")["defaultDnsQuad9"])
        self.assertFalse(nymstatus.parse_quad9_get("Quad9: off\n")["defaultDnsQuad9"])

    def test_parse_socks5_and_auto_connect(self):
        raw_s5 = """State: Enabled
SOCKS5 Listen Address: Some(127.0.0.1:1080)
HTTP RPC Listen Address: Some(127.0.0.1:8545)
Error: None
Active Connections: 3
"""
        s5 = nymstatus.parse_socks5_status(raw_s5)
        self.assertTrue(s5["socks5Enabled"])
        self.assertEqual(s5["socks5Listen"], "127.0.0.1:1080")
        self.assertEqual(s5["httpRpcListen"], "127.0.0.1:8545")
        self.assertEqual(s5["socks5Connections"], 3)
        self.assertTrue(nymstatus.parse_auto_connect_get("Auto-connect: on\n")["autoConnect"])
        self.assertFalse(nymstatus.parse_auto_connect_get("Auto-connect: off\n")["autoConnect"])

    def test_account_summary_subscription_metadata_never_leaks_identity(self):
        raw = """Some(
    VpnAccountSummary {
        traffic_used_gb: 25,
        traffic_limit_gb: 25000,
        traffic_reset_time: Some(2026-12-13 0:00:00.0 +00:00:00),
        fair_usage_data_unavailable: false,
        account_addr: "n1vqkyeuuw24yfdh54d3qz3dcpa0vd6m9puja2g0",
        subscription: Some(Subscription {
            subscription: NymVpnSubscription {
                valid_until_utc: 1817004307,
                status: "active",
            },
        }),
        remaining_devices: 5,
    },
)
"""
        parsed = nymstatus.parse_account_summary(raw)
        self.assertEqual(parsed["subscriptionStatus"], "active")
        self.assertEqual(parsed["subscriptionValidUntilUtc"], "2027-07-31T03:25:07Z")
        self.assertEqual(parsed["remainingDevices"], 5)
        self.assertNotIn("n1vqkyeuuw24yfdh54d3qz3dcpa0vd6m9puja2g0", json.dumps(parsed))

    def test_connected_gateway_ids_and_country_resolution(self):
        wg_line = "State: Connected wg to 85.17.180.115:51822 [2TSaJhTD8DehrymqeFMRVy5zqquQLp4c4TpKrUMFichy] → 152.53.106.179:51822 [2zHiExNRKiCXVKS35SNKtK4apGfZELMpA1jJ2gVevJoz]\n"
        parsed_wg = nymstatus.parse_status_line(wg_line)
        self.assertEqual(parsed_wg["connectedEntryId"], "2TSaJhTD8DehrymqeFMRVy5zqquQLp4c4TpKrUMFichy")
        self.assertEqual(parsed_wg["connectedExitId"], "2zHiExNRKiCXVKS35SNKtK4apGfZELMpA1jJ2gVevJoz")

        mix_line = "State: Connected mixnet to 1.2.3.4 [3A4B5C6D7E8F9G1H2J3K4L5M6N7P8Q9R] → 5.6.7.8 [9R8Q7P6N5M4L3K2J1H9G8F7E6D5C4B3A]\n"
        parsed_mix = nymstatus.parse_status_line(mix_line)
        self.assertEqual(parsed_mix["connectedEntryId"], "3A4B5C6D7E8F9G1H2J3K4L5M6N7P8Q9R")
        self.assertEqual(parsed_mix["connectedExitId"], "9R8Q7P6N5M4L3K2J1H9G8F7E6D5C4B3A")

        table = """Gateways available for: Wg (2)
 ID | Name | Location | Performance
----+------+----------+------------
 2TSaJhTD8DehrymqeFMRVy5zqquQLp4c4TpKrUMFichy | Aurora | Amsterdam [NL] | High
 2zHiExNRKiCXVKS35SNKtK4apGfZELMpA1jJ2gVevJoz | Hermes | Brussels [BE]  | High
"""
        id_map = nymstatus.parse_gateway_id_map(table)
        self.assertEqual(
            id_map,
            {
                "2TSaJhTD8DehrymqeFMRVy5zqquQLp4c4TpKrUMFichy": "NL",
                "2zHiExNRKiCXVKS35SNKtK4apGfZELMpA1jJ2gVevJoz": "BE",
            },
        )
        snap = nymstatus.merge_snapshot(
            installed=True,
            daemon=True,
            status=parsed_wg,
            gateway=nymstatus.parse_gateway_get("Entry point: Auto { exclude_user_country: false }\nExit point: Random\n"),
            entry_id_map=id_map,
            exit_id_map=id_map,
        )
        self.assertEqual(snap["connectedEntryCountry"], "NL")
        self.assertEqual(snap["connectedExitCountry"], "BE")


class Parse2026_18FormatTests(unittest.TestCase):
    def test_account_get_2026_18(self):
        raw_set = """Identity: n1abcnotarealaddress000000000000000000
Mode:     api
State:    ready to connect
"""
        parsed = nymstatus.parse_account_get(raw_set)
        self.assertTrue(parsed["accountSet"])
        self.assertFalse(parsed["bandwidthExceeded"])
        self.assertNotIn("accountIdentity", parsed)

        raw_unset = """Identity: unset
Mode:     none
State:    logged out
"""
        self.assertFalse(nymstatus.parse_account_get(raw_unset)["accountSet"])

        raw_canonical_only = """Canonical identity: n1abcnotarealaddress000000000000000000
Mode: api
"""
        self.assertFalse(nymstatus.parse_account_get(raw_canonical_only)["accountSet"])

        raw_exceeded = """Identity: n1abcnotarealaddress000000000000000000
Mode:     api
State:    bandwidth exceeded
"""
        parsed_ex = nymstatus.parse_account_get(raw_exceeded)
        self.assertTrue(parsed_ex["accountSet"])
        self.assertTrue(parsed_ex["bandwidthExceeded"])

    def test_account_summary_2026_18(self):
        raw = """Account:           n1abcnotarealaddress000000000000000000
Mode:              api
Status:            active
This device:       active
Remaining devices: 5
Last synced:       2026-12-19 14:01 UTC

Subscription:
  Kind:            2 years
  Status:          active
  Valid from:      2025-04-24 03:25 UTC
  Valid until:     2027-07-31 03:25 UTC
  Recurring:       no
  Stacked:         no

Traffic:
  Used:            25 GB of 25000 GB
  Resets:          2026-12-20 00:00 UTC

Sign-in methods:
"""
        parsed = nymstatus.parse_account_summary(raw)
        self.assertEqual(parsed["usedGb"], 25)
        self.assertEqual(parsed["limitGb"], 25000)
        self.assertTrue(parsed["quotaKnown"])
        self.assertEqual(parsed["resetUtc"], "2026-12-20T00:00:00Z")
        self.assertEqual(parsed["subscriptionStatus"], "active")
        self.assertEqual(parsed["subscriptionValidUntilUtc"], "2027-07-31T03:25:00Z")
        self.assertEqual(parsed["remainingDevices"], 5)
        self.assertNotIn("n1abcnotarealaddress000000000000000000", json.dumps(parsed))

    def test_account_summary_2026_18_edge_cases(self):
        no_sub = """Account:           n1abcnotarealaddress000000000000000000
Status:            active
Traffic:
  Used:            12.5 GB of 50 GB
  Resets:          2026-12-20 00:05:30 UTC
"""
        parsed = nymstatus.parse_account_summary(no_sub)
        self.assertEqual(parsed["usedGb"], 12.5)
        self.assertEqual(parsed["limitGb"], 50)
        self.assertTrue(parsed["quotaKnown"])
        self.assertEqual(parsed["resetUtc"], "2026-12-20T00:05:30Z")
        self.assertEqual(parsed["subscriptionStatus"], "")
        self.assertEqual(parsed["subscriptionValidUntilUtc"], "")

        self.assertFalse(nymstatus.parse_account_summary("No account summary available\n")["quotaKnown"])
        self.assertFalse(nymstatus.parse_account_summary("No usage data available\n")["quotaKnown"])

    def test_gateway_get_2026_18(self):
        live = """Entry:            auto, excluding your jurisdiction
Exit:             random
Residential exit: off
"""
        parsed = nymstatus.parse_gateway_get(live)
        self.assertTrue(parsed["entryAuto"])
        self.assertTrue(parsed["entryExcludeUser"])
        self.assertTrue(parsed["exitRandom"])
        self.assertFalse(parsed["residentialExit"])

        both_auto = """Entry:            auto
Exit:             auto, excluding your and the entry gateway's jurisdictions
Residential exit: on
"""
        parsed_auto = nymstatus.parse_gateway_get(both_auto)
        self.assertTrue(parsed_auto["entryAuto"])
        self.assertFalse(parsed_auto["entryExcludeUser"])
        self.assertTrue(parsed_auto["exitAuto"])
        self.assertTrue(parsed_auto["exitExcludeUser"])
        self.assertTrue(parsed_auto["exitExcludeEntry"])
        self.assertTrue(parsed_auto["residentialExit"])

        countries = nymstatus.parse_gateway_get("Entry: DE\nExit: Germany (JP)\n")
        self.assertEqual(countries["entryCountry"], "DE")
        self.assertEqual(countries["exitCountry"], "JP")

        gw_id = nymstatus.parse_gateway_get(
            "Entry: 2TSaJhTD8DehrymqeFMRVy5zqquQLp4c4TpKrUMFichy\n"
            "Exit: ID 2zHiExNRKiCXVKS35SNKtK4apGfZELMpA1jJ2gVevJoz\n"
        )
        self.assertEqual(gw_id["entryCountry"], "")
        self.assertEqual(gw_id["exitCountry"], "")

    def test_tunnel_get_2026_18(self):
        live = """IPv6:                        off
Two-hop:                     on
Netstack:                    off
Bridge mode:                 off
Transport preference:        auto
Geo location:                on
Gateway independence:        on
  Different node family:     on
  Different ASN:             on
  Different subnet:          on
  Notifications:             on

Mixnet traffic:
  Loop cover stream delay:   default
  Average packet delay:      default
  Message sending delay:     default
  Real traffic Poisson rate: on
  Background cover traffic:  on
  Min mixnode performance:   default
  Min gateway performance:   default
"""
        parsed = nymstatus.parse_tunnel_get(live)
        self.assertFalse(parsed["ipv6"])
        self.assertTrue(parsed["twoHop"])
        self.assertEqual(parsed["bridgeMode"], "off")
        self.assertFalse(parsed["circumvention"])
        self.assertEqual(parsed["transportPreference"], "auto")
        self.assertTrue(parsed["gatewayIndependence"])
        self.assertIsNone(parsed["mixnetLoopCoverDelay"])
        self.assertIsNone(parsed["mixnetAveragePacketDelay"])
        self.assertIsNone(parsed["mixnetMessageSendingDelay"])
        self.assertFalse(parsed["mixnetDisablePoissonRate"])
        self.assertFalse(parsed["mixnetDisableBackgroundCover"])

        tuned = """IPv6: on
Two-hop: off
Bridge mode: auto
Mixnet traffic:
  Loop cover stream delay:   50 ms
  Average packet delay:      15ms
  Message sending delay:     10
  Real traffic Poisson rate: off
  Background cover traffic:  off
"""
        parsed_tuned = nymstatus.parse_tunnel_get(tuned)
        self.assertEqual(parsed_tuned["bridgeMode"], "auto")
        self.assertTrue(parsed_tuned["circumvention"])
        self.assertEqual(parsed_tuned["mixnetLoopCoverDelay"], 50)
        self.assertEqual(parsed_tuned["mixnetAveragePacketDelay"], 15)
        self.assertEqual(parsed_tuned["mixnetMessageSendingDelay"], 10)
        self.assertTrue(parsed_tuned["mixnetDisablePoissonRate"])
        self.assertTrue(parsed_tuned["mixnetDisableBackgroundCover"])

        bridge_on = nymstatus.parse_tunnel_get("Bridge mode: on\n")
        self.assertEqual(bridge_on["bridgeMode"], "on")
        self.assertTrue(bridge_on["circumvention"])

    def test_dns_2026_18(self):
        custom_off = """Custom DNS: off
Servers:
  - udp+tcp://1.1.1.1
  - udp+tcp://1.0.0.1
"""
        parsed = nymstatus.parse_dns_get(custom_off)
        self.assertFalse(parsed["customDns"])
        self.assertEqual(parsed["customDnsList"], ["1.1.1.1", "1.0.0.1"])

        custom_mixed = """Custom DNS: on
Servers:
  - udp+tcp://[2606:4700:4700::1111]
  - udp://9.9.9.9
  - tcp://8.8.8.8
  - tls://9.9.9.9:853#dns.quad9.net
  - tls://9.9.9.9:8853#custom.quad9.net
  - https://9.9.9.9:443/dns-query#dns.quad9.net
  - quic://[2620:fe::fe]:853#dns.quad9.net
  - h3://1.1.1.1:443/dns-query#cloudflare-dns.com
"""
        parsed_mixed = nymstatus.parse_dns_get(custom_mixed)
        self.assertTrue(parsed_mixed["customDns"])
        self.assertEqual(
            parsed_mixed["customDnsList"],
            [
                "2606:4700:4700::1111",
                "udp://9.9.9.9",
                "tcp://8.8.8.8",
                "tls://9.9.9.9#dns.quad9.net",
                "tls://9.9.9.9:8853#custom.quad9.net",
                "https://9.9.9.9/dns-query#dns.quad9.net",
                "quic://[2620:fe::fe]#dns.quad9.net",
                "h3://1.1.1.1/dns-query#cloudflare-dns.com",
            ],
        )

        default_live = """Quad9: on
Servers:
  - tls://9.9.9.9:853#dns.quad9.net
  - https://1.1.1.1:443/dns-query#cloudflare-dns.com
"""
        self.assertEqual(
            nymstatus.parse_default_dns_get(default_live),
            ["tls://9.9.9.9#dns.quad9.net", "https://1.1.1.1/dns-query#cloudflare-dns.com"],
        )

    def test_geo_exclusion_network_stats_socks5_2026_18(self):
        geo_off = """Geo exclusion:      off
Listen port:        1081
Excluded countries: none
"""
        self.assertEqual(
            nymstatus.parse_geo_exclusion_get(geo_off),
            {"geoExclusion": False, "geoExclusionCountries": ""},
        )
        geo_on = """Geo exclusion:      on
Listen port:        1081
Excluded countries: CN RU
"""
        self.assertEqual(
            nymstatus.parse_geo_exclusion_get(geo_on),
            {"geoExclusion": True, "geoExclusionCountries": "CN RU"},
        )

        stats_off = """Network statistics:       off
Report when disconnected: on
"""
        self.assertFalse(nymstatus.parse_network_stats_get(stats_off)["networkStats"])
        self.assertTrue(nymstatus.parse_network_stats_get("Network statistics: on\n")["networkStats"])

        s5_off = """State:              disabled
SOCKS5 address:     none
HTTP RPC address:   none
Active connections: 0
"""
        parsed_off = nymstatus.parse_socks5_status(s5_off)
        self.assertFalse(parsed_off["socks5Enabled"])
        self.assertEqual(parsed_off["socks5Listen"], "")
        self.assertEqual(parsed_off["httpRpcListen"], "")

        s5_on = """State:              enabled
SOCKS5 address:     127.0.0.1:1080
HTTP RPC address:   127.0.0.1:8545
Active connections: 2
"""
        parsed_on = nymstatus.parse_socks5_status(s5_on)
        self.assertTrue(parsed_on["socks5Enabled"])
        self.assertEqual(parsed_on["socks5Listen"], "127.0.0.1:1080")
        self.assertEqual(parsed_on["httpRpcListen"], "127.0.0.1:8545")
        self.assertEqual(parsed_on["socks5Connections"], 2)

    def test_gateway_list_high_count_and_load_disambiguation(self):
        sample = """WireGuard gateways (5):
 ID                                           | Name                                     | Location                                       | Performance                      | Exit IPv4
----------------------------------------------+------------------------------------------+------------------------------------------------+----------------------------------+---------------
 5XjrYTRu5j5npwtMenq5vanVtDBREu3iX5yymS8qxnu9 | Oceanus AE 1                             | Fujairah [AE]                                  | Medium (load: Low, uptime: 98%)  | 89.36.162.71
 5ZWdDN9pQ18vYkYYs5ZERh4P4JLtMiijscZ6FvwSfVxR | Suspicious Dirt                          | Dubai [AE]                                     | Low (load: High, uptime: 98%)    | 176.97.78.52
 27GwHdmXLULVieyXmxZ6v9DHzRJtTEjfode1dzbptEAK | Petroff Staking |AM#8                    | Yerevan [AM]                                   | High (load: Low, uptime: 99%)    | 88.218.95.154
 6mMs1GQkDRa7rPPtzG9vkFscmEBmAvQX4zjLSoaDg9Wa | t-lab | AU                               | Vienna [AT]                                    | Medium (load: Low, uptime: 96%)  | 185.175.58.218
 2xU4CBE6QiiYt6EyBXSALwxkNvM7gqJfjHXaMkjiFmYW | nymtech                                  | Vienna [AT]                                    | High (load: High, uptime: 98%)   | 194.182.172.173
"""
        rows = {r["code"]: r for r in nymstatus.parse_gateway_list_countries(sample)}
        self.assertEqual(rows["AE"]["count"], 2)
        self.assertEqual(rows["AE"]["highCount"], 0)
        self.assertEqual(rows["AM"]["count"], 1)
        self.assertEqual(rows["AM"]["highCount"], 1)
        self.assertEqual(rows["AT"]["count"], 2)
        self.assertEqual(rows["AT"]["highCount"], 1)

        legacy = {r["code"]: r for r in nymstatus.parse_gateway_list_countries(GATEWAY_LIST)}
        self.assertEqual(legacy["DE"]["count"], 2)
        self.assertEqual(legacy["DE"]["highCount"], 2)
        self.assertEqual(legacy["JP"]["count"], 1)
        self.assertEqual(legacy["JP"]["highCount"], 0)

    def test_list_cache_without_high_count_is_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_file = Path(tmp) / "gateways-wg.json"
            cache_file.write_text(
                json.dumps({"kind": "wg", "countries": [{"code": "CH", "name": "Switzerland", "count": 5}]}),
                encoding="utf-8",
            )
            with mock.patch.dict("os.environ", {"OMARCHY_NYMVPN_CACHE": tmp, "OMARCHY_NYMVPN_LIST_TTL": "300"}):
                rows, fresh = nymstatus._read_list_cache("wg")
                self.assertIsNotNone(rows)
                self.assertFalse(fresh)

    def test_detect_user_country_from_zone_tab_and_locale_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            zi = Path(tmp)
            (zi / "zone.tab").write_text(
                "# comment\nNL\t+5222+00454\tEurope/Amsterdam\nDE\t+5230+01322\tEurope/Berlin\n",
                encoding="utf-8",
            )
            (zi / "zone1970.tab").write_text(
                "BE,LU,NL\t+5050+00420\tEurope/Brussels\nCH\t+4723+00832\tEurope/Zurich\n",
                encoding="utf-8",
            )
            with mock.patch.dict("os.environ", {"LANG": "en_US.UTF-8"}, clear=True):
                self.assertEqual(
                    nymstatus.detect_user_country(tz_name="Europe/Amsterdam", zoneinfo_dir=zi),
                    "NL",
                )
                self.assertEqual(
                    nymstatus.detect_user_country(tz_name="Europe/Zurich", zoneinfo_dir=zi),
                    "CH",
                )
                # Ambiguous multi-country zone1970 falls back to locale rather than guessing
                self.assertEqual(
                    nymstatus.detect_user_country(tz_name="Europe/Brussels", zoneinfo_dir=zi),
                    "US",
                )
                self.assertEqual(
                    nymstatus.detect_user_country(tz_name="UTC", zoneinfo_dir=zi),
                    "US",
                )


if __name__ == "__main__":
    unittest.main()
