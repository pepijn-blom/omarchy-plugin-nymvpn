const assert = require("assert")
const Model = require("../Model.js")

function testParseStatusDefaults() {
  const empty = Model.parseStatus("")
  assert.strictEqual(empty.installed, false)
  assert.strictEqual(empty.running, false)
  assert.strictEqual(empty.statusText, "Unavailable")
  assert.strictEqual(empty.sentry, false)
  assert.strictEqual(empty.networkStats, false)
  assert.ok(!Object.prototype.hasOwnProperty.call(empty, "accountIdentity"))
}

function testParseStatusJson() {
  const parsed = Model.parseStatus(JSON.stringify({
    ok: true,
    installed: true,
    daemon: true,
    running: true,
    connecting: false,
    statusText: "Connected",
    state: "Connected",
    twoHop: true,
    ipv6: false,
    adBlock: true,
    lanAllow: false,
    customDns: true,
    entryCountry: "US",
    exitCountry: "JP",
    profile: "safest",
    profileSupported: true,
    geoExclusion: true,
    geoExclusionCountries: "CN RU",
    sentry: false,
    networkStats: false,
    usedGb: 12,
    limitGb: 50,
    quotaKnown: true,
    quotaPercent: 24,
    bandwidthExceeded: false,
    entryCountries: [{ code: "US", name: "United States", count: 4 }],
    exitCountries: [{ code: "JP", name: "Japan", count: 2 }],
    recentEntry: ["DE"],
    recentExit: ["JP"],
    accountIdentity: "n1shouldneverlandhere000000000000"
  }))
  assert.strictEqual(parsed.ok, true)
  assert.strictEqual(parsed.running, true)
  assert.strictEqual(parsed.ipv6, false)
  assert.strictEqual(parsed.adBlock, true)
  assert.strictEqual(parsed.lanAllow, false)
  assert.strictEqual(parsed.customDns, true)
  assert.strictEqual(parsed.profile, "safest")
  assert.strictEqual(parsed.profileSupported, true)
  assert.strictEqual(parsed.geoExclusion, true)
  assert.strictEqual(parsed.geoExclusionCountries, "CN RU")
  assert.strictEqual(parsed.sentry, false)
  assert.strictEqual(parsed.networkStats, false)
  assert.strictEqual(parsed.entryCountry, "US")
  assert.strictEqual(parsed.usedGb, 12)
  assert.strictEqual(parsed.entryCountries.length, 1)
  assert.ok(!Object.prototype.hasOwnProperty.call(parsed, "accountIdentity"))
}

function testParseStatusCoercesAndDropsJunk() {
  const parsed = Model.parseStatus(JSON.stringify({
    installed: "yes",
    running: 1,
    usedGb: "nope",
    entryCountry: "united-states",
    entryCountries: [{ code: "de", name: "Germany", count: "2" }, { code: "??" }, null],
    recentEntry: ["de", "DE", "nope", 12]
  }))
  assert.strictEqual(parsed.installed, false)
  assert.strictEqual(parsed.running, false)
  assert.strictEqual(parsed.usedGb, 0)
  assert.strictEqual(parsed.entryCountry, "")
  assert.strictEqual(parsed.entryCountries.length, 1)
  assert.strictEqual(parsed.entryCountries[0].code, "DE")
  assert.strictEqual(parsed.entryCountries[0].count, 2)
  assert.deepStrictEqual(parsed.recentEntry, ["DE"])
}

function testUsageText() {
  assert.strictEqual(Model.usageText(12, 50, true), "12 / 50 GB")
  assert.strictEqual(Model.usageText(8.5, 40, true), "8.5 / 40 GB")
  assert.strictEqual(Model.usageText(3, 0, false), "Unknown")
  assert.strictEqual(Model.usageText(0, 25000, true), "0 / 25 TB")
}

function testQuotaWarning() {
  assert.strictEqual(Model.quotaWarning(0.5, false), false)
  assert.strictEqual(Model.quotaWarning(0.8, false), true)
  assert.strictEqual(Model.quotaWarning(80, false), true)
  assert.strictEqual(Model.quotaWarning(0.1, true), true)
}

function testCountryOptions() {
  const options = Model.countryOptions(
    [{ code: "DE", name: "Germany", count: 2 }, { code: "JP", name: "Japan", count: 1 }],
    ["US", "DE", "nope"]
  )
  assert.strictEqual(options[0].value, "DE")
  assert.ok(options.some(function(row) { return row.value === "US" }))
  assert.ok(!options.some(function(row) { return row.value === "NOPE" }))
  assert.strictEqual(Model.countryLabel("JP", options), "Japan")
  assert.strictEqual(Model.countryLabel("ZZ", []), "ZZ")
  assert.strictEqual(Model.countryLabel("", []), "Auto")
}

function testCountryCodes() {
  assert.deepStrictEqual(Model.asCountryCodes(["de", "DE", "us", "nope", ""]), ["DE", "US"])
}

function testResetLabel() {
  const label = Model.resetLabel("2026-08-18T00:00:00Z", Date.parse("2026-08-17T12:00:00Z"))
  assert.strictEqual(label, "Resets in 12h")
  assert.strictEqual(Model.resetLabel("", Date.now()), "")
}

