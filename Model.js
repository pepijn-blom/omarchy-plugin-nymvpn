function defaultStatus() {
  return {
    ok: true,
    installed: false,
    daemon: false,
    running: false,
    connecting: false,
    statusText: "Unavailable",
    state: "Unknown",
    twoHop: false,
    ipv6: true,
    circumvention: false,
    bridgeMode: "off",
    transportPreference: "auto",
    frontingMode: "onRetry",
    gatewayIndependence: false,
    lanAllow: true,
    adBlock: false,
    customDns: false,
    customDnsList: [],
    defaultDnsList: [],
    defaultDnsQuad9: true,
    entryCountry: "",
    exitCountry: "",
    connectedEntryCountry: "",
    connectedExitCountry: "",
    entryAuto: false,
    exitAuto: false,
    entryExcludeUser: false,
    exitExcludeUser: false,
    entryRandom: false,
    exitRandom: false,
    residentialExit: false,
    accountSet: false,
    bandwidthExceeded: false,
    usedGb: 0,
    limitGb: 0,
    resetUtc: "",
    quotaKnown: false,
    quotaPercent: 0,
    subscriptionStatus: "",
    subscriptionValidUntilUtc: "",
    remainingDevices: 0,
    entryCountries: [],
    exitCountries: [],
    recentEntry: [],
    recentExit: [],
    lastError: "",
    profile: "fastest",
    profileSupported: false,
    geoExclusion: false,
    geoExclusionCountries: "",
    sentry: false,
    networkStats: false,
    autoConnect: false,
    mixnetLoopCoverDelay: null,
    mixnetAveragePacketDelay: null,
    mixnetMessageSendingDelay: null,
    mixnetDisablePoissonRate: false,
    mixnetDisableBackgroundCover: false,
    socks5State: "Disabled",
    socks5Enabled: false,
    socks5Listen: "",
    httpRpcListen: "",
    socks5Error: "",
    socks5Connections: 0,
    splitSupported: true,
    splitExclude: [],
    splitAttached: []
  }
}

function asBool(value, fallback) {
  if (value === true || value === false) return value
  return fallback
}

function parseIpcBool(value) {
  if (value === true || value === false) return value
  if (value === 1 || value === 0) return value === 1
  var s = String(value === undefined || value === null ? "" : value).trim().toLowerCase()
  if (s === "true" || s === "1" || s === "on" || s === "yes") return true
  if (s === "false" || s === "0" || s === "off" || s === "no") return false
  return null
}

function asNumber(value, fallback) {
  var number = Number(value)
  return isFinite(number) ? number : fallback
}

function asString(value, fallback) {
  if (value === undefined || value === null) return fallback
  return String(value)
}

function asCountryCode(value) {
  var code = String(value || "").toUpperCase()
  return /^[A-Z]{2}$/.test(code) ? code : ""
}

function asCountryRows(value) {
  if (!Array.isArray(value)) return []
  var rows = []
  var seen = {}
  for (var i = 0; i < value.length; i++) {
    var row = value[i] || {}
    var code = asCountryCode(row.code)
    if (code === "" || seen[code]) continue
    seen[code] = true
    rows.push({
      code: code,
      name: asString(row.name, code),
      count: asNumber(row.count, 0)
    })
  }
  return rows
}

function asCountryCodes(value) {
  if (!Array.isArray(value)) return []
  var rows = []
  var seen = {}
  for (var i = 0; i < value.length; i++) {
    var code = asCountryCode(value[i])
    if (code === "" || seen[code]) continue
    seen[code] = true
    rows.push(code)
  }
  return rows
}

var PROCESS_NAME_MAX = 128
var PROCESS_PATH_MAX = 4096

function asArray(value) {
  if (typeof value === "string") {
    var trimmed = value.trim()
    return trimmed === "" ? [] : trimmed.split(/[\s\n]+/)
  }
  if (Array.isArray(value)) return value
  if (!value || typeof value !== "object") return []
  var length = Number(value.length)
  if (isFinite(length) && length >= 0 && typeof value.length !== "undefined") {
    var rows = []
    for (var i = 0; i < length; i++) rows.push(value[i])
    return rows
  }
  var keys = []
  for (var key in value) {
    if (!/^\d+$/.test(key)) continue
    keys.push(Number(key))
  }
  keys.sort(function(a, b) { return a - b })
  var mapped = []
  for (var k = 0; k < keys.length; k++) mapped.push(value[keys[k]])
  return mapped
}

function asProcessPath(value) {
  var path = String(value || "").trim()
  if (path.charAt(0) !== "/" || path === "/") return ""
  if (path.length > PROCESS_PATH_MAX) return ""
  if (path.indexOf("\\") >= 0 || path.indexOf("\0") >= 0) return ""
  var parts = path.split("/")
  for (var i = 0; i < parts.length; i++) {
    if (parts[i] === "..") return ""
  }
  return path
}

function asProcessName(value) {
  var raw = String(value || "").trim()
  if (raw.charAt(0) === "/") return asProcessPath(raw)
  var name = raw.toLowerCase()
  if (name === "" || name.length > PROCESS_NAME_MAX) return ""
  if (name.indexOf("/") >= 0 || name.indexOf("\\") >= 0) return ""
  return name
}

