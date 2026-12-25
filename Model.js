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
    userCountry: "",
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
      count: asNumber(row.count, 0),
      highCount: asNumber(row.highCount, 0)
    })
  }
  return rows
}

function asCountryCodes(value) {
  var source = asArray(value)
  var rows = []
  var seen = {}
  for (var i = 0; i < source.length; i++) {
    var code = asCountryCode(source[i])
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
    next.userCountry = asCountryCode(parsed.userCountry)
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

function gatewaySelectorValue(country, isAuto, excludeUser, isRandom, autoCustom) {
  if (autoCustom === true) return "auto-custom"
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
  var configuredCountry = asCountryCode(cfg.configuredCountry)
  var running = cfg.running === true
  var countryRows = countryOptions(countries, extras)
  var connectedName = (running && connectedCountry !== "")
    ? countryLabel(connectedCountry, countryRows)
    : ""
  var activeCustomCode = (running && connectedCountry !== "") ? connectedCountry : configuredCountry
  var activeCustomName = activeCustomCode !== "" ? countryLabel(activeCustomCode, countryRows) : ""
  var eligibility = countEligibility(countries, cfg.excludedContinents, cfg.excludedCountries)
  var hasExclusions = asContinentIds(cfg.excludedContinents).length > 0 || asCountryCodes(cfg.excludedCountries).length > 0
  var customDesc = "Configure excluded continents & countries"
  if (eligibility.total > 0 && hasExclusions) {
    if (eligibility.eligible === 0) customDesc = "0 eligible — adjust exclusions"
    else customDesc = "Excludes " + eligibility.excluded + " · " + eligibility.eligible + " eligible"
  } else if (hasExclusions) {
    var totalRules = effectiveExcludedCount(cfg.excludedContinents, cfg.excludedCountries, countries)
    customDesc = "Excludes " + totalRules + (totalRules === 1 ? " country" : " countries")
  }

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
      value: "auto-custom",
      label: (selectedValue === "auto-custom" && activeCustomName !== "")
        ? ("Auto (Custom) · " + activeCustomName)
        : "Auto · Custom exclusions",
      description: customDesc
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
  if (cfg.entryAutoCustom === true || cfg.exitAutoCustom === true) return "custom"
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

var CONTINENTS = [
  { id: "europe", label: "Europe" },
  { id: "north-america", label: "North America" },
  { id: "south-america", label: "South America" },
  { id: "asia", label: "Asia" },
  { id: "africa", label: "Africa" },
  { id: "oceania", label: "Oceania" }
]

var CONTINENT_MAP = {}
;(function() {
  for (var i = 0; i < CONTINENTS.length; i++) {
    CONTINENT_MAP[CONTINENTS[i].id] = CONTINENTS[i].label
  }
})()

var COUNTRY_CONTINENTS = {
  // Europe
  AD: "europe", AL: "europe", AT: "europe", BA: "europe", BE: "europe",
  BG: "europe", BY: "europe", CH: "europe", CY: "europe", CZ: "europe",
  DE: "europe", DK: "europe", EE: "europe", ES: "europe", FI: "europe",
  FO: "europe", FR: "europe", GB: "europe", GI: "europe", GR: "europe",
  HR: "europe", HU: "europe", IE: "europe", IM: "europe", IS: "europe",
  IT: "europe", JE: "europe", LI: "europe", LT: "europe", LU: "europe",
  LV: "europe", MC: "europe", MD: "europe", ME: "europe", MK: "europe",
  MT: "europe", NL: "europe", NO: "europe", PL: "europe", PT: "europe",
  RO: "europe", RS: "europe", RU: "europe", SE: "europe", SI: "europe",
  SK: "europe", SM: "europe", UA: "europe", VA: "europe", XK: "europe",
  // North America
  AG: "north-america", AI: "north-america", AW: "north-america", BB: "north-america",
  BM: "north-america", BS: "north-america", BZ: "north-america", CA: "north-america",
  CR: "north-america", CU: "north-america", DM: "north-america", DO: "north-america",
  GD: "north-america", GL: "north-america", GT: "north-america", HN: "north-america",
  HT: "north-america", JM: "north-america", KY: "north-america", LC: "north-america",
  MQ: "north-america", MX: "north-america", NI: "north-america", PA: "north-america",
  PR: "north-america", SV: "north-america", TC: "north-america", TT: "north-america",
  US: "north-america", VG: "north-america", VI: "north-america",
  // South America
  AR: "south-america", BO: "south-america", BR: "south-america", CL: "south-america",
  CO: "south-america", EC: "south-america", GY: "south-america", PE: "south-america",
  PY: "south-america", SR: "south-america", UY: "south-america", VE: "south-america",
  // Asia
  AE: "asia", AF: "asia", AM: "asia", AZ: "asia", BD: "asia", BH: "asia",
  BN: "asia", BT: "asia", CN: "asia", GE: "asia", HK: "asia", ID: "asia",
  IL: "asia", IN: "asia", IQ: "asia", IR: "asia", JO: "asia", JP: "asia",
  KG: "asia", KH: "asia", KP: "asia", KR: "asia", KW: "asia", KZ: "asia",
  LA: "asia", LB: "asia", LK: "asia", MM: "asia", MN: "asia", MO: "asia",
  MV: "asia", MY: "asia", NP: "asia", OM: "asia", PH: "asia", PK: "asia",
  PS: "asia", QA: "asia", SA: "asia", SG: "asia", SY: "asia", TH: "asia",
  TJ: "asia", TL: "asia", TM: "asia", TR: "asia", TW: "asia", UZ: "asia",
  VN: "asia", YE: "asia",
  // Africa
  AO: "africa", BF: "africa", BI: "africa", BJ: "africa", BW: "africa",
  CD: "africa", CF: "africa", CG: "africa", CI: "africa", CM: "africa",
  CV: "africa", DJ: "africa", DZ: "africa", EG: "africa", ER: "africa",
  ET: "africa", GA: "africa", GH: "africa", GM: "africa", GN: "africa",
  GQ: "africa", GW: "africa", KE: "africa", LR: "africa", LS: "africa",
  LY: "africa", MA: "africa", MG: "africa", ML: "africa", MR: "africa",
  MU: "africa", MW: "africa", MZ: "africa", NA: "africa", NE: "africa",
  NG: "africa", RE: "africa", RW: "africa", SC: "africa", SD: "africa",
  SL: "africa", SN: "africa", SO: "africa", SS: "africa", SZ: "africa",
  TD: "africa", TG: "africa", TN: "africa", TZ: "africa", UG: "africa",
  ZA: "africa", ZM: "africa", ZW: "africa",
  // Oceania
  AS: "oceania", AU: "oceania", FJ: "oceania", GU: "oceania",
  NZ: "oceania", PG: "oceania", TO: "oceania"
}

var FALLBACK_COUNTRY_NAMES = {
  AE: "United Arab Emirates", AF: "Afghanistan", AL: "Albania", AM: "Armenia",
  AR: "Argentina", AT: "Austria", AU: "Australia", AZ: "Azerbaijan",
  BA: "Bosnia and Herzegovina", BD: "Bangladesh", BE: "Belgium", BG: "Bulgaria",
  BH: "Bahrain", BN: "Brunei", BR: "Brazil", BY: "Belarus", CA: "Canada",
  CH: "Switzerland", CL: "Chile", CN: "China", CO: "Colombia", CR: "Costa Rica",
  CU: "Cuba", CY: "Cyprus", CZ: "Czechia", DE: "Germany", DK: "Denmark",
  DZ: "Algeria", EC: "Ecuador", EE: "Estonia", EG: "Egypt", ES: "Spain",
  ET: "Ethiopia", FI: "Finland", FR: "France", GB: "United Kingdom",
  GE: "Georgia", GR: "Greece", HK: "Hong Kong", HR: "Croatia", HU: "Hungary",
  ID: "Indonesia", IE: "Ireland", IL: "Israel", IN: "India", IQ: "Iraq",
  IR: "Iran", IS: "Iceland", IT: "Italy", JO: "Jordan", JP: "Japan",
  KH: "Cambodia", KP: "North Korea", KR: "South Korea", KW: "Kuwait",
  KZ: "Kazakhstan", LA: "Laos", LB: "Lebanon", LT: "Lithuania", LU: "Luxembourg",
  LV: "Latvia", LY: "Libya", MA: "Morocco", MD: "Moldova", MM: "Myanmar",
  MX: "Mexico", MY: "Malaysia", NG: "Nigeria", NL: "Netherlands", NO: "Norway",
  NP: "Nepal", NZ: "New Zealand", OM: "Oman", PK: "Pakistan", PL: "Poland",
  PT: "Portugal", QA: "Qatar", RO: "Romania", RS: "Serbia", RU: "Russia",
  SA: "Saudi Arabia", SD: "Sudan", SE: "Sweden", SG: "Singapore", SI: "Slovenia",
  SK: "Slovakia", SY: "Syria", TH: "Thailand", TJ: "Tajikistan", TM: "Turkmenistan",
  TR: "Turkey", TW: "Taiwan", UA: "Ukraine", US: "United States", UZ: "Uzbekistan",
  VE: "Venezuela", VN: "Vietnam", XK: "Kosovo", YE: "Yemen", ZA: "South Africa"
}

var EXCLUSION_PRESETS = [
  {
    id: "five-eyes",
    label: "5 Eyes",
    shortDesc: "Core SIGINT alliance (US, GB, CA, AU, NZ)",
    countries: ["AU", "CA", "GB", "NZ", "US"]
  },
  {
    id: "fourteen-eyes",
    label: "14 Eyes",
    shortDesc: "SIGINT mass-surveillance & traffic-analysis alliance",
    countries: ["AU", "BE", "CA", "DE", "DK", "ES", "FR", "GB", "IT", "NL", "NO", "NZ", "SE", "US"]
  },
  {
    id: "high-surveillance",
    label: "High Surveillance",
    shortDesc: "Heavy DPI traffic analysis, data retention & state censorship",
    countries: [
      "AE", "AZ", "BD", "BH", "BY", "CN", "CU", "DZ", "EG", "ET",
      "HK", "ID", "IN", "IQ", "IR", "JO", "KH", "KP", "KW", "KZ",
      "LA", "LY", "MA", "MM", "MY", "OM", "PK", "QA", "RU", "SA",
      "SD", "SG", "SY", "TH", "TJ", "TM", "TR", "UZ", "VE", "VN", "YE"
    ]
  },
  {
    id: "isp-porn-blocks",
    label: "ISP Porn Blocks",
    shortDesc: "Nationwide ISP / firewall blocking of adult content",
    countries: [
      "AE", "AF", "BD", "BH", "BN", "BY", "CN", "CU", "EG", "ID",
      "IN", "IQ", "IR", "JO", "KH", "KP", "KR", "KW", "KZ", "LA",
      "LB", "LY", "MY", "NP", "OM", "PK", "QA", "RU", "SA", "SD",
      "SG", "SY", "TH", "TM", "TR", "UA", "UZ", "VN", "YE"
    ]
  },
  {
    id: "age-verification",
    label: "Age-Verification",
    shortDesc: "Mandatory online ID / age-verification laws (UK, EU, US, AU)",
    countries: ["AU", "DE", "ES", "FR", "GB", "IE", "IT", "US"]
  },
  {
    id: "anti-piracy",
    label: "Anti-Piracy Laws",
    shortDesc: "Strict media-piracy fines, P2P monitoring & ISP copyright blocks",
    countries: [
      "AE", "AT", "AU", "BE", "CA", "DE", "DK", "FI", "FR", "GB",
      "GR", "IE", "IT", "JP", "KR", "NO", "NZ", "PT", "SA",
      "SE", "SG", "TW", "US"
    ]
  }
]

function asContinentIds(value) {
  var source = asArray(value)
  var out = []
  var seen = {}
  for (var i = 0; i < source.length; i++) {
    var id = String(source[i] || "").trim().toLowerCase()
    if (!CONTINENT_MAP[id] || seen[id]) continue
    seen[id] = true
    out.push(id)
  }
  return out
}

function continentForCountry(code) {
  var cc = asCountryCode(code)
  if (cc === "") return "other"
  return COUNTRY_CONTINENTS[cc] || "other"
}

function continentLabel(continentId) {
  var id = String(continentId || "").trim().toLowerCase()
  return CONTINENT_MAP[id] || "Other"
}

function countriesInContinent(continentId, availableCountries) {
  var id = String(continentId || "").trim().toLowerCase()
  if (!CONTINENT_MAP[id]) return []
  var seen = {}
  var out = []
  for (var code in COUNTRY_CONTINENTS) {
    if (COUNTRY_CONTINENTS[code] === id && !seen[code]) {
      seen[code] = true
      out.push(code)
    }
  }
  var avail = asCountryRows(availableCountries)
  for (var i = 0; i < avail.length; i++) {
    var cc = avail[i].code
    if (continentForCountry(cc) === id && !seen[cc]) {
      seen[cc] = true
      out.push(cc)
    }
  }
  out.sort()
  return out
}

function effectiveExcludedSet(excludedContinents, excludedCountries, availableCountries) {
  var continents = asContinentIds(excludedContinents)
  var countries = asCountryCodes(excludedCountries)
  var set = {}
  for (var i = 0; i < countries.length; i++) set[countries[i]] = true
  for (var c = 0; c < continents.length; c++) {
    var members = countriesInContinent(continents[c], availableCountries)
    for (var m = 0; m < members.length; m++) set[members[m]] = true
  }
  return set
}

function effectiveExcludedCount(excludedContinents, excludedCountries, availableCountries) {
  var set = effectiveExcludedSet(excludedContinents, excludedCountries, availableCountries)
  var count = 0
  for (var k in set) {
    if (set[k]) count++
  }
  return count
}

function _isContinentFullyExcluded(continentId, continents, countries, availableCountries) {
  if (continents.indexOf(continentId) >= 0) return true
  var avail = asCountryRows(availableCountries)
  var availInCont = []
  for (var i = 0; i < avail.length; i++) {
    if (continentForCountry(avail[i].code) === continentId) availInCont.push(avail[i].code)
  }
  if (availInCont.length === 0) return false
  var set = effectiveExcludedSet(continents, countries, availableCountries)
  for (var j = 0; j < availInCont.length; j++) {
    if (!set[availInCont[j]]) return false
  }
  return true
}

function setContinentExclusion(excludedContinents, excludedCountries, continentId, excluded, availableCountries) {
  var id = String(continentId || "").trim().toLowerCase()
  var continents = asContinentIds(excludedContinents)
  var countries = asCountryCodes(excludedCountries)
  if (!CONTINENT_MAP[id]) return { continents: continents, countries: countries }

  var members = countriesInContinent(id, availableCountries)
  var memberSet = {}
  for (var i = 0; i < members.length; i++) memberSet[members[i]] = true

  var nextContinents = []
  for (var c = 0; c < continents.length; c++) {
    if (continents[c] !== id) nextContinents.push(continents[c])
  }
  var nextCountries = []
  for (var k = 0; k < countries.length; k++) {
    if (!memberSet[countries[k]]) nextCountries.push(countries[k])
  }

  if (excluded === true) {
    nextContinents.push(id)
  }
  nextCountries.sort()
  return { continents: nextContinents, countries: nextCountries }
}

function toggleContinentExclusion(excludedContinents, excludedCountries, continentId, availableCountries) {
  var id = String(continentId || "").trim().toLowerCase()
  var continents = asContinentIds(excludedContinents)
  var countries = asCountryCodes(excludedCountries)
  if (!CONTINENT_MAP[id]) return { continents: continents, countries: countries }
  var fullyExcluded = _isContinentFullyExcluded(id, continents, countries, availableCountries)
  return setContinentExclusion(continents, countries, id, !fullyExcluded, availableCountries)
}

function toggleCountryExclusion(excludedContinents, excludedCountries, code, availableCountries) {
  var cc = asCountryCode(code)
  var continents = asContinentIds(excludedContinents)
  var countries = asCountryCodes(excludedCountries)
  if (cc === "") return { continents: continents, countries: countries }

  var cont = continentForCountry(cc)
  var contIdx = continents.indexOf(cont)
  if (contIdx >= 0) {
    // Expand continent into individual countries minus `cc`
    var nextContinents = continents.filter(function(c) { return c !== cont })
    var members = countriesInContinent(cont, availableCountries)
    var seen = {}
    var nextCountries = []
    for (var i = 0; i < countries.length; i++) {
      if (countries[i] !== cc && !seen[countries[i]]) {
        seen[countries[i]] = true
        nextCountries.push(countries[i])
      }
    }
    for (var m = 0; m < members.length; m++) {
      if (members[m] !== cc && !seen[members[m]]) {
        seen[members[m]] = true
        nextCountries.push(members[m])
      }
    }
    nextCountries.sort()
    return { continents: nextContinents, countries: nextCountries }
  }

  var idx = countries.indexOf(cc)
  if (idx >= 0) {
    var removed = countries.filter(function(x) { return x !== cc })
    return { continents: continents, countries: removed }
  }
  var added = countries.concat([cc])
  added.sort()
  return { continents: continents, countries: added }
}

function getExclusionPreset(presetId) {
  var id = String(presetId || "").trim().toLowerCase()
  for (var i = 0; i < EXCLUSION_PRESETS.length; i++) {
    if (EXCLUSION_PRESETS[i].id === id) return EXCLUSION_PRESETS[i]
  }
  return null
}

function presetExclusionState(presetId, excludedContinents, excludedCountries, availableCountries) {
  var preset = getExclusionPreset(presetId)
  if (!preset) {
    return {
      id: String(presetId || ""),
      state: "off",
      excludedCount: 0,
      totalCount: 0,
      availableExcludedCount: 0,
      availableTotalCount: 0,
      availableCodes: []
    }
  }
  var set = effectiveExcludedSet(excludedContinents, excludedCountries, availableCountries)
  var avail = asCountryRows(availableCountries)
  var availMap = {}
  for (var a = 0; a < avail.length; a++) availMap[avail[a].code] = true

  var excludedCount = 0
  var availTotal = 0
  var availExcluded = 0
  var availCodes = []
  for (var i = 0; i < preset.countries.length; i++) {
    var cc = preset.countries[i]
    var isEx = !!set[cc]
    if (isEx) excludedCount++
    if (availMap[cc]) {
      availTotal++
      availCodes.push(cc)
      if (isEx) availExcluded++
    }
  }
  var total = preset.countries.length
  var state = excludedCount === 0 ? "off" : (excludedCount >= total ? "all" : "partial")
  return {
    id: preset.id,
    state: state,
    excludedCount: excludedCount,
    totalCount: total,
    availableExcludedCount: availExcluded,
    availableTotalCount: availTotal,
    availableCodes: availCodes
  }
}

function togglePresetExclusion(excludedContinents, excludedCountries, presetId, availableCountries) {
  var preset = getExclusionPreset(presetId)
  var continents = asContinentIds(excludedContinents)
  var countries = asCountryCodes(excludedCountries)
  if (!preset) return { continents: continents, countries: countries }

  var status = presetExclusionState(presetId, continents, countries, availableCountries)
  var presetSet = {}
  for (var i = 0; i < preset.countries.length; i++) presetSet[preset.countries[i]] = true

  if (status.state === "all") {
    // Expand any excluded continent overlapping preset countries, then remove all preset codes
    var nextContinents = []
    var expanded = {}
    for (var c = 0; c < continents.length; c++) {
      var cont = continents[c]
      var members = countriesInContinent(cont, availableCountries)
      var overlaps = false
      for (var m = 0; m < members.length; m++) {
        if (presetSet[members[m]]) {
          overlaps = true
          break
        }
      }
      if (overlaps) {
        for (var e = 0; e < members.length; e++) {
          if (!presetSet[members[e]]) expanded[members[e]] = true
        }
      } else {
        nextContinents.push(cont)
      }
    }
    for (var j = 0; j < countries.length; j++) {
      if (!presetSet[countries[j]]) expanded[countries[j]] = true
    }
    var nextCountries = []
    for (var key in expanded) {
      if (expanded[key]) nextCountries.push(key)
    }
    nextCountries.sort()
    return { continents: nextContinents, countries: nextCountries }
  }

  // Add all preset countries not already covered by an excluded continent
  var contCovered = effectiveExcludedSet(continents, [], availableCountries)
  var seen = {}
  var out = []
  for (var x = 0; x < countries.length; x++) {
    if (!seen[countries[x]]) {
      seen[countries[x]] = true
      out.push(countries[x])
    }
  }
  for (var p = 0; p < preset.countries.length; p++) {
    var code = preset.countries[p]
    if (!contCovered[code] && !seen[code]) {
      seen[code] = true
      out.push(code)
    }
  }
  out.sort()
  return { continents: continents, countries: out }
}

function countEligibility(availableCountries, excludedContinents, excludedCountries) {
  var rows = asCountryRows(availableCountries)
  var set = effectiveExcludedSet(excludedContinents, excludedCountries, rows)
  var excluded = 0
  var eligible = 0
  var highEligible = 0
  for (var i = 0; i < rows.length; i++) {
    if (set[rows[i].code]) {
      excluded++
    } else {
      eligible++
      if (rows[i].highCount > 0) highEligible++
    }
  }
  return {
    total: rows.length,
    excluded: excluded,
    eligible: eligible,
    highEligible: highEligible
  }
}

function exclusionSummaryText(excludedContinents, excludedCountries, availableCountries) {
  var continents = asContinentIds(excludedContinents)
  var countries = asCountryCodes(excludedCountries)
  if (continents.length === 0 && countries.length === 0) return "None"
  var stats = countEligibility(availableCountries, continents, countries)
  if (stats.total > 0) {
    if (stats.eligible === 0) return "All excluded!"
    if (stats.excluded === 0) {
      var offNet = effectiveExcludedCount(continents, countries, availableCountries)
      return offNet + " excluded"
    }
    return stats.excluded + " excluded · " + stats.eligible + " left"
  }
  var total = effectiveExcludedCount(continents, countries, availableCountries)
  return total + " excluded"
}

function buildExclusionCatalog(availableCountries, excludedContinents, excludedCountries) {
  var avail = asCountryRows(availableCountries)
  var continents = asContinentIds(excludedContinents)
  var countries = asCountryCodes(excludedCountries)
  var excludedSet = effectiveExcludedSet(continents, countries, avail)

  var availByCode = {}
  var contStats = {}
  for (var c = 0; c < CONTINENTS.length; c++) {
    contStats[CONTINENTS[c].id] = {
      availableCount: 0,
      excludedAvailableCount: 0,
      gatewayCount: 0,
      highCount: 0
    }
  }

  var countryItems = []
  for (var i = 0; i < avail.length; i++) {
    var row = avail[i]
    availByCode[row.code] = row
    var contId = continentForCountry(row.code)
    var isExcluded = !!excludedSet[row.code]
    if (contStats[contId]) {
      contStats[contId].availableCount++
      contStats[contId].gatewayCount += row.count
      contStats[contId].highCount += row.highCount
      if (isExcluded) contStats[contId].excludedAvailableCount++
    }
    countryItems.push({
      kind: "country",
      code: row.code,
      name: row.name,
      continentId: contId,
      continentLabel: continentLabel(contId),
      count: row.count,
      highCount: row.highCount,
      available: true,
      excluded: isExcluded,
      viaContinent: continents.indexOf(contId) >= 0
    })
  }

  // Include explicitly excluded countries without current gateways so users can inspect/remove them
  for (var j = 0; j < countries.length; j++) {
    var exCode = countries[j]
    if (availByCode[exCode]) continue
    var exCont = continentForCountry(exCode)
    countryItems.push({
      kind: "country",
      code: exCode,
      name: FALLBACK_COUNTRY_NAMES[exCode] || exCode,
      continentId: exCont,
      continentLabel: continentLabel(exCont),
      count: 0,
      highCount: 0,
      available: false,
      excluded: true,
      viaContinent: continents.indexOf(exCont) >= 0
    })
  }

  countryItems.sort(function(a, b) {
    if (a.available !== b.available) return a.available ? -1 : 1
    return String(a.name).toLowerCase().localeCompare(String(b.name).toLowerCase())
  })

  var continentItems = []
  for (var k = 0; k < CONTINENTS.length; k++) {
    var cid = CONTINENTS[k].id
    var st = contStats[cid]
    var directExcluded = continents.indexOf(cid) >= 0
    var allAvailExcluded = st.availableCount > 0 && st.excludedAvailableCount === st.availableCount
    var state = (directExcluded || allAvailExcluded)
      ? "all"
      : (st.excludedAvailableCount > 0 ? "partial" : "off")
    continentItems.push({
      kind: "continent",
      id: cid,
      label: CONTINENTS[k].label,
      availableCount: st.availableCount,
      excludedAvailableCount: st.excludedAvailableCount,
      gatewayCount: st.gatewayCount,
      highCount: st.highCount,
      excluded: state === "all",
      partial: state === "partial",
      state: state
    })
  }

  return {
    continents: continentItems,
    countries: countryItems
  }
}

function filterExclusionCatalog(catalog, tab, query, continentFilter) {
  var cat = catalog && typeof catalog === "object" ? catalog : { continents: [], countries: [] }
  var activeTab = String(tab || "continents").toLowerCase()
  var q = String(query || "").trim().toLowerCase()
  var contFilter = String(continentFilter || "").trim().toLowerCase()

  if (activeTab === "continents" && q === "") {
    return Array.isArray(cat.continents) ? cat.continents.slice() : []
  }

  var countries = Array.isArray(cat.countries) ? cat.countries : []
  var out = []
  for (var i = 0; i < countries.length; i++) {
    var item = countries[i]
    if (!item) continue
    if (activeTab === "excluded" && !item.excluded) continue
    if (activeTab === "countries" && !item.available && !item.excluded) continue
    if (contFilter !== "" && item.continentId !== contFilter) continue
    if (q !== "") {
      var hay = (
        String(item.name || "") + " " +
        String(item.code || "") + " " +
        String(item.continentLabel || "")
      ).toLowerCase()
      if (hay.indexOf(q) < 0) continue
    }
    out.push(item)
  }

  out.sort(function(a, b) {
    if (activeTab === "excluded" && a.available !== b.available) return a.available ? -1 : 1
    return String(a.name).toLowerCase().localeCompare(String(b.name).toLowerCase())
  })
  return out
}

function effectiveUserCountry(overrideCode, detectedCode) {
  return asCountryCode(overrideCode) || asCountryCode(detectedCode)
}

function isUserCountryMatch(configuredCountry, connectedCountry, running, userCountry) {
  var user = asCountryCode(userCountry)
  if (user === "") return false
  var conn = asCountryCode(connectedCountry)
  var conf = asCountryCode(configuredCountry)
  var active = (running === true && conn !== "") ? conn : conf
  return active !== "" && active === user
}

function pickCustomAutoCountry(countries, excludedContinents, excludedCountries, opts) {
  var cfg = opts && typeof opts === "object" ? opts : {}
  var rows = asCountryRows(countries)
  var excludedSet = effectiveExcludedSet(excludedContinents, excludedCountries, rows)
  var avoid = asCountryCode(cfg.avoidCountry)
  var preferDiff = asCountryCode(cfg.preferDifferentFrom)
  var rng = typeof cfg.rng === "function" ? cfg.rng : Math.random

  var eligible = []
  var highEligibleTotal = 0
  for (var i = 0; i < rows.length; i++) {
    if (excludedSet[rows[i].code]) continue
    eligible.push(rows[i])
    if (rows[i].highCount > 0) highEligibleTotal++
  }

  if (eligible.length === 0) {
    return {
      code: "",
      tier: "none",
      eligibleCount: 0,
      highEligibleCount: 0,
      sameHopFallback: false
    }
  }

  var pool = eligible
  var sameHopFallback = false
  if (avoid !== "") {
    var nonAvoid = eligible.filter(function(r) { return r.code !== avoid })
    if (nonAvoid.length > 0) pool = nonAvoid
    else sameHopFallback = true
  }

  var highPool = pool.filter(function(r) { return r.highCount > 0 })
  var tier = highPool.length > 0 ? "high" : "any"
  var candidates = highPool.length > 0 ? highPool : pool

  if (preferDiff !== "" && candidates.length > 1) {
    var diffPool = candidates.filter(function(r) { return r.code !== preferDiff })
    if (diffPool.length > 0) candidates = diffPool
  }

  var rawRand = Number(rng())
  if (!isFinite(rawRand) || rawRand < 0) rawRand = 0
  if (rawRand >= 1) rawRand = 0.999999
  var index = Math.floor(rawRand * candidates.length)
  if (index < 0) index = 0
  if (index >= candidates.length) index = candidates.length - 1

  return {
    code: candidates[index].code,
    tier: tier,
    eligibleCount: eligible.length,
    highEligibleCount: highEligibleTotal,
    sameHopFallback: sameHopFallback
  }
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
    parseIpcBool: parseIpcBool,
    CONTINENTS: CONTINENTS,
    COUNTRY_CONTINENTS: COUNTRY_CONTINENTS,
    EXCLUSION_PRESETS: EXCLUSION_PRESETS,
    asContinentIds: asContinentIds,
    continentForCountry: continentForCountry,
    continentLabel: continentLabel,
    countriesInContinent: countriesInContinent,
    effectiveExcludedSet: effectiveExcludedSet,
    effectiveExcludedCount: effectiveExcludedCount,
    setContinentExclusion: setContinentExclusion,
    toggleContinentExclusion: toggleContinentExclusion,
    toggleCountryExclusion: toggleCountryExclusion,
    getExclusionPreset: getExclusionPreset,
    presetExclusionState: presetExclusionState,
    togglePresetExclusion: togglePresetExclusion,
    countEligibility: countEligibility,
    exclusionSummaryText: exclusionSummaryText,
    buildExclusionCatalog: buildExclusionCatalog,
    filterExclusionCatalog: filterExclusionCatalog,
    effectiveUserCountry: effectiveUserCountry,
    isUserCountryMatch: isUserCountryMatch,
    pickCustomAutoCountry: pickCustomAutoCountry
  }
}