function testMnemonicShape() {
  const twelve = "alpha bravo charlie delta echo foxtrot golf hotel india juliet kilo lima"
  const twentyFour = twelve + " " + twelve
  assert.strictEqual(Model.isMnemonicShape(twelve), true)
  assert.strictEqual(Model.isMnemonicShape("  " + twelve.toUpperCase() + "\n"), true)
  assert.strictEqual(Model.isMnemonicShape(twentyFour), true)
  assert.strictEqual(Model.isMnemonicShape("alpha bravo charlie"), false)
  assert.strictEqual(Model.isMnemonicShape(""), false)
  assert.strictEqual(Model.isMnemonicShape(twelve.replace("alpha", "alpha1")), false)
}

function readyStatus(overrides) {
  return Object.assign({
    installed: true,
    daemon: true,
    running: false,
    accountSet: true
  }, overrides || {})
}

function testConnectBlockReason() {
  assert.strictEqual(Model.connectBlockReason(null), "notInstalled")
  assert.strictEqual(Model.connectBlockReason(undefined), "notInstalled")
  assert.strictEqual(Model.connectBlockReason({}), "notInstalled")
  assert.strictEqual(Model.connectBlockReason(readyStatus({ installed: false })), "notInstalled")
  assert.strictEqual(Model.connectBlockReason(readyStatus({ accountSet: false })), "noAccount")
  assert.strictEqual(Model.connectBlockReason(readyStatus({ daemon: false })), "noDaemon")
  assert.strictEqual(Model.connectBlockReason(readyStatus({ daemon: false, running: true })), "")
  assert.strictEqual(Model.connectBlockReason(readyStatus()), "")
}

function testConnectBlockMessage() {
  assert.strictEqual(Model.connectBlockMessage("noAccount"), "Sign in to connect")
  assert.strictEqual(Model.connectBlockMessage("noDaemon"), "nym-vpnd is not running")
  assert.strictEqual(Model.connectBlockMessage("notInstalled"), "nym-vpnc is not installed")
  assert.strictEqual(Model.connectBlockMessage(""), "")
  assert.strictEqual(Model.connectBlockMessage("other"), "")
}

function testReconcileDesired() {
  assert.strictEqual(Model.reconcileDesired(-1, false, false), -1)
  assert.strictEqual(Model.reconcileDesired(1, false, true), 1)
  assert.strictEqual(Model.reconcileDesired(1, true, false), -1)
  assert.strictEqual(Model.reconcileDesired(1, false, false), -1)
  assert.strictEqual(Model.reconcileDesired(0, true, false), 0)
  assert.strictEqual(Model.reconcileDesired(0, false, false), -1)
}

function testProcessNames() {
  assert.deepStrictEqual(Model.asProcessNames(["  AgY ", "agy", "firefox", "agy/bin", "", null]), ["agy", "firefox"])
  assert.deepStrictEqual(Model.asProcessNames("agy"), ["agy"])
  assert.deepStrictEqual(Model.asProcessNames(undefined), [])
}

function testProcessNamesAcceptsArrayLike() {
  assert.deepStrictEqual(Model.asProcessNames({ 0: "ssh", 1: "netbird", length: 2 }), ["ssh", "netbird"])
}

function testProcessNamesAcceptsObjectMap() {
  assert.deepStrictEqual(Model.asProcessNames({ 0: "ssh", 1: "netbird" }), ["ssh", "netbird"])
}

function testProcessNamesAcceptsString() {
  assert.deepStrictEqual(Model.asProcessNames("netbird /usr/bin/ssh ssh"), ["netbird", "/usr/bin/ssh", "ssh"])
}

function testProcessNamesSurvivesJson() {
  const names = Model.asProcessNames({ 0: "ssh", 1: "netbird", length: 2 })
  const roundtrip = JSON.parse(JSON.stringify({ splitExclude: names }))
  assert.deepStrictEqual(roundtrip.splitExclude, ["ssh", "netbird"])
}

function testProcessNamesAcceptsAbsolutePaths() {
  assert.deepStrictEqual(
    Model.asProcessNames(["/usr/bin/ssh", "/usr/bin/ssh", "ssh", "/usr/bin/../bin/ssh", "usr/bin/ssh"]),
    ["/usr/bin/ssh", "ssh"]
  )
}

function testParseSplitSync() {
  const parsed = Model.parseSplitSync(JSON.stringify({
    ok: true,
    supported: true,
    names: ["agy", "/usr/bin/ssh", "/usr/bin/ssh", "bad/name", "/usr/bin/nym-vpnd"],
    attached: [{ name: "/usr/bin/ssh", pids: [42, 43] }, { name: "x", pids: "nope" }, null]
  }))
  assert.strictEqual(parsed.ok, true)
  assert.strictEqual(parsed.supported, true)
  assert.deepStrictEqual(parsed.names, ["/usr/bin/ssh"])
  assert.deepStrictEqual(parsed.attached, [{ name: "/usr/bin/ssh", pids: [42, 43] }])
}

function testSplitRulesPathOnly() {
  assert.strictEqual(Model.asSplitRule("ssh"), "")
  assert.strictEqual(Model.asSplitRule("netbird"), "")
  assert.strictEqual(Model.asSplitRule("/"), "")
  assert.strictEqual(Model.asSplitRule("/usr/bin/../bin/ssh"), "")
  assert.strictEqual(Model.asSplitRule("/usr/bin/nym-vpnd"), "")
  assert.strictEqual(Model.asSplitRule("/usr/bin/nym-vpnc"), "")
  assert.strictEqual(Model.asSplitRule("/usr/bin/nym-exclude"), "")
  assert.strictEqual(Model.asSplitRule("/usr/bin/ssh"), "/usr/bin/ssh")
  assert.deepStrictEqual(
    Model.asSplitRules(["ssh", "netbird", "/usr/bin/ssh", "/usr/bin/ssh", "/usr/bin/curl"]),
    ["/usr/bin/ssh", "/usr/bin/curl"]
  )
}