function asProcessNames(value) {
  var source = asArray(value)
  var rows = []
  var seen = {}
  for (var i = 0; i < source.length; i++) {
    var name = asProcessName(source[i])
    if (name === "" || seen[name]) continue
    seen[name] = true
    rows.push(name)
  }
  return rows
}

function asSplitRule(value) {
  var path = asProcessPath(value)
  if (path === "") return ""
  var base = _pathBasename(path)
  if (base === "" || base === "nym-vpnd" || base === "nym-vpnc" || base === "nym-exclude") return ""
  return path
}

function asSplitRules(value) {
  var source = asArray(value)
  var rows = []
  var seen = {}
  for (var i = 0; i < source.length; i++) {
    var rule = asSplitRule(source[i])
    if (rule === "" || seen[rule]) continue
    seen[rule] = true
    rows.push(rule)
  }
  return rows
}

function findLegacySplitRules(value) {
  var names = asProcessNames(value)
  var rows = []
  var seen = {}
  for (var i = 0; i < names.length; i++) {
    var norm = names[i]
    if (norm === "" || norm.charAt(0) === "/") continue
    if (norm === "nym-vpnd" || norm === "nym-vpnc" || norm === "nym-exclude") continue
    if (seen[norm]) continue
    seen[norm] = true
    rows.push(norm)
  }
  return rows
}

function asUnmanagedExcluded(value) {
  if (!Array.isArray(value)) return []
  var rows = []
  var seen = {}
  for (var i = 0; i < value.length; i++) {
    var row = value[i]
    if (!row || typeof row !== "object") continue
    var pid = Math.round(Number(row.pid))
    if (!isFinite(pid) || pid <= 0 || seen[pid]) continue
    seen[pid] = true
    rows.push({
      pid: pid,
      name: asString(row.name, ""),
      exe: asString(row.exe, "")
    })
  }
  rows.sort(function(a, b) { return a.pid - b.pid })
  return rows
}

function asPids(value) {
  if (!Array.isArray(value)) return []
  var rows = []
  var seen = {}
  for (var i = 0; i < value.length; i++) {
    var pid = Math.round(Number(value[i]))
    if (!isFinite(pid) || pid <= 0 || seen[pid]) continue
    seen[pid] = true
    rows.push(pid)
  }
  return rows
}

function asAttached(value) {
  if (!Array.isArray(value)) return []
  var rows = []
  for (var i = 0; i < value.length; i++) {
    var row = value[i]
    if (!row || typeof row !== "object") continue
    var name = asProcessName(row.name)
    var pids = asPids(row.pids)
    if (name === "" || pids.length === 0) continue
    rows.push({ name: name, pids: pids })
  }
  return rows
}

function asRunningProcesses(value) {
  if (!Array.isArray(value)) return []
  var rows = []
  var seen = {}
  for (var i = 0; i < value.length; i++) {
    var row = value[i] || {}
    var name = asProcessName(row.name)
    if (name === "") continue
    var exe = asString(row.exe, "")
    var key = name + "\0" + exe
    if (seen[key]) continue
    seen[key] = true
    rows.push({
      name: name,
      pids: asPids(row.pids),
      exe: exe
    })
  }
  return rows
}

function asNullableInt(value) {
  if (value === undefined || value === null || value === "") return null
  var num = Number(value)
  if (!isFinite(num)) return null
  return Math.round(num)
}

function asStringList(value) {
  if (!Array.isArray(value)) return []
  var out = []
  var seen = {}
  for (var i = 0; i < value.length; i++) {
    var item = String(value[i] || "").trim()
    if (item === "" || seen[item]) continue
    seen[item] = true
    out.push(item)
  }
  return out
}

function asBridgeMode(value, circumvention) {
  var s = String(value || "").trim().toLowerCase()
  if (s === "auto" || s === "on" || s === "off") return s
  return circumvention === true ? "on" : "off"
}

function asTransportPref(value) {
  var s = String(value || "").trim().toLowerCase()
  if (s === "quic" || s === "tls" || s === "ssh") return s
  return "auto"
}

function asFrontingMode(value) {
  var s = String(value || "").trim().toLowerCase()
  if (s === "always") return "always"
  if (s === "off") return "off"
  return "onRetry"
}

function parseStatus(raw) {
  var text = String(raw || "").trim()
  if (text === "") return defaultStatus()
  try {
    var parsed = JSON.parse(text)
    if (!parsed || typeof parsed !== "object") return defaultStatus()
    var next = defaultStatus()
    next.ok = parsed.ok !== false
    next.installed = asBool(parsed.installed, next.installed)
    next.daemon = asBool(parsed.daemon, next.daemon)
    next.running = asBool(parsed.running, next.running)
    next.connecting = asBool(parsed.connecting, next.connecting)
    next.statusText = asString(parsed.statusText, next.statusText)
    next.state = asString(parsed.state, next.state)
    next.twoHop = asBool(parsed.twoHop, next.twoHop)
    next.ipv6 = asBool(parsed.ipv6, next.ipv6)
    next.circumvention = asBool(parsed.circumvention, next.circumvention)
    next.bridgeMode = asBridgeMode(parsed.bridgeMode, next.circumvention)
    next.transportPreference = asTransportPref(parsed.transportPreference)
    next.frontingMode = asFrontingMode(parsed.frontingMode)
    next.gatewayIndependence = asBool(parsed.gatewayIndependence, next.gatewayIndependence)
    next.lanAllow = asBool(parsed.lanAllow, next.lanAllow)
    next.adBlock = asBool(parsed.adBlock, next.adBlock)
    next.customDns = asBool(parsed.customDns, next.customDns)
    next.customDnsList = asStringList(parsed.customDnsList)
    next.defaultDnsList = asStringList(parsed.defaultDnsList)
    next.defaultDnsQuad9 = asBool(parsed.defaultDnsQuad9, next.defaultDnsQuad9)
    next.entryCountry = asCountryCode(parsed.entryCountry)
    next.exitCountry = asCountryCode(parsed.exitCountry)
    next.connectedEntryCountry = asCountryCode(parsed.connectedEntryCountry)
    next.connectedExitCountry = asCountryCode(parsed.connectedExitCountry)
    next.entryAuto = asBool(parsed.entryAuto, false)
    next.exitAuto = asBool(parsed.exitAuto, false)
    next.entryExcludeUser = asBool(parsed.entryExcludeUser, false)
    next.exitExcludeUser = asBool(parsed.exitExcludeUser, false)
    next.entryRandom = asBool(parsed.entryRandom, false)
    next.exitRandom = asBool(parsed.exitRandom, false)
    next.residentialExit = asBool(parsed.residentialExit, next.residentialExit)
    next.accountSet = asBool(parsed.accountSet, next.accountSet)
    next.bandwidthExceeded = asBool(parsed.bandwidthExceeded, next.bandwidthExceeded)
    next.usedGb = asNumber(parsed.usedGb, 0)
    next.limitGb = asNumber(parsed.limitGb, 0)
    next.resetUtc = asString(parsed.resetUtc, "")
    next.quotaKnown = asBool(parsed.quotaKnown, next.quotaKnown)
    next.quotaPercent = asNumber(parsed.quotaPercent, 0)
    next.subscriptionStatus = asString(parsed.subscriptionStatus, "")
    next.subscriptionValidUntilUtc = asString(parsed.subscriptionValidUntilUtc, "")
    next.remainingDevices = Math.max(0, Math.round(asNumber(parsed.remainingDevices, 0)))
    next.entryCountries = asCountryRows(parsed.entryCountries)
    next.exitCountries = asCountryRows(parsed.exitCountries)
    next.recentEntry = asCountryCodes(parsed.recentEntry)
    next.recentExit = asCountryCodes(parsed.recentExit)
    next.lastError = asString(parsed.lastError, "")
    next.profile = asString(parsed.profile, next.profile)
    next.profileSupported = asBool(parsed.profileSupported, false)
    next.geoExclusion = asBool(parsed.geoExclusion, next.geoExclusion)
    next.geoExclusionCountries = asString(parsed.geoExclusionCountries, next.geoExclusionCountries)
    next.sentry = asBool(parsed.sentry, next.sentry)
    next.networkStats = asBool(parsed.networkStats, next.networkStats)
    next.autoConnect = asBool(parsed.autoConnect, false)
    next.mixnetLoopCoverDelay = asNullableInt(parsed.mixnetLoopCoverDelay)
    next.mixnetAveragePacketDelay = asNullableInt(parsed.mixnetAveragePacketDelay)
    next.mixnetMessageSendingDelay = asNullableInt(parsed.mixnetMessageSendingDelay)
    next.mixnetDisablePoissonRate = asBool(parsed.mixnetDisablePoissonRate, false)
    next.mixnetDisableBackgroundCover = asBool(parsed.mixnetDisableBackgroundCover, false)
    next.socks5State = asString(parsed.socks5State, "Disabled")
    next.socks5Enabled = asBool(parsed.socks5Enabled, false)
    next.socks5Listen = asString(parsed.socks5Listen, "")
    next.httpRpcListen = asString(parsed.httpRpcListen, "")
    next.socks5Error = asString(parsed.socks5Error, "")
    next.socks5Connections = Math.max(0, Math.round(asNumber(parsed.socks5Connections, 0)))
    next.splitSupported = asBool(parsed.splitSupported, next.splitSupported)
    next.splitExclude = asSplitRules(parsed.splitExclude)
    next.splitAttached = asAttached(parsed.splitAttached)
    return next
  } catch (e) {
    var failed = defaultStatus()
    failed.ok = false
    failed.lastError = "Failed to parse NymVPN status"
    return failed
  }
}

function formatAmount(value) {
  var number = Number(value || 0)
  if (!isFinite(number)) return "0"
  if (Math.abs(number - Math.round(number)) < 0.05) return String(Math.round(number))
  return String(Math.round(number * 10) / 10)
}

function formatGb(value) {
  return formatAmount(value)
}

function usageText(usedGb, limitGb, quotaKnown) {
  if (quotaKnown && Number(limitGb || 0) > 0) {
    var limit = Number(limitGb)
    if (limit >= 1000) {
      return formatAmount(Number(usedGb || 0) / 1000) + " / " + formatAmount(limit / 1000) + " TB"
    }
    return formatAmount(usedGb) + " / " + formatAmount(limitGb) + " GB"
  }
  return "Unknown"
}