function testParseSplitSyncJunk() {
  const empty = Model.parseSplitSync("")
  assert.strictEqual(empty.ok, false)
  assert.strictEqual(empty.supported, false)
  assert.deepStrictEqual(empty.names, [])
  assert.deepStrictEqual(empty.attached, [])
}

function testParseRunningProcesses() {
  const rows = Model.parseRunningProcesses(JSON.stringify({
    ok: true,
    processes: [
      { name: "antigravity", pids: [42, 43], exe: "/opt/antigravity/antigravity" },
      { name: "agy/../bin", pids: [1] },
      { name: "firefox", pids: ["88"], exe: "/usr/lib/firefox/firefox" }
    ]
  }))
  assert.strictEqual(rows.length, 2)
  assert.strictEqual(rows[0].name, "antigravity")
  assert.deepStrictEqual(rows[0].pids, [42, 43])
  assert.strictEqual(rows[1].name, "firefox")
  assert.deepStrictEqual(rows[1].pids, [88])
}

function testProcessOptions() {
  const options = Model.processOptions(
    [{ name: "antigravity", pids: [1, 2] }, { name: "firefox", pids: [3] }],
    ["firefox"]
  )
  assert.strictEqual(options.length, 1)
  assert.strictEqual(options[0].value, "antigravity")
  assert.strictEqual(options[0].label, "antigravity")
  assert.strictEqual(options[0].description, "2 processes")
}

function testAttachedCount() {
  const attached = [{ name: "agy", pids: [1, 2] }]
  assert.strictEqual(Model.attachedCount("agy", attached), 2)
  assert.strictEqual(Model.attachedCount("firefox", attached), 0)
}

function testRunningCount() {
  const procs = [{ name: "netbird", pids: [1421] }, { name: "agy", pids: [200, 201] }]
  assert.strictEqual(Model.runningCount("netbird", procs), 1)
  assert.strictEqual(Model.runningCount("agy", procs), 2)
  assert.strictEqual(Model.runningCount("firefox", procs), 0)
}

function testParseStatusSplitDefaults() {
  const empty = Model.parseStatus("")
  assert.strictEqual(empty.splitSupported, true)
  assert.deepStrictEqual(empty.splitExclude, [])
  assert.deepStrictEqual(empty.splitAttached, [])
}

function testDeriveProfileState() {
  // MostPrivate switched to Fast -> custom!
  assert.strictEqual(Model.deriveProfileState({
    twoHop: true,
    entryAuto: true,
    exitAuto: true,
    entryExcludeUser: true,
    exitExcludeUser: true,
    frontingMode: "onRetry"
  }), "custom")
  // Fastest
  assert.strictEqual(Model.deriveProfileState({
    twoHop: true,
    entryAuto: true,
    exitAuto: true,
    entryExcludeUser: false,
    exitExcludeUser: false,
    frontingMode: "onRetry"
  }), "fastest")
  // Safest
  assert.strictEqual(Model.deriveProfileState({
    twoHop: true,
    entryAuto: true,
    exitAuto: true,
    entryExcludeUser: true,
    exitExcludeUser: true,
    frontingMode: "always"
  }), "safest")
  // Most private
  assert.strictEqual(Model.deriveProfileState({
    twoHop: false,
    entryAuto: true,
    exitAuto: true,
    entryExcludeUser: true,
    exitExcludeUser: true,
    frontingMode: "onRetry"
  }), "most-private")
  // Random
  assert.strictEqual(Model.deriveProfileState({
    twoHop: true,
    entryRandom: true,
    exitRandom: true,
    frontingMode: "onRetry"
  }), "random")
  // Explicit country -> custom
  assert.strictEqual(Model.deriveProfileState({
    twoHop: true,
    entryCountry: "NL"
  }), "custom")
}

function testMixnetHelpers() {
  assert.strictEqual(Model.mixnetExpectedLatencyMs(null), 690)
  assert.strictEqual(Model.mixnetExpectedLatencyMs(0), 600)
  assert.strictEqual(Model.mixnetExpectedLatencyMs(15), 690)
  assert.strictEqual(Model.mixnetExpectedLatencyMs(200), 1800)
  assert.strictEqual(Model.mixnetPacketRateLabel(10, false), "Up to 2 Mbps")
  assert.strictEqual(Model.mixnetPacketRateLabel(20, false), "Up to 1 Mbps")
  assert.strictEqual(Model.mixnetPacketRateLabel(30, false), "Up to 0.7 Mbps")
  assert.strictEqual(Model.mixnetPacketRateLabel(10, true), "Unthrottled")
  assert.strictEqual(Model.mixnetSummaryText({ averagePacketDelay: 15, messageSendingDelay: 20, disablePoissonRate: false }), "1 Mbps · 690 ms")
}

function testFormatRouteAndDate() {
  assert.strictEqual(Model.formatConnectedRoute({
    running: true,
    twoHop: true,
    entryCountry: "NL",
    exitCountry: "CH"
  }), "Fast · NL → CH")
  assert.strictEqual(Model.formatConnectedRoute({
    running: true,
    twoHop: false,
    entryRandom: true,
    exitRandom: true
  }), "Mixnet · Random → Random")
  assert.strictEqual(Model.formatConnectedRoute({ connecting: true }), "Connecting…")
  assert.strictEqual(Model.formatDateLabel("2027-07-31T03:25:07Z"), "31 July 2027")
}

function testSplitCatalogAndFiltering() {
  const apps = Model.parseDesktopApps(JSON.stringify({
    ok: true,
    apps: [
      {
        id: "brave-origin",
        name: "Brave Origin",
        execName: "brave-origin",
        execPath: "/usr/bin/brave-origin",
        icon: "brave-origin",
        matchPaths: ["/usr/bin/brave-origin", "/opt/brave-origin-bin/brave"],
        aliases: ["/usr/bin/brave-origin", "/opt/brave-origin-bin/brave", "brave", "unrelated-wmclass"]
      },
      {
        id: "firefox",
        name: "Firefox",
        execName: "firefox",
        execPath: "/usr/bin/firefox",
        icon: "firefox",
        matchPaths: ["/usr/bin/firefox"],
        aliases: ["/usr/bin/firefox"]
      },
      {
        id: "unresolved",
        name: "Unresolved App",
        execName: "mystery",
        execPath: "",
        icon: "",
        matchPaths: [],
        aliases: ["mystery"]
      }
    ]
  }))
  assert.deepStrictEqual(apps[0].aliases, ["/usr/bin/brave-origin", "/opt/brave-origin-bin/brave"])
  const unresolvedApp = apps.find(a => a.execName === "mystery")
  assert.ok(unresolvedApp)
  assert.deepStrictEqual(unresolvedApp.aliases, [])

  const running = [
    { name: "brave", pids: [101, 102], exe: "/opt/brave-origin-bin/brave" },
    { name: "brave", pids: [202], exe: "/opt/brave-bin/brave" },
    { name: "ssh", pids: [55], exe: "/usr/bin/ssh" },
    { name: "mystery", pids: [77], exe: "" },
    { name: "firefox", pids: [88], exe: "/opt/other/firefox" }
  ]
  const catalog = Model.buildSplitCatalog(
    apps,
    running,
    ["/usr/bin/brave-origin", "ssh", "firefox", "mystery"],
    [{ name: "/usr/bin/brave-origin", pids: [101, 102] }],
    ["brave-origin", "ssh"]
  )
  const braveRow = catalog.find(x => x.toggleKey === "/usr/bin/brave-origin")
  assert.ok(braveRow)
  assert.strictEqual(braveRow.isDirect, true)
  assert.strictEqual(braveRow.canToggle, true)
  assert.strictEqual(braveRow.hasWrapper, true)
  assert.deepStrictEqual(braveRow.runningPids, [101, 102])
  // Other binary with same basename 'brave' stays separate and NOT bypassed!
  const otherBrave = catalog.find(x => x.execPath === "/opt/brave-bin/brave")
  assert.ok(otherBrave && !otherBrave.isDesktopApp && !otherBrave.isDirect)
  assert.strictEqual(otherBrave.toggleKey, "/opt/brave-bin/brave")
  assert.strictEqual(otherBrave.canToggle, true)
  assert.deepStrictEqual(otherBrave.runningPids, [202])
  // Bare-name rules ('ssh', 'firefox', 'mystery') are completely dropped!
  assert.strictEqual(catalog.find(x => x.key === "ssh"), undefined)
  assert.strictEqual(catalog.find(x => x.key === "firefox"), undefined)
  assert.strictEqual(catalog.find(x => x.key === "mystery" && x.isDirect), undefined)
  const firefoxRow = catalog.find(x => x.toggleKey === "/usr/bin/firefox")
  assert.ok(firefoxRow && !firefoxRow.isDirect)
  assert.deepStrictEqual(firefoxRow.runningPids, [])
  // Unresolved desktop app cannot be toggled to create a bare-name rule
  const unresolvedRow = catalog.find(x => x.label === "Unresolved App")
  assert.ok(unresolvedRow)
  assert.strictEqual(unresolvedRow.isDirect, false)
  assert.strictEqual(unresolvedRow.canToggle, false)
  assert.strictEqual(unresolvedRow.toggleKey, "")
  assert.strictEqual(unresolvedRow.subtitle, "Executable path unresolved")
  assert.deepStrictEqual(unresolvedRow.runningPids, [])
  // Unresolved running process cannot be toggled to create a bare-name rule
  const mysteryProc = catalog.find(x => !x.isDesktopApp && x.label === "mystery")
  assert.ok(mysteryProc)
  assert.strictEqual(mysteryProc.canToggle, false)
  assert.strictEqual(mysteryProc.toggleKey, "")
  assert.strictEqual(mysteryProc.isDirect, false)
  assert.strictEqual(mysteryProc.subtitle, "Executable path unresolved")

  const appsTab = Model.filterSplitCatalog(catalog, "apps", "")
  assert.strictEqual(appsTab[0].isDirect, true)
  const directTab = Model.filterSplitCatalog(catalog, "direct", "")
  assert.strictEqual(directTab.length, 1)
  const runningTab = Model.filterSplitCatalog(catalog, "running", "ssh")
  assert.strictEqual(runningTab.length, 1)

  assert.strictEqual(Model.canQuickAddSplitQuery("/usr/bin/curl", ["/usr/bin/ssh"]), "/usr/bin/curl")
  assert.strictEqual(Model.canQuickAddSplitQuery("curl", []), "")
  assert.strictEqual(Model.canQuickAddSplitQuery("/usr/bin/ssh", ["/usr/bin/ssh"]), "")
  assert.strictEqual(Model.canQuickAddSplitQuery("/usr/bin/nym-vpnd", []), "")
  assert.strictEqual(Model.splitSummaryText(false, ["ssh", "/usr/bin/netbird"], []), "Off · 1 saved")
  assert.strictEqual(Model.splitSummaryText(true, ["/usr/bin/brave-origin"], [{ name: "/usr/bin/brave-origin", pids: [1, 2] }]), "1 Direct · 2 bypassed")
  assert.strictEqual(Model.splitSummaryText(true, [], [], 0, true), "Reset needed")
  assert.strictEqual(Model.splitSummaryText(true, ["/usr/bin/ssh"], [], 2, true), "1 Direct · reset needed")
  assert.strictEqual(Model.splitSummaryText(false, [], [], 2, true), "Off · reset needed")
  assert.strictEqual(Model.splitSummaryText(true, [], [], 2, false), "2 external active")
  assert.strictEqual(Model.splitSummaryText(true, ["/usr/bin/ssh"], [], 1, false), "1 Direct · +1 external")
  assert.strictEqual(Model.splitSummaryText(false, [], [], 2, false), "Off · 2 active")
}