function quotaWarning(percentOrRatio, bandwidthExceeded) {
  if (bandwidthExceeded === true) return true
  var value = Number(percentOrRatio || 0)
  if (!isFinite(value)) return false
  if (value > 1) value = value / 100
  return value >= 0.8
}

function countryOptions(countries, extras) {
  var seen = {}
  var result = []
  function add(code, name, count) {
    var key = asCountryCode(code)
    if (key === "" || seen[key]) return
    seen[key] = true
    result.push({
      value: key,
      label: String(name || key),
      description: count ? (String(count) + " gateways") : ""
    })
  }
  var rows = Array.isArray(countries) ? countries : []
  for (var i = 0; i < rows.length; i++) add(rows[i].code, rows[i].name, rows[i].count)
  var extra = Array.isArray(extras) ? extras : []
  for (var j = 0; j < extra.length; j++) add(extra[j], extra[j], 0)
  result.sort(function(a, b) { return String(a.label).localeCompare(String(b.label)) })
  return result
}

function countryLabel(code, options) {
  var key = asCountryCode(code)
  if (key === "") return "Auto"
  var rows = Array.isArray(options) ? options : []
  for (var i = 0; i < rows.length; i++) {
    if (String(rows[i].value) === key) return String(rows[i].label || key)
  }
  return key
}

function gatewaySelectorValue(country, isAuto, excludeUser, isRandom) {
  var code = asCountryCode(country)
  if (code !== "") return code
  if (isRandom === true) return "random"
  if (isAuto === true && excludeUser === true) return "auto-foreign"
  return "auto"
}

function locationOptions(countries, extras, opts) {
  var cfg = opts && typeof opts === "object" ? opts : {}
  var kind = cfg.kind === "exit" ? "exit" : "entry"
  var selectedValue = String(cfg.selectedValue || "")
  var connectedCountry = asCountryCode(cfg.connectedCountry)
  var running = cfg.running === true
  var countryRows = countryOptions(countries, extras)
  var connectedName = (running && connectedCountry !== "")
    ? countryLabel(connectedCountry, countryRows)
    : ""

  var specials = [
    {
      value: "auto",
      label: (selectedValue === "auto" && connectedName !== "")
        ? ("Auto · " + connectedName)
        : "Auto",
      description: kind === "exit" ? "Closest automatic exit" : "Closest automatic entry"
    },
    {
      value: "auto-foreign",
      label: (selectedValue === "auto-foreign" && connectedName !== "")
        ? ("Auto (Foreign) · " + connectedName)
        : "Auto · Different jurisdiction",
      description: kind === "exit" ? "Excludes your & entry country" : "Excludes your country"
    },
    {
      value: "random",
      label: (selectedValue === "random" && connectedName !== "")
        ? ("Random · " + connectedName)
        : "Random",
      description: "Randomized gateway"
    }
  ]

  return specials.concat(countryRows)
}

function isMnemonicShape(value) {
  var text = String(value || "").trim().toLowerCase().replace(/\s+/g, " ")
  if (text === "") return false
  var words = text.split(" ")
  if (words.length !== 12 && words.length !== 24) return false
  for (var i = 0; i < words.length; i++) {
    if (!/^[a-z]+$/.test(words[i])) return false
  }
  return true
}

function connectBlockReason(status) {
  if (!status || status.installed !== true) return "notInstalled"
  if (status.accountSet !== true) return "noAccount"
  if (status.daemon !== true && status.running !== true) return "noDaemon"
  return ""
}

function connectBlockMessage(reason) {
  if (reason === "noAccount") return "Sign in to connect"
  if (reason === "noDaemon") return "nym-vpnd is not running"
  if (reason === "notInstalled") return "nym-vpnc is not installed"
  return ""
}

function reconcileDesired(desired, running, connecting) {
  var want = Number(desired)
  if (want !== 0 && want !== 1) return -1
  if (connecting === true) return want
  if (running === true) return want === 1 ? -1 : 0
  return -1
}

function parseSplitGet(raw) {
  var failed = { ok: false, supported: true, excludedPids: [], excludedCount: 0, hasStateFile: true, legacyPending: false }
  var text = String(raw || "").trim()
  if (text === "") return failed
  try {
    var parsed = JSON.parse(text)
    if (!parsed || typeof parsed !== "object") return failed
    var pids = asPids(parsed.excludedPids)
    return {
      ok: parsed.ok === true,
      supported: parsed.supported === true,
      excludedPids: pids,
      excludedCount: pids.length,
      hasStateFile: parsed.hasStateFile !== false,
      legacyPending: parsed.legacyPending === true
    }
  } catch (e) {
    return failed
  }
}

function parseSplitSync(raw) {
  var failed = { valid: false, ok: false, supported: false, names: [], attached: [], unmanagedExcluded: [], legacyStateDetected: false, legacyRemoved: [] }
  var text = String(raw || "").trim()
  if (text === "") return failed
  try {
    var parsed = JSON.parse(text)
    if (!parsed || typeof parsed !== "object") return failed
    return {
      valid: true,
      ok: parsed.ok !== false,
      supported: parsed.supported === true,
      names: asSplitRules(parsed.names),
      attached: asAttached(parsed.attached),
      unmanagedExcluded: asUnmanagedExcluded(parsed.unmanagedExcluded),
      legacyStateDetected: parsed.legacyStateDetected === true,
      legacyRemoved: asPids(parsed.legacyRemoved)
    }
  } catch (e) {
    return failed
  }
}