function testLegacySplitMigrationHelpers() {
  assert.deepStrictEqual(
    Model.findLegacySplitRules(["Firefox", "firefox", "/usr/bin/ssh", "/usr/bin/nym-vpnd", "nym-vpnd", "brave-origin", "", null]),
    ["firefox", "brave-origin"]
  )
  assert.deepStrictEqual(
    Model.findLegacySplitRules("firefox /usr/bin/ssh steam"),
    ["firefox", "steam"]
  )
  assert.deepStrictEqual(
    Model.asUnmanagedExcluded([
      { pid: 202, name: "brave", exe: "/opt/brave/brave" },
      { pid: 101, name: "curl", exe: "/usr/bin/curl" },
      { pid: 101, name: "dup", exe: "" },
      { pid: 0, name: "bad", exe: "" },
      null
    ]),
    [
      { pid: 101, name: "curl", exe: "/usr/bin/curl" },
      { pid: 202, name: "brave", exe: "/opt/brave/brave" }
    ]
  )
  const getParsed = Model.parseSplitGet(JSON.stringify({
    ok: true,
    supported: true,
    excludedPids: [42, "43", 0, -1],
    hasStateFile: false,
    legacyPending: true
  }))
  assert.deepStrictEqual(getParsed, {
    ok: true,
    supported: true,
    excludedPids: [42, 43],
    excludedCount: 2,
    hasStateFile: false,
    legacyPending: true
  })
  const syncParsed = Model.parseSplitSync(JSON.stringify({
    ok: true,
    supported: true,
    names: [],
    attached: [],
    unmanagedExcluded: [{ pid: 99, name: "brave", exe: "/opt/brave/brave" }],
    legacyStateDetected: true,
    legacyRemoved: [101]
  }))
  assert.strictEqual(syncParsed.valid, true)
  assert.strictEqual(syncParsed.legacyStateDetected, true)
  assert.deepStrictEqual(syncParsed.legacyRemoved, [101])
  assert.deepStrictEqual(syncParsed.unmanagedExcluded, [{ pid: 99, name: "brave", exe: "/opt/brave/brave" }])
  assert.strictEqual(Model.parseSplitSync("").valid, false)
  assert.strictEqual(Model.parseSplitSync("not json").valid, false)
}

function testValidators() {
  assert.strictEqual(Model.validateDnsInput("1.1.1.1"), "1.1.1.1")
  assert.strictEqual(Model.validateDnsInput("tls://9.9.9.9#dns.quad9.net"), "tls://9.9.9.9#dns.quad9.net")
  assert.strictEqual(Model.validateDnsInput("999.1.1.1"), "")
  assert.strictEqual(Model.validateDnsInput("not an ip"), "")
  assert.strictEqual(Model.validatePort("1080"), 1080)
  assert.strictEqual(Model.validatePort("0"), 0)
  assert.strictEqual(Model.validatePort("70000"), 0)
  assert.strictEqual(Model.validatePort("abc"), 0)
}

function testParseIpcBool() {
  assert.strictEqual(Model.parseIpcBool(true), true)
  assert.strictEqual(Model.parseIpcBool(false), false)
  assert.strictEqual(Model.parseIpcBool(1), true)
  assert.strictEqual(Model.parseIpcBool(0), false)
  assert.strictEqual(Model.parseIpcBool("true"), true)
  assert.strictEqual(Model.parseIpcBool("false"), false)
  assert.strictEqual(Model.parseIpcBool("FALSE"), false)
  assert.strictEqual(Model.parseIpcBool("on"), true)
  assert.strictEqual(Model.parseIpcBool("off"), false)
  assert.strictEqual(Model.parseIpcBool("yes"), true)
  assert.strictEqual(Model.parseIpcBool("no"), false)
  assert.strictEqual(Model.parseIpcBool("1"), true)
  assert.strictEqual(Model.parseIpcBool("0"), false)
  assert.strictEqual(Model.parseIpcBool(""), null)
  assert.strictEqual(Model.parseIpcBool("maybe"), null)
  assert.strictEqual(Model.parseIpcBool(null), null)
  assert.strictEqual(Model.parseIpcBool(undefined), null)
}