function parseRunningProcesses(raw) {
  var text = String(raw || "").trim()
  if (text === "") return []
  try {
    var parsed = JSON.parse(text)
    if (!parsed || typeof parsed !== "object") return []
    return asRunningProcesses(parsed.processes)
  } catch (e) {
    return []
  }
}

function processOptions(processes, excluded) {
  var skip = {}
  var blocked = asProcessNames(excluded)
  for (var i = 0; i < blocked.length; i++) skip[blocked[i]] = true
  var rows = asRunningProcesses(processes)
  var result = []
  for (var j = 0; j < rows.length; j++) {
    if (skip[rows[j].name]) continue
    var count = rows[j].pids.length
    result.push({
      value: rows[j].name,
      label: rows[j].name,
      description: count === 1 ? "1 process" : (String(count) + " processes")
    })
  }
  result.sort(function(a, b) { return String(a.label).localeCompare(String(b.label)) })
  return result
}

function attachedCount(name, attached) {
  var key = asProcessName(name)
  var rows = asAttached(attached)
  for (var i = 0; i < rows.length; i++) {
    if (rows[i].name === key) return rows[i].pids.length
  }
  return 0
}

function runningCount(name, runningProcesses) {
  var key = asProcessName(name)
  var rows = asRunningProcesses(runningProcesses)
  for (var i = 0; i < rows.length; i++) {
    if (rows[i].name === key) return rows[i].pids.length
  }
  return 0
}

function resetLabel(resetUtc, nowMs) {
  var value = String(resetUtc || "").trim()
  if (value === "") return ""
  var then = Date.parse(value)
  if (!isFinite(then)) return "Resets " + value
  var now = nowMs === undefined ? Date.now() : Number(nowMs)
  var diff = then - now
  if (diff <= 0) return "Resets soon"
  var minutes = Math.round(diff / 60000)
  if (minutes < 60) return "Resets in " + minutes + "m"
  var hours = Math.round(minutes / 60)
  if (hours < 36) return "Resets in " + hours + "h"
  return "Resets " + value.slice(0, 10)
}

function deriveProfileState(cfg) {
  if (!cfg || typeof cfg !== "object") return "fastest"
  var entryCountry = asCountryCode(cfg.entryCountry)
  var exitCountry = asCountryCode(cfg.exitCountry)
  if (entryCountry !== "" || exitCountry !== "") return "custom"

  var twoHop = cfg.twoHop === true
  var entryAuto = cfg.entryAuto === true
  var exitAuto = cfg.exitAuto === true
  var entryEx = cfg.entryExcludeUser === true
  var exitEx = cfg.exitExcludeUser === true
  var entryRand = cfg.entryRandom === true
  var exitRand = cfg.exitRandom === true
  var frontingAlways = asFrontingMode(cfg.frontingMode) === "always"
  var circumvention = cfg.circumvention === true

  if (!twoHop) {
    if (entryAuto && exitAuto && entryEx && exitEx && !frontingAlways) return "most-private"
    return "custom"
  }
  if (entryRand && (exitRand || (exitAuto && exitEx)) && !frontingAlways) return "random"
  if (entryAuto && exitAuto && entryEx && exitEx) {
    return (frontingAlways || circumvention) ? "safest" : "custom"
  }
  if (entryAuto && exitAuto && !entryEx && !exitEx) {
    return frontingAlways ? "custom" : "fastest"
  }
  return "custom"
}

function mixnetExpectedLatencyMs(averagePacketDelay) {
  var d = (averagePacketDelay === null || averagePacketDelay === undefined)
    ? 15
    : Math.max(0, Math.min(200, Number(averagePacketDelay) || 0))
  var latency = 2 * (6 * 50 + 3 * d)
  return Math.round(latency / 10) * 10
}

function mixnetPacketRateLabel(messageSendingDelay, disablePoissonRate) {
  if (disablePoissonRate === true) return "Unthrottled"
  var d = (messageSendingDelay === null || messageSendingDelay === undefined)
    ? 20
    : Number(messageSendingDelay)
  if (!isFinite(d)) return "Up to 1 Mbps"
  if (d <= 10) return "Up to 2 Mbps"
  if (d <= 20) return "Up to 1 Mbps"
  return "Up to 0.7 Mbps"
}

function mixnetSummaryText(cfg) {
  if (!cfg || typeof cfg !== "object") return "1 Mbps · 690 ms"
  var rate = cfg.disablePoissonRate === true
    ? "Unthrottled"
    : mixnetPacketRateLabel(cfg.messageSendingDelay, false).replace("Up to ", "")
  var rtt = mixnetExpectedLatencyMs(cfg.averagePacketDelay)
  return rate + " · " + rtt + " ms"
}

function formatConnectedRoute(opts) {
  if (!opts || typeof opts !== "object") return "Disconnected"
  if (opts.connecting === true) return "Connecting…"
  if (opts.running !== true) return opts.statusText ? String(opts.statusText) : "Disconnected"
  var mode = opts.twoHop === true ? "Fast" : "Mixnet"
  var entry = asCountryCode(opts.connectedEntryCountry) || asCountryCode(opts.entryCountry)
  if (entry === "") entry = opts.entryRandom ? "Random" : "Auto"
  var exit = asCountryCode(opts.connectedExitCountry) || asCountryCode(opts.exitCountry)
  if (exit === "") exit = opts.exitRandom ? "Random" : "Auto"
  return mode + " · " + entry + " → " + exit
}