function testGatewaySelectorAndLocationOptions() {
  assert.strictEqual(Model.gatewaySelectorValue("NL", false, false, false), "NL")
  assert.strictEqual(Model.gatewaySelectorValue("", true, false, false), "auto")
  assert.strictEqual(Model.gatewaySelectorValue("", true, true, false), "auto-foreign")
  assert.strictEqual(Model.gatewaySelectorValue("", false, false, true), "random")
  assert.strictEqual(Model.gatewaySelectorValue("CH", false, false, false, true), "auto-custom")

  const countries = [
    { code: "BE", name: "Belgium", count: 3, highCount: 2 },
    { code: "CH", name: "Switzerland", count: 6, highCount: 5 },
    { code: "NL", name: "Netherlands", count: 8, highCount: 8 }
  ]
  const optsAutoConnected = Model.locationOptions(countries, [], {
    kind: "entry",
    selectedValue: "auto",
    connectedCountry: "NL",
    running: true
  })
  assert.strictEqual(optsAutoConnected[0].value, "auto")
  assert.strictEqual(optsAutoConnected[0].label, "Auto · Netherlands")
  assert.strictEqual(optsAutoConnected[1].value, "auto-foreign")
  assert.strictEqual(optsAutoConnected[1].label, "Auto · Different jurisdiction")
  assert.strictEqual(optsAutoConnected[2].value, "auto-custom")
  assert.strictEqual(optsAutoConnected[2].label, "Auto · Custom exclusions")
  assert.strictEqual(optsAutoConnected[3].value, "random")
  assert.strictEqual(optsAutoConnected[3].label, "Random")
  assert.strictEqual(optsAutoConnected[4].value, "BE")
  assert.strictEqual(optsAutoConnected[5].value, "NL")
  assert.strictEqual(optsAutoConnected[6].value, "CH")

  const optsCustomDisconnected = Model.locationOptions(countries, [], {
    kind: "exit",
    selectedValue: "auto-custom",
    configuredCountry: "CH",
    running: false,
    excludedContinents: [],
    excludedCountries: ["NL"]
  })
  assert.strictEqual(optsCustomDisconnected[2].label, "Auto (Custom) · Switzerland")
  assert.strictEqual(optsCustomDisconnected[2].description, "Excludes 1 · 2 eligible")

  const optsCustomAllExcluded = Model.locationOptions(countries, [], {
    kind: "exit",
    selectedValue: "auto-custom",
    excludedContinents: ["europe"],
    excludedCountries: []
  })
  assert.strictEqual(optsCustomAllExcluded[2].description, "0 eligible — adjust exclusions")

  const optsForeignConnected = Model.locationOptions(countries, [], {
    kind: "exit",
    selectedValue: "auto-foreign",
    connectedCountry: "BE",
    running: true
  })
  assert.strictEqual(optsForeignConnected[1].label, "Auto (Foreign) · Belgium")

  assert.strictEqual(Model.formatConnectedRoute({
    running: true,
    twoHop: true,
    entryCountry: "",
    exitCountry: "",
    connectedEntryCountry: "NL",
    connectedExitCountry: "BE",
    entryRandom: false,
    exitRandom: true
  }), "Fast · NL → BE")
}