var MONTH_NAMES = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December"
]

function formatDateLabel(isoUtc) {
  var raw = String(isoUtc || "").trim()
  if (raw === "") return ""
  var ms = Date.parse(raw)
  if (!isFinite(ms)) return raw
  var d = new Date(ms)
  return d.getUTCDate() + " " + MONTH_NAMES[d.getUTCMonth()] + " " + d.getUTCFullYear()
}

function parseDesktopApps(raw) {
  var text = String(raw || "").trim()
  if (text === "") return []
  try {
    var parsed = JSON.parse(text)
    if (!parsed || typeof parsed !== "object" || !Array.isArray(parsed.apps)) return []
    var rows = []
    var seen = {}
    for (var i = 0; i < parsed.apps.length; i++) {
      var row = parsed.apps[i]
      if (!row || typeof row !== "object") continue
      var execName = asProcessName(row.execName)
      var name = asString(row.name, "").trim()
      if (execName === "" || name === "") continue
      var execPath = asProcessPath(row.execPath)
      var dedupeKey = execPath !== "" ? execPath : execName
      if (seen[dedupeKey]) continue
      seen[dedupeKey] = true

      var rawPaths = asProcessNames(row.matchPaths || [])
      var matchPaths = []
      for (var m = 0; m < rawPaths.length; m++) {
        if (rawPaths[m].charAt(0) === "/" && matchPaths.indexOf(rawPaths[m]) < 0) {
          matchPaths.push(rawPaths[m])
        }
      }
      if (execPath !== "" && matchPaths.indexOf(execPath) < 0) matchPaths.unshift(execPath)

      var rawAliases = asProcessNames(row.aliases || [])
      var aliases = []
      for (var a = 0; a < rawAliases.length; a++) {
        if (rawAliases[a].charAt(0) === "/" && aliases.indexOf(rawAliases[a]) < 0) {
          aliases.push(rawAliases[a])
        }
      }
      if (aliases.length === 0) aliases = matchPaths.slice()

      rows.push({
        id: asString(row.id, execName),
        name: name,
        execName: execName,
        execPath: execPath,
        icon: asString(row.icon, ""),
        matchPaths: matchPaths,
        aliases: aliases
      })
    }
    rows.sort(function(a, b) { return a.name.toLowerCase().localeCompare(b.name.toLowerCase()) })
    return rows
  } catch (e) {
    return []
  }
}

function _pathBasename(p) {
  var s = String(p || "").trim()
  var idx = s.lastIndexOf("/")
  return idx >= 0 ? s.slice(idx + 1).toLowerCase() : s.toLowerCase()
}

function _sectionLetterFor(label) {
  var ch = String(label || "").trim().charAt(0).toUpperCase()
  return /^[A-Z]$/.test(ch) ? ch : "#"
}