function testCustomAutoExclusionsAndPresets() {
  // Array-like QML settings handling
  assert.deepStrictEqual(Model.asCountryCodes({ 0: "us", 1: "GB", 2: "bad", length: 3 }), ["US", "GB"])
  assert.deepStrictEqual(Model.asContinentIds({ 0: "Europe", 1: "asia", 2: "mars", length: 3 }), ["europe", "asia"])
  assert.strictEqual(Model.continentForCountry("CH"), "europe")
  assert.strictEqual(Model.continentForCountry("US"), "north-america")
  assert.strictEqual(Model.continentForCountry("BR"), "south-america")
  assert.strictEqual(Model.continentForCountry("JP"), "asia")
  assert.strictEqual(Model.continentForCountry("ZA"), "africa")
  assert.strictEqual(Model.continentForCountry("AU"), "oceania")
  assert.strictEqual(Model.continentForCountry("ZZ"), "other")

  const sampleCountries = [
    { code: "CH", name: "Switzerland", count: 6, highCount: 5 },
    { code: "IS", name: "Iceland", count: 2, highCount: 2 },
    { code: "DE", name: "Germany", count: 20, highCount: 15 },
    { code: "NL", name: "Netherlands", count: 12, highCount: 10 },
    { code: "US", name: "United States", count: 30, highCount: 25 },
    { code: "GB", name: "United Kingdom", count: 10, highCount: 8 },
    { code: "AE", name: "United Arab Emirates", count: 2, highCount: 0 },
    { code: "JP", name: "Japan", count: 4, highCount: 0 }
  ]

  // Toggle whole continent on -> excludes Europe, cleans redundant European individual codes
  const contOn = Model.toggleContinentExclusion([], ["DE", "US"], "europe", sampleCountries)
  assert.deepStrictEqual(contOn.continents, ["europe"])
  assert.deepStrictEqual(contOn.countries, ["US"])
  const setContOn = Model.effectiveExcludedSet(contOn.continents, contOn.countries, sampleCountries)
  assert.strictEqual(setContOn.CH, true)
  assert.strictEqual(setContOn.IS, true)
  assert.strictEqual(setContOn.US, true)
  assert.strictEqual(setContOn.JP, undefined)

  // Un-excluding one country (CH) inside an excluded continent expands Europe minus CH
  const unexCH = Model.toggleCountryExclusion(contOn.continents, contOn.countries, "CH", sampleCountries)
  assert.deepStrictEqual(unexCH.continents, [])
  assert.ok(unexCH.countries.indexOf("CH") < 0)
  assert.ok(unexCH.countries.indexOf("DE") >= 0)
  assert.ok(unexCH.countries.indexOf("IS") >= 0)
  assert.ok(unexCH.countries.indexOf("US") >= 0)

  // Toggle continent off clears continent and its countries while keeping US
  const contOff = Model.toggleContinentExclusion(contOn.continents, contOn.countries, "europe", sampleCountries)
  assert.deepStrictEqual(contOff.continents, [])
  assert.deepStrictEqual(contOff.countries, ["US"])

  // Explicit Allow on a partial continent clears all European countries while keeping US
  const clearPartial = Model.setContinentExclusion([], ["DE", "NL", "US"], "europe", false, sampleCountries)
  assert.deepStrictEqual(clearPartial.continents, [])
  assert.deepStrictEqual(clearPartial.countries, ["US"])

  // Presets: 5 Eyes -> 14 Eyes partial -> 14 Eyes all -> toggle 5 Eyes off -> 14 Eyes partial
  assert.strictEqual(Model.EXCLUSION_PRESETS.length, 6)
  const with5 = Model.togglePresetExclusion([], [], "five-eyes", sampleCountries)
  assert.strictEqual(Model.presetExclusionState("five-eyes", with5.continents, with5.countries, sampleCountries).state, "all")
  assert.strictEqual(Model.presetExclusionState("fourteen-eyes", with5.continents, with5.countries, sampleCountries).state, "partial")

  const with14 = Model.togglePresetExclusion(with5.continents, with5.countries, "fourteen-eyes", sampleCountries)
  assert.strictEqual(Model.presetExclusionState("fourteen-eyes", with14.continents, with14.countries, sampleCountries).state, "all")
  assert.strictEqual(Model.presetExclusionState("five-eyes", with14.continents, with14.countries, sampleCountries).state, "all")

  const without5 = Model.togglePresetExclusion(with14.continents, with14.countries, "five-eyes", sampleCountries)
  assert.strictEqual(Model.presetExclusionState("five-eyes", without5.continents, without5.countries, sampleCountries).state, "off")
  assert.strictEqual(Model.presetExclusionState("fourteen-eyes", without5.continents, without5.countries, sampleCountries).state, "partial")
  assert.ok(without5.countries.indexOf("DE") >= 0)
  assert.ok(without5.countries.indexOf("US") < 0)

  // Un-excluding preset that overlaps an excluded continent expands cleanly
  const withAllEuropeAndNA = { continents: ["europe", "north-america", "oceania"], countries: [] }
  assert.strictEqual(Model.presetExclusionState("five-eyes", withAllEuropeAndNA.continents, [], sampleCountries).state, "all")
  const unexFiveFromCont = Model.togglePresetExclusion(withAllEuropeAndNA.continents, [], "five-eyes", sampleCountries)
  const setAfter = Model.effectiveExcludedSet(unexFiveFromCont.continents, unexFiveFromCont.countries, sampleCountries)
  assert.strictEqual(setAfter.US, undefined)
  assert.strictEqual(setAfter.GB, undefined)
  assert.strictEqual(setAfter.AU, undefined)
  assert.strictEqual(setAfter.DE, true)

  // ISP Porn Blocks & Age-Verification presets exist and work independently
  const porn = Model.togglePresetExclusion([], [], "isp-porn-blocks", sampleCountries)
  assert.strictEqual(Model.presetExclusionState("isp-porn-blocks", porn.continents, porn.countries, sampleCountries).state, "all")
  assert.strictEqual(Model.effectiveExcludedSet(porn.continents, porn.countries, sampleCountries).AE, true)
  const age = Model.togglePresetExclusion([], [], "age-verification", sampleCountries)
  assert.strictEqual(Model.presetExclusionState("age-verification", age.continents, age.countries, sampleCountries).state, "all")
  assert.strictEqual(Model.effectiveExcludedSet(age.continents, age.countries, sampleCountries).GB, true)

  // Anti-Piracy Laws preset excludes high-enforcement jurisdictions while keeping CH/IS allowed
  const piracy = Model.togglePresetExclusion([], [], "anti-piracy", sampleCountries)
  assert.strictEqual(Model.presetExclusionState("anti-piracy", piracy.continents, piracy.countries, sampleCountries).state, "all")
  const piracySet = Model.effectiveExcludedSet(piracy.continents, piracy.countries, sampleCountries)
  assert.strictEqual(piracySet.DE, true)
  assert.strictEqual(piracySet.US, true)
  assert.strictEqual(piracySet.JP, true)
  assert.strictEqual(piracySet.NL, undefined)
  assert.strictEqual(piracySet.CH, undefined)
  assert.strictEqual(piracySet.IS, undefined)

  // Eligibility & summary
  assert.strictEqual(Model.exclusionSummaryText([], [], sampleCountries), "None")
  assert.strictEqual(Model.exclusionSummaryText([], ["US", "GB"], sampleCountries), "2 excluded · 6 left")
  assert.strictEqual(
    Model.exclusionSummaryText(["europe", "north-america", "asia"], [], sampleCountries),
    "All excluded!"
  )

  // Catalog & filtering (including markup-shaped country names preserved safely)
  const markupCountries = sampleCountries.concat([{ code: "RO", name: "<b>Romania</b>", count: 2, highCount: 1 }])
  const cat = Model.buildExclusionCatalog(markupCountries, [], ["US", "CN"])
  const contTab = Model.filterExclusionCatalog(cat, "continents", "")
  assert.strictEqual(contTab.length, 6)
  const searchRO = Model.filterExclusionCatalog(cat, "countries", "romania")
  assert.strictEqual(searchRO.length, 1)
  assert.strictEqual(searchRO[0].name, "<b>Romania</b>")
  const excludedTab = Model.filterExclusionCatalog(cat, "excluded", "")
  assert.strictEqual(excludedTab.length, 2)
  assert.strictEqual(excludedTab[0].code, "US") // available first
  assert.strictEqual(excludedTab[1].code, "CN") // off-network fallback named "China"
  assert.strictEqual(excludedTab[1].name, "China")
  const europeOnly = Model.filterExclusionCatalog(cat, "countries", "", "europe")
  assert.ok(europeOnly.every(function(item) { return item.continentId === "europe" }))

  // pickCustomAutoCountry: prefers High-score tier, avoids excluded & opposite hop, supports reroll
  const pickedHigh = Model.pickCustomAutoCountry(sampleCountries, [], ["DE", "NL", "US", "GB"], {
    avoidCountry: "CH",
    rng: function() { return 0.0 }
  })
  assert.strictEqual(pickedHigh.code, "IS")
  assert.strictEqual(pickedHigh.tier, "high")
  assert.strictEqual(pickedHigh.eligibleCount, 4)
  assert.strictEqual(pickedHigh.highEligibleCount, 2)
  assert.strictEqual(pickedHigh.sameHopFallback, false)

  // Reroll avoids preferDifferentFrom when >= 2 high candidates exist
  const rerolled = Model.pickCustomAutoCountry(sampleCountries, [], ["DE", "NL", "US", "GB"], {
    preferDifferentFrom: "CH",
    rng: function() { return 0.0 }
  })
  assert.strictEqual(rerolled.code, "IS")

  // Falls back to non-High eligible countries when no High-score countries remain
  const fallbackTier = Model.pickCustomAutoCountry(sampleCountries, ["europe", "north-america"], [], {
    rng: function() { return 0.0 }
  })
  assert.strictEqual(fallbackTier.tier, "any")
  assert.ok(fallbackTier.code === "AE" || fallbackTier.code === "JP")

  // 1 eligible country with avoidCountry triggers sameHopFallback
  const single = Model.pickCustomAutoCountry(sampleCountries, ["north-america", "asia"], ["CH", "DE", "NL", "GB"], {
    avoidCountry: "IS",
    rng: function() { return 0.0 }
  })
  assert.strictEqual(single.code, "IS")
  assert.strictEqual(single.sameHopFallback, true)

  // 0 eligible countries
  const none = Model.pickCustomAutoCountry(sampleCountries, ["europe", "north-america", "asia"], [])
  assert.strictEqual(none.code, "")
  assert.strictEqual(none.tier, "none")
  assert.strictEqual(none.eligibleCount, 0)

  // deriveProfileState treats entryAutoCustom/exitAutoCustom as custom
  assert.strictEqual(Model.deriveProfileState({
    twoHop: true,
    entryAutoCustom: true
  }), "custom")

  // User country detection override & match helpers
  assert.strictEqual(Model.effectiveUserCountry("nl", "DE"), "NL")
  assert.strictEqual(Model.effectiveUserCountry("", "nl"), "NL")
  assert.strictEqual(Model.effectiveUserCountry("bad", ""), "")
  assert.strictEqual(Model.isUserCountryMatch("NL", "", false, "NL"), true)
  assert.strictEqual(Model.isUserCountryMatch("DE", "", false, "NL"), false)
  assert.strictEqual(Model.isUserCountryMatch("", "NL", true, "NL"), true)
  assert.strictEqual(Model.isUserCountryMatch("NL", "CH", true, "NL"), false)
  assert.strictEqual(Model.isUserCountryMatch("", "", false, "NL"), false)
  assert.strictEqual(Model.isUserCountryMatch("NL", "NL", true, ""), false)
}

testParseStatusDefaults()
testParseStatusJson()
testParseStatusCoercesAndDropsJunk()
testUsageText()
testQuotaWarning()
testCountryOptions()
testCountryCodes()
testResetLabel()
testMnemonicShape()
testConnectBlockReason()
testConnectBlockMessage()
testReconcileDesired()
testProcessNames()
testProcessNamesAcceptsArrayLike()
testProcessNamesAcceptsObjectMap()
testProcessNamesAcceptsString()
testProcessNamesSurvivesJson()
testProcessNamesAcceptsAbsolutePaths()
testParseSplitSync()
testSplitRulesPathOnly()
testLegacySplitMigrationHelpers()
testParseSplitSyncJunk()
testParseRunningProcesses()
testProcessOptions()
testAttachedCount()
testRunningCount()
testParseStatusSplitDefaults()
testDeriveProfileState()
testMixnetHelpers()
testFormatRouteAndDate()
testSplitCatalogAndFiltering()
testValidators()
testParseIpcBool()
testGatewaySelectorAndLocationOptions()
testCustomAutoExclusionsAndPresets()
console.log("ok")