function buildSplitCatalog(apps, runningProcesses, excludedNames, attached, wrappers) {
  var appRows = Array.isArray(apps) ? apps : []
  var procRows = asRunningProcesses(runningProcesses)
  var rules = asSplitRules(excludedNames)
  var attachedRows = asAttached(attached)
  var wrapperList = asProcessNames(wrappers)

  var wrapperSet = {}
  for (var w = 0; w < wrapperList.length; w++) wrapperSet[wrapperList[w]] = true

  var ruleSet = {}
  for (var r = 0; r < rules.length; r++) ruleSet[rules[r]] = true

  var attachedMap = {}
  for (var a = 0; a < attachedRows.length; a++) {
    attachedMap[attachedRows[a].name] = attachedRows[a].pids
  }

  var claimedProcs = {}
  var claimedRules = {}
  var items = []

  function procKey(proc) {
    return proc.exe !== "" ? proc.exe : proc.name
  }

  function findRunningPids(needles) {
    var pids = []
    var seenPid = {}
    for (var i = 0; i < procRows.length; i++) {
      var proc = procRows[i]
      var exeBase = _pathBasename(proc.exe)
      var matched = false
      for (var n = 0; n < needles.length; n++) {
        var needle = needles[n]
        if (needle.charAt(0) === "/") {
          if (proc.exe !== "" && proc.exe === needle) {
            matched = true
            break
          }
        } else {
          if (proc.name === needle || (exeBase !== "" && exeBase === needle)) {
            matched = true
            break
          }
        }
      }
      if (!matched) continue
      claimedProcs[procKey(proc)] = true
      for (var p = 0; p < proc.pids.length; p++) {
        var pid = proc.pids[p]
        if (!seenPid[pid]) {
          seenPid[pid] = true
          pids.push(pid)
        }
      }
    }
    pids.sort(function(x, y) { return x - y })
    return pids
  }

  function findAttachedPids(needles) {
    var pids = []
    var seenPid = {}
    for (var n = 0; n < needles.length; n++) {
      var list = attachedMap[needles[n]] || []
      for (var p = 0; p < list.length; p++) {
        if (!seenPid[list[p]]) {
          seenPid[list[p]] = true
          pids.push(list[p])
        }
      }
    }
    pids.sort(function(x, y) { return x - y })
    return pids
  }

  for (var i = 0; i < appRows.length; i++) {
    var app = appRows[i]
    if (!app || !app.execName) continue
    var matchPaths = []
    var rawMatch = Array.isArray(app.matchPaths) ? app.matchPaths : []
    for (var m = 0; m < rawMatch.length; m++) {
      var mp = asProcessPath(rawMatch[m])
      if (mp !== "" && matchPaths.indexOf(mp) < 0) matchPaths.push(mp)
    }
    var appExecPath = asProcessPath(app.execPath)
    if (appExecPath !== "" && matchPaths.indexOf(appExecPath) < 0) matchPaths.unshift(appExecPath)

    var canToggle = appExecPath !== ""
    var toggleKey = canToggle ? appExecPath : ""
    var runNeedles = matchPaths.slice()
    var ruleNeedles = matchPaths.slice()

    var matchedRule = ""
    for (var n = 0; n < ruleNeedles.length; n++) {
      if (ruleSet[ruleNeedles[n]]) {
        matchedRule = ruleNeedles[n]
        claimedRules[matchedRule] = true
        break
      }
    }

    var runPids = runNeedles.length > 0 ? findRunningPids(runNeedles) : []
    var attPids = ruleNeedles.length > 0 ? findAttachedPids(ruleNeedles) : []
    var hasWrapper = matchedRule !== "" && !!(wrapperSet[matchedRule] || wrapperSet[_pathBasename(matchedRule)])
    var key = matchedRule !== "" ? matchedRule : (canToggle ? toggleKey : ("unresolved:" + app.execName))

    items.push({
      key: key,
      toggleKey: toggleKey,
      canToggle: canToggle,
      label: app.name,
      subtitle: canToggle ? appExecPath : "Executable path unresolved",
      icon: app.icon || "",
      aliases: matchPaths.slice(),
      execPath: appExecPath,
      isDesktopApp: true,
      isDirect: matchedRule !== "",
      isRunning: runPids.length > 0,
      runningPids: runPids,
      attachedPids: attPids,
      hasWrapper: hasWrapper,
      sectionLetter: _sectionLetterFor(app.name)
    })
  }

  for (var j = 0; j < rules.length; j++) {
    var rule = rules[j]
    if (claimedRules[rule]) continue
    var rNeedles = [rule]
    var rPids = findRunningPids(rNeedles)
    var aPids = findAttachedPids(rNeedles)
    var base = _pathBasename(rule)
    items.push({
      key: rule,
      toggleKey: rule,
      canToggle: true,
      label: rule,
      subtitle: "Executable path",
      icon: "",
      aliases: [rule],
      execPath: rule,
      isDesktopApp: false,
      isDirect: true,
      isRunning: rPids.length > 0,
      runningPids: rPids,
      attachedPids: aPids,
      hasWrapper: !!(wrapperSet[rule] || wrapperSet[base]),
      sectionLetter: _sectionLetterFor(base)
    })
  }

  for (var k = 0; k < procRows.length; k++) {
    var proc = procRows[k]
    var pKey = procKey(proc)
    if (claimedProcs[pKey]) continue
    var hasExe = proc.exe !== "" && asProcessPath(proc.exe) !== ""
    var exePath = hasExe ? asProcessPath(proc.exe) : ""
    var matchedProcRule = (hasExe && ruleSet[exePath]) ? exePath : ""
    var procAtt = matchedProcRule !== "" && attachedMap[matchedProcRule]
      ? attachedMap[matchedProcRule].slice()
      : []
    items.push({
      key: matchedProcRule !== "" ? matchedProcRule : pKey,
      toggleKey: hasExe ? exePath : "",
      canToggle: hasExe,
      label: proc.name,
      subtitle: hasExe ? exePath : "Executable path unresolved",
      icon: "",
      aliases: hasExe ? [exePath, proc.name] : [proc.name],
      execPath: exePath,
      isDesktopApp: false,
      isDirect: matchedProcRule !== "",
      isRunning: proc.pids.length > 0,
      runningPids: proc.pids.slice(),
      attachedPids: procAtt,
      hasWrapper: matchedProcRule !== "" && !!(wrapperSet[matchedProcRule] || wrapperSet[_pathBasename(matchedProcRule)]),
      sectionLetter: _sectionLetterFor(proc.name)
    })
  }

  return items
}

function filterSplitCatalog(catalog, tab, query) {
  var items = Array.isArray(catalog) ? catalog : []
  var activeTab = String(tab || "apps").toLowerCase()
  var q = String(query || "").trim().toLowerCase()
  var filtered = []

  for (var i = 0; i < items.length; i++) {
    var item = items[i]
    if (!item) continue
    if (activeTab === "direct") {
      if (!item.isDirect) continue
    } else if (activeTab === "running") {
      if (!item.isRunning && (!item.attachedPids || item.attachedPids.length === 0)) continue
    } else {
      // "apps" tab shows installed desktop apps + saved direct rules (and running items while searching)
      if (!item.isDesktopApp && !item.isDirect && q === "") continue
    }

    if (q !== "") {
      var hay = (
        String(item.label || "") + " " +
        String(item.key || "") + " " +
        String(item.subtitle || "") + " " +
        (Array.isArray(item.aliases) ? item.aliases.join(" ") : "")
      ).toLowerCase()
      if (hay.indexOf(q) < 0) continue
    }
    filtered.push(item)
  }

  if (activeTab === "apps" && q === "") {
    filtered.sort(function(a, b) {
      if (a.isDirect !== b.isDirect) return a.isDirect ? -1 : 1
      return String(a.label).toLowerCase().localeCompare(String(b.label).toLowerCase())
    })
  } else {
    filtered.sort(function(a, b) {
      return String(a.label).toLowerCase().localeCompare(String(b.label).toLowerCase())
    })
  }
  return filtered
}

function canQuickAddSplitQuery(query, excludedNames) {
  var raw = String(query || "").trim()
  if (raw === "" || /\s/.test(raw)) return ""
  var rule = asSplitRule(raw)
  if (rule === "") return ""
  var existing = asSplitRules(excludedNames)
  if (existing.indexOf(rule) >= 0) return ""
  return rule
}

function splitSummaryText(enabled, excludedNames, attached, unmanagedCount, needsReset) {
  var rules = asSplitRules(excludedNames)
  var ext = Math.max(0, Math.round(asNumber(unmanagedCount, 0)))
  if (needsReset === true) {
    if (enabled === false) return "Off · reset needed"
    return rules.length > 0 ? (rules.length + " Direct · reset needed") : "Reset needed"
  }
  if (enabled === false) {
    if (ext > 0) return "Off · " + ext + " active"
    return rules.length > 0 ? ("Off · " + rules.length + " saved") : "Off"
  }
  if (rules.length === 0) {
    return ext > 0 ? (ext + " external active") : "All apps via NymVPN"
  }
  var attachedRows = asAttached(attached)
  var totalPids = 0
  for (var i = 0; i < attachedRows.length; i++) {
    totalPids += attachedRows[i].pids.length
  }
  if (ext > 0) {
    return rules.length + " Direct · +" + ext + " external"
  }
  if (totalPids > 0) {
    return rules.length + " Direct · " + totalPids + " bypassed"
  }
  return rules.length + " Direct"
}

function validateDnsInput(raw) {
  var text = String(raw || "").trim()
  if (text === "" || /\s/.test(text)) return ""
  if (/^(udp|tcp|tls|https|quic|h3):\/\/\S+$/i.test(text)) return text
  // IPv4 or IPv4:port
  if (/^(\d{1,3}\.){3}\d{1,3}(:\d{1,5})?$/.test(text)) {
    var hostOnly = text.split(":")[0]
    var octets = hostOnly.split(".")
    for (var i = 0; i < 4; i++) {
      var n = Number(octets[i])
      if (!isFinite(n) || n < 0 || n > 255) return ""
    }
    return text
  }
  // IPv6 or [IPv6]:port
  if (/^\[?[0-9a-fA-F:]+\]?(:\d{1,5})?$/.test(text) && text.indexOf(":") >= 0) {
    return text
  }
  return ""
}

function validatePort(raw) {
  var s = String(raw || "").trim()
  if (!/^\d+$/.test(s)) return 0
  var n = parseInt(s, 10)
  if (!isFinite(n) || n < 1 || n > 65535) return 0
  return n
}

if (typeof module !== "undefined") {
  module.exports = {
    defaultStatus: defaultStatus,
    parseStatus: parseStatus,
    formatGb: formatGb,
    formatAmount: formatAmount,
    usageText: usageText,
    quotaWarning: quotaWarning,
    countryOptions: countryOptions,
    countryLabel: countryLabel,
    gatewaySelectorValue: gatewaySelectorValue,
    locationOptions: locationOptions,
    asCountryCodes: asCountryCodes,
    isMnemonicShape: isMnemonicShape,
    connectBlockReason: connectBlockReason,
    connectBlockMessage: connectBlockMessage,
    reconcileDesired: reconcileDesired,
    resetLabel: resetLabel,
    asProcessNames: asProcessNames,
    asSplitRule: asSplitRule,
    asSplitRules: asSplitRules,
    findLegacySplitRules: findLegacySplitRules,
    asUnmanagedExcluded: asUnmanagedExcluded,
    parseSplitGet: parseSplitGet,
    parseSplitSync: parseSplitSync,
    parseRunningProcesses: parseRunningProcesses,
    processOptions: processOptions,
    attachedCount: attachedCount,
    runningCount: runningCount,
    deriveProfileState: deriveProfileState,
    mixnetExpectedLatencyMs: mixnetExpectedLatencyMs,
    mixnetPacketRateLabel: mixnetPacketRateLabel,
    mixnetSummaryText: mixnetSummaryText,
    formatConnectedRoute: formatConnectedRoute,
    formatDateLabel: formatDateLabel,
    parseDesktopApps: parseDesktopApps,
    buildSplitCatalog: buildSplitCatalog,
    filterSplitCatalog: filterSplitCatalog,
    canQuickAddSplitQuery: canQuickAddSplitQuery,
    splitSummaryText: splitSummaryText,
    validateDnsInput: validateDnsInput,
    validatePort: validatePort,
    parseIpcBool: parseIpcBool
  }
}
