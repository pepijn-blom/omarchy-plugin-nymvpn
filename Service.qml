import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import "Model.js" as Model

Item {
  id: root

  property var settings: ({})

  property bool installed: false
  property bool daemon: false
  property bool running: false
  property bool connecting: false
  // Optimistic toggle: -1 follows the daemon, 0/1 until reality catches up.
  property int _desired: -1
  readonly property bool active: _desired === -1 ? running : (_desired === 1)
  property bool _userIntentConnected: false
  property int _reconnectRetries: 0
  property bool refreshing: false
  property bool twoHop: true
  property bool ipv6: true
  property bool circumvention: false
  property string bridgeMode: "off"
  property string transportPreference: "auto"
  property string frontingMode: "onRetry"
  property bool gatewayIndependence: false
  property bool lanAllow: true
  property bool adBlock: false
  property bool customDns: false
  property var customDnsList: []
  property var defaultDnsList: []
  property bool defaultDnsQuad9: true
  property bool residentialExit: false
  property string profile: "fastest"
  property bool profileSupported: false
  property bool entryAuto: false
  property bool exitAuto: false
  property bool entryExcludeUser: false
  property bool exitExcludeUser: false
  property bool entryRandom: false
  property bool exitRandom: false
  property bool entryAutoCustom: false
  property bool exitAutoCustom: false
  property var autoExcludedContinents: []
  property var autoExcludedCountries: []
  property bool _entryAutoCustomPending: false
  property bool _exitAutoCustomPending: false
  property string _lastResolvedEntryCustom: ""
  property string _lastResolvedExitCustom: ""
  property bool geoExclusion: false
  property string geoExclusionCountries: ""
  property bool sentry: false
  property bool networkStats: false
  property bool autoConnect: false
  property var mixnetLoopCoverDelay: null
  property var mixnetAveragePacketDelay: null
  property var mixnetMessageSendingDelay: null
  property bool mixnetDisablePoissonRate: false
  property bool mixnetDisableBackgroundCover: false
  property string socks5State: "Disabled"
  property bool socks5Enabled: false
  property string socks5Listen: ""
  property string httpRpcListen: ""
  property string socks5Error: ""
  property int socks5Connections: 0
  property string subscriptionStatus: ""
  property string subscriptionValidUntilUtc: ""
  property int remainingDevices: 0
  property string accountIdDetail: ""
  property string deviceIdDetail: ""
  property bool accountDetailsLoading: false
  property bool diagnosing: false
  property string diagnosticSummary: ""
  property string statusText: "Checking…"
  property string tunnelState: "Unknown"
  property string entryCountry: ""
  property string exitCountry: ""
  property string connectedEntryCountry: ""
  property string connectedExitCountry: ""
  property string detectedUserCountry: ""
  readonly property string userCountry: Model.effectiveUserCountry(setting("userCountry", ""), detectedUserCountry)
  readonly property bool entryIsUserCountry: Model.isUserCountryMatch(entryCountry, connectedEntryCountry, running, userCountry)
  readonly property bool exitIsUserCountry: Model.isUserCountryMatch(exitCountry, connectedExitCountry, running, userCountry)
  property bool accountSet: false
  property bool bandwidthExceeded: false
  property double usedGb: 0
  property double limitGb: 0
  property string resetUtc: ""
  property bool quotaKnown: false
  property double quotaPercent: 0
  property var entryCountries: []
  property var exitCountries: []
  property string actionStatus: ""
  property string lastError: ""
  property bool splitSupported: true
  property bool splitEnabled: true
  property var splitAttached: []
  property var splitWrappers: []
  property var splitLegacyRules: []
  property var splitUnmanagedExcluded: []
  property bool splitMigrationNeedsReset: false
  property var runningProcesses: []
  property var desktopApps: []
  property var _splitPending: null
  property bool _splitPendingClear: false
  property bool _splitClearing: false
  property bool _splitReconcilingLegacy: false
  property bool _splitReconciled: false
  readonly property bool splitSyncing: splitSyncProcess.running
  readonly property bool appsLoading: desktopAppsProcess.running

  signal splitLegacyRulesCleared(var rules)
  signal customAutoModeCleared(string kind)

  property bool loggingIn: false

  readonly property int refreshIntervalSec: intSetting("refreshIntervalSec", 30, 5, 3600)
  property var splitExclude: []
  readonly property bool busy: actionProcess.running || connecting || loginProcess.running
  readonly property bool quotaWarn: Model.quotaWarning(quotaPercent, bandwidthExceeded)
  readonly property string blockReason: Model.connectBlockReason({
    installed: root.installed,
    daemon: root.daemon,
    running: root.running,
    accountSet: root.accountSet
  })
  readonly property string blockMessage: Model.connectBlockMessage(blockReason)
  readonly property string helperPath: resolveScript("status.py")
  readonly property string loginPath: resolveScript("login.py")
  readonly property string splitPath: resolveScript("split.py")
  readonly property string rpcPath: resolveScript("daemon_rpc.py")

  property string _dumpOutput: ""
  property string _dumpError: ""
  property string _actionOutput: ""
  property string _actionError: ""
  property string _loginSecret: ""
  property string _loginOutput: ""
  property string _loginError: ""
  property string _splitSyncOutput: ""
  property string _splitListOutput: ""
  property string _splitGetOutput: ""
  property string _desktopAppsOutput: ""
  property string _accountGetOutput: ""
  property string _deviceGetOutput: ""
  property bool _splitProbed: false
  property var _pendingMixnetFallback: null

  function setting(name, fallback) {
    var value = settings ? settings[name] : undefined
    return value === undefined || value === null ? fallback : value
  }

  function intSetting(name, fallback, min, max) {
    var n = parseInt(String(setting(name, fallback)), 10)
    if (!isFinite(n)) n = fallback
    if (n < min) n = min
    if (n > max) n = max
    return n
  }

  function resolveScript(name) {
    var url = Qt.resolvedUrl(name)
    var path = url ? String(url) : ""
    if (path.indexOf("file://") === 0) path = path.substring(7)
    try {
      return decodeURIComponent(path)
    } catch (e) {
      return path
    }
  }

  function applySnapshot(raw) {
    var parsed = Model.parseStatus(raw)
    installed = parsed.installed === true
    daemon = parsed.daemon === true
    running = parsed.running === true
    connecting = parsed.connecting === true
    if (running) {
      _userIntentConnected = true
      _reconnectRetries = 0
      autoReconnectTimer.stop()
    }
    _desired = Model.reconcileDesired(_desired, running, connecting)
    twoHop = parsed.twoHop === true
    ipv6 = parsed.ipv6 !== false
    circumvention = parsed.circumvention === true
    bridgeMode = String(parsed.bridgeMode || "off")
    transportPreference = String(parsed.transportPreference || "auto")
    frontingMode = String(parsed.frontingMode || "onRetry")
    gatewayIndependence = parsed.gatewayIndependence === true
    lanAllow = parsed.lanAllow !== false
    adBlock = parsed.adBlock === true
    customDns = parsed.customDns === true
    customDnsList = Array.isArray(parsed.customDnsList) ? parsed.customDnsList : []
    defaultDnsList = Array.isArray(parsed.defaultDnsList) ? parsed.defaultDnsList : []
    defaultDnsQuad9 = parsed.defaultDnsQuad9 !== false
    residentialExit = parsed.residentialExit === true
    profile = String(parsed.profile || "fastest")
    profileSupported = parsed.profileSupported === true
    entryAuto = parsed.entryAuto === true
    exitAuto = parsed.exitAuto === true
    entryExcludeUser = parsed.entryExcludeUser === true
    exitExcludeUser = parsed.exitExcludeUser === true
    entryRandom = parsed.entryRandom === true
    exitRandom = parsed.exitRandom === true
    geoExclusion = parsed.geoExclusion === true
    geoExclusionCountries = String(parsed.geoExclusionCountries !== undefined && parsed.geoExclusionCountries !== null ? parsed.geoExclusionCountries : "")
    sentry = parsed.sentry === true
    networkStats = parsed.networkStats === true
    autoConnect = parsed.autoConnect === true
    mixnetLoopCoverDelay = parsed.mixnetLoopCoverDelay
    mixnetAveragePacketDelay = parsed.mixnetAveragePacketDelay
    mixnetMessageSendingDelay = parsed.mixnetMessageSendingDelay
    mixnetDisablePoissonRate = parsed.mixnetDisablePoissonRate === true
    mixnetDisableBackgroundCover = parsed.mixnetDisableBackgroundCover === true
    socks5State = String(parsed.socks5State || "Disabled")
    socks5Enabled = parsed.socks5Enabled === true
    socks5Listen = String(parsed.socks5Listen || "")
    httpRpcListen = String(parsed.httpRpcListen || "")
    socks5Error = String(parsed.socks5Error || "")
    socks5Connections = Number(parsed.socks5Connections || 0)
    subscriptionStatus = String(parsed.subscriptionStatus || "")
    subscriptionValidUntilUtc = String(parsed.subscriptionValidUntilUtc || "")
    remainingDevices = Number(parsed.remainingDevices || 0)
    statusText = String(parsed.statusText || (installed ? "Disconnected" : "Not installed"))
    tunnelState = String(parsed.state || "Unknown")
    entryCountry = String(parsed.entryCountry || "")
    exitCountry = String(parsed.exitCountry || "")
    connectedEntryCountry = String(parsed.connectedEntryCountry || "")
    connectedExitCountry = String(parsed.connectedExitCountry || "")
    if (parsed.userCountry) detectedUserCountry = String(parsed.userCountry)
    accountSet = parsed.accountSet === true
    bandwidthExceeded = parsed.bandwidthExceeded === true
    usedGb = Number(parsed.usedGb || 0)
    limitGb = Number(parsed.limitGb || 0)
    resetUtc = String(parsed.resetUtc || "")
    quotaKnown = parsed.quotaKnown === true
    quotaPercent = Number(parsed.quotaPercent || 0)
    if (!installed) {
      entryCountries = []
      exitCountries = []
    } else {
      if (parsed.entryCountries && parsed.entryCountries.length > 0) entryCountries = parsed.entryCountries
      if (parsed.exitCountries && parsed.exitCountries.length > 0) exitCountries = parsed.exitCountries
    }
    lastError = String(parsed.lastError || "")
    if (!installed) statusText = "Not installed"
    else if (!running && !connecting) {
      var blocked = Model.connectBlockMessage(Model.connectBlockReason({
        installed: installed,
        daemon: daemon,
        running: running,
        accountSet: accountSet
      }))
      if (blocked !== "") statusText = blocked
      else if (!daemon) statusText = parsed.statusText || "Daemon unavailable"
    }
    if (installed && daemon) {
      if (!actionProcess.running && !running && !connecting) {
        if (entryAutoCustom && !_entryAutoCustomPending && _lastResolvedEntryCustom !== "" && (entryAuto || entryRandom) && entryCountry === "") {
          entryAutoCustom = false
          _lastResolvedEntryCustom = ""
          customAutoModeCleared("entry")
        }
        if (exitAutoCustom && !_exitAutoCustomPending && _lastResolvedExitCustom !== "" && (exitAuto || exitRandom) && exitCountry === "") {
          exitAutoCustom = false
          _lastResolvedExitCustom = ""
          customAutoModeCleared("exit")
        }
        if ((entryAutoCustom && entryCountries.length > 0 && _hopNeedsCustomResolve("entry")) ||
            (exitAutoCustom && exitCountries.length > 0 && _hopNeedsCustomResolve("exit"))) {
          customAutoReconcileTimer.restart()
        }
      }
      if (entryAutoCustom || exitAutoCustom) recomputeOptimisticProfile()
      syncConfiguredSettings(parsed)
      checkAutoRecovery()
    }
  }

  property var _syncedSettings: ({})
  property bool _autoConnectAttempted: false

  function normalizeGeoCountries(raw) {
    var parts = String(raw || "").toUpperCase().split(/[\s,]+/)
    var cleaned = []
    var seen = {}
    for (var i = 0; i < parts.length; i++) {
      var code = parts[i]
      if (/^[A-Z]{2}$/.test(code) && !seen[code]) {
        seen[code] = true
        cleaned.push(code)
      }
    }
    return cleaned.join(" ")
  }

  function syncConfiguredSettings(snapshot) {
    if (!installed || !daemon || !snapshot || actionProcess.running) return

    var items = [
      { key: "ipv6", current: snapshot.ipv6, fn: setIpv6 },
      { key: "adBlock", current: snapshot.adBlock, fn: setAdBlock },
      { key: "lanAllow", current: snapshot.lanAllow, fn: setLanAllow },
      { key: "gatewayIndependence", current: snapshot.gatewayIndependence, fn: setGatewayIndependence },
      { key: "residentialExit", current: snapshot.residentialExit, fn: setResidentialExit },
      { key: "sentry", current: snapshot.sentry, fn: setSentry },
      { key: "networkStats", current: snapshot.networkStats, fn: setNetworkStats }
    ]

    for (var i = 0; i < items.length; i++) {
      var item = items[i]
      var configured = settings ? settings[item.key] : undefined
      if (configured !== undefined && configured !== null && configured !== item.current && _syncedSettings[item.key] !== configured) {
        _syncedSettings[item.key] = configured
        item.fn(configured)
        return
      }
    }

    if (settings && settings.geoExclusionCountries !== undefined && settings.geoExclusionCountries !== null) {
      var wantGeo = normalizeGeoCountries(settings.geoExclusionCountries)
      var haveGeo = normalizeGeoCountries(snapshot.geoExclusionCountries)
      if ((wantGeo !== haveGeo || _syncedSettings.geoExclusionCountries !== wantGeo) && _syncedSettings.geoExclusionCountries !== settings.geoExclusionCountries) {
        _syncedSettings.geoExclusionCountries = settings.geoExclusionCountries
        setGeoExclusionCountries(wantGeo)
        return
      }
    }

    if (!entryAutoCustom && settings && settings.defaultEntryCountry && !snapshot.entryCountry && !snapshot.entryAuto && !snapshot.entryRandom && _syncedSettings.defaultEntryCountry !== settings.defaultEntryCountry) {
      _syncedSettings.defaultEntryCountry = settings.defaultEntryCountry
      setEntryCountry(settings.defaultEntryCountry)
      return
    }

    if (!exitAutoCustom && settings && settings.defaultExitCountry && !snapshot.exitCountry && !snapshot.exitAuto && !snapshot.exitRandom && _syncedSettings.defaultExitCountry !== settings.defaultExitCountry) {
      _syncedSettings.defaultExitCountry = settings.defaultExitCountry
      setExitCountry(settings.defaultExitCountry)
      return
    }

    if (settings && settings.autoConnect === true && !_autoConnectAttempted) {
      if (snapshot.accountSet && !snapshot.running && !snapshot.connecting && snapshot.state === "Disconnected") {
        _autoConnectAttempted = true
        connectVpn()
      }
    }
  }

  function applyListen(raw) {
    var text = String(raw || "").trim()
    if (text === "") return
    try {
      var parsed = JSON.parse(text)
    } catch (e) {
      return
    }
    if (!parsed || typeof parsed !== "object") return
    var wasRunning = running
    if (parsed.running !== undefined) running = parsed.running === true
    if (parsed.connecting !== undefined) connecting = parsed.connecting === true
    if (running) {
      _userIntentConnected = true
      _reconnectRetries = 0
      autoReconnectTimer.stop()
      if (!wasRunning) delayedRefresh.restart()
    } else if (wasRunning && !running) {
      connectedEntryCountry = ""
      connectedExitCountry = ""
    }
    if (parsed.state) tunnelState = String(parsed.state)
    if (parsed.statusText) statusText = String(parsed.statusText)
    if (parsed.bandwidthExceeded !== undefined) bandwidthExceeded = parsed.bandwidthExceeded === true
    if (parsed.lastError !== undefined) lastError = String(parsed.lastError || "")
    _desired = Model.reconcileDesired(_desired, running, connecting)
    checkAutoRecovery()
  }

  function refresh(forceLists) {
    if (dumpProcess.running || helperPath === "") return
    _dumpOutput = ""
    _dumpError = ""
    refreshing = true
    dumpProcess.command = forceLists === true
      ? ["python3", helperPath, "--refresh-lists"]
      : ["python3", helperPath]
    dumpProcess.running = true
    if (!pollWatchdog.running) pollWatchdog.start()
  }

  function ensureListen() {
    if (!installed || !daemon || listenProcess.running || helperPath === "") return
    listenProcess.command = ["python3", helperPath, "listen"]
    listenProcess.running = true
  }

  function warnConnectBlocked() {
    if (blockMessage === "") return
    actionStatus = blockMessage
    actionStatusTimer.restart()
  }

  function checkAutoRecovery() {
    if (!_userIntentConnected || running || connecting || tunnelState !== "Error" || _reconnectRetries >= 3) return
    if (!autoReconnectTimer.running && !actionProcess.running) {
      autoReconnectTimer.interval = _reconnectRetries === 0 ? 3000 : 8000
      autoReconnectTimer.start()
    }
  }

  function toggle() {
    if (!installed) return false
    if (connecting) {
      hardDisconnect()
      return true
    }
    if (tunnelState === "Error") {
      return connectVpn()
    }
    if (active || running) {
      disconnectVpn()
      return true
    }
    return connectVpn()
  }

  function connectVpn() {
    if (!installed) return false
    if (blockReason !== "") {
      warnConnectBlocked()
      return false
    }
    if (entryAutoCustom && _hopNeedsCustomResolve("entry")) {
      var pickedEntry = resolveCustomAutoHop("entry", { avoidCountry: exitCountry })
      if (pickedEntry === "" && entryCountries.length > 0) {
        lastError = "No eligible countries match your Auto exclusions"
        actionStatus = lastError
        actionStatusTimer.restart()
        return false
      }
    }
    if (exitAutoCustom && (_hopNeedsCustomResolve("exit") || (entryAutoCustom && entryCountry !== "" && exitCountry === entryCountry && Model.countEligibility(exitCountries, autoExcludedContinents, autoExcludedCountries).eligible >= 2))) {
      var pickedExit = resolveCustomAutoHop("exit", { avoidCountry: entryCountry })
      if (pickedExit === "" && exitCountries.length > 0) {
        lastError = "No eligible countries match your Auto exclusions"
        actionStatus = lastError
        actionStatusTimer.restart()
        return false
      }
    }
    _userIntentConnected = true
    _reconnectRetries = 0
    autoReconnectTimer.stop()
    _desired = 1
    connecting = true
    if (tunnelState === "Error") {
      // nym-vpnd requires clearing a faulted error state with disconnect --wait
      // before it will accept a new connect. Queue disconnect first, then connect.
      runAction(["nym-vpnc", "disconnect", "--wait"])
      runAction(["nym-vpnc", "connect"])
      return true
    }
    runAction(["nym-vpnc", "connect"])
    return true
  }

  function disconnectVpn() {
    if (!installed) return
    _userIntentConnected = false
    _reconnectRetries = 0
    autoReconnectTimer.stop()
    _desired = 0
    connecting = false
    runAction(["nym-vpnc", "disconnect"])
  }

  function hardDisconnect() {
    if (!installed) return
    _userIntentConnected = false
    _reconnectRetries = 0
    autoReconnectTimer.stop()
    _desired = 0
    connecting = false
    _actionQueue = []
    if (actionProcess.running) {
      actionProcess.running = false
      Qt.callLater(function() { runAction(["nym-vpnc", "disconnect", "--wait"]) })
    } else {
      runAction(["nym-vpnc", "disconnect", "--wait"])
    }
  }

  function hardReset() {
    if (!installed) return
    hardDisconnect()
  }

  function recomputeOptimisticProfile() {
    profile = Model.deriveProfileState({
      twoHop: twoHop,
      circumvention: circumvention,
      frontingMode: frontingMode,
      entryCountry: entryCountry,
      exitCountry: exitCountry,
      entryAuto: entryAuto,
      exitAuto: exitAuto,
      entryExcludeUser: entryExcludeUser,
      exitExcludeUser: exitExcludeUser,
      entryRandom: entryRandom,
      exitRandom: exitRandom,
      entryAutoCustom: entryAutoCustom,
      exitAutoCustom: exitAutoCustom
    })
  }

  function setTwoHop(enabled) {
    if (!installed) return
    var on = enabled === true || enabled === "wg" || enabled === "on"
    twoHop = on
    _syncedSettings["twoHop"] = on
    recomputeOptimisticProfile()
    runAction(["nym-vpnc", "tunnel", "set", "--two-hop", on ? "on" : "off"])
  }

  function setIpv6(enabled) {
    if (!installed) return
    ipv6 = enabled === true
    _syncedSettings["ipv6"] = ipv6
    runAction(["nym-vpnc", "tunnel", "set", "--ipv6", ipv6 ? "on" : "off"])
  }

  function setBridgeMode(mode) {
    if (!installed) return
    var m = String(mode || "off").toLowerCase()
    if (m !== "off" && m !== "auto" && m !== "on") m = "off"
    bridgeMode = m
    circumvention = m !== "off"
    _syncedSettings["bridgeMode"] = m
    _syncedSettings["circumvention"] = circumvention
    recomputeOptimisticProfile()
    runAction(["nym-vpnc", "tunnel", "set", "--bridge-mode", m])
  }

  function setCircumvention(enabled) {
    setBridgeMode(enabled === true ? "on" : "off")
  }

  function setTransportPreference(pref) {
    if (!installed) return
    var p = String(pref || "auto").toLowerCase()
    if (p !== "auto" && p !== "quic" && p !== "tls" && p !== "ssh") p = "auto"
    transportPreference = p
    _syncedSettings["transportPreference"] = p
    runAction(["nym-vpnc", "tunnel", "set", "--transport-preference", p])
  }

  function setFrontingMode(mode) {
    if (!installed || rpcPath === "") return
    var raw = String(mode || "onRetry").toLowerCase()
    var m = raw === "always" ? "always" : (raw === "off" ? "off" : "onRetry")
    frontingMode = m
    _syncedSettings["frontingMode"] = m
    recomputeOptimisticProfile()
    runAction(["python3", rpcPath, "set-fronting", m])
  }

  function setMixnetTrafficConfig(cfg) {
    if (!installed) return
    var payload = {
      loopCoverDelay: cfg && cfg.loopCoverDelay !== undefined && cfg.loopCoverDelay !== null ? Math.round(Number(cfg.loopCoverDelay)) : null,
      averagePacketDelay: cfg && cfg.averagePacketDelay !== undefined && cfg.averagePacketDelay !== null ? Math.round(Number(cfg.averagePacketDelay)) : null,
      messageSendingDelay: cfg && cfg.messageSendingDelay !== undefined && cfg.messageSendingDelay !== null ? Math.round(Number(cfg.messageSendingDelay)) : null,
      disablePoissonRate: !!(cfg && cfg.disablePoissonRate),
      disableBackgroundCoverTraffic: !!(cfg && cfg.disableBackgroundCoverTraffic)
    }
    mixnetLoopCoverDelay = payload.loopCoverDelay
    mixnetAveragePacketDelay = payload.averagePacketDelay
    mixnetMessageSendingDelay = payload.messageSendingDelay
    mixnetDisablePoissonRate = payload.disablePoissonRate
    mixnetDisableBackgroundCover = payload.disableBackgroundCoverTraffic

    var fallbackCmd = [
      "nym-vpnc", "tunnel", "set",
      "--loop-cover-stream-average-delay", String(payload.loopCoverDelay !== null ? payload.loopCoverDelay : 200),
      "--average-packet-delay", String(payload.averagePacketDelay !== null ? payload.averagePacketDelay : 15),
      "--message-sending-delay", String(payload.messageSendingDelay !== null ? payload.messageSendingDelay : 20),
      "--disable-real-traffic-poisson-rate", payload.disablePoissonRate ? "on" : "off"
    ]
    if (rpcPath !== "") {
      _pendingMixnetFallback = fallbackCmd
      runAction(["python3", rpcPath, "set-mixnet", "--json", JSON.stringify(payload)])
    } else {
      _pendingMixnetFallback = null
      runAction(fallbackCmd)
    }
  }

  function restoreMixnetDefaults() {
    if (!installed) return
    mixnetLoopCoverDelay = null
    mixnetAveragePacketDelay = null
    mixnetMessageSendingDelay = null
    mixnetDisablePoissonRate = false
    mixnetDisableBackgroundCover = false

    var fallbackCmd = [
      "nym-vpnc", "tunnel", "set",
      "--loop-cover-stream-average-delay", "200",
      "--average-packet-delay", "15",
      "--message-sending-delay", "20",
      "--disable-real-traffic-poisson-rate", "off"
    ]
    if (rpcPath !== "") {
      _pendingMixnetFallback = fallbackCmd
      runAction(["python3", rpcPath, "set-mixnet", "--restore"])
    } else {
      _pendingMixnetFallback = null
      runAction(fallbackCmd)
    }
  }

  function setLanAllow(enabled) {
    if (!installed) return
    lanAllow = enabled === true
    _syncedSettings["lanAllow"] = lanAllow
    runAction(["nym-vpnc", "lan", "set", lanAllow ? "allow" : "block"])
  }

  function setAdBlock(enabled) {
    if (!installed) return
    adBlock = enabled === true
    _syncedSettings["adBlock"] = adBlock
    runAction(["nym-vpnc", "ad-block", "set", adBlock ? "on" : "off"])
  }

  function setCustomDns(enabled) {
    if (!installed) return
    customDns = enabled === true
    _syncedSettings["customDns"] = customDns
    runAction(["nym-vpnc", "dns", "custom", customDns ? "enable" : "disable"])
  }

  function setDefaultDnsQuad9(enabled) {
    if (!installed) return
    defaultDnsQuad9 = enabled === true
    runAction(["nym-vpnc", "dns", "default", "quad9", "set", defaultDnsQuad9 ? "on" : "off"])
  }

  function setAutoConnect(enabled) {
    if (!installed) return
    autoConnect = enabled === true
    _syncedSettings["autoConnect"] = autoConnect
    runAction(["nym-vpnc", "auto-connect", "set", autoConnect ? "on" : "off"])
  }

  function setResidentialExit(enabled) {
    if (!installed) return
    residentialExit = enabled === true
    _syncedSettings["residentialExit"] = residentialExit
    runAction(["nym-vpnc", "gateway", "set", "--residential-exit", residentialExit ? "on" : "off"])
  }

  function setGatewayIndependence(enabled) {
    if (!installed) return
    gatewayIndependence = enabled === true
    _syncedSettings["gatewayIndependence"] = gatewayIndependence
    runAction(["nym-vpnc", "tunnel", "set", "--gateway-independence", gatewayIndependence ? "on" : "off"])
  }

  function setProfile(name) {
    if (!installed) return
    var p = String(name || "fastest").toLowerCase()
    profile = p
    _syncedSettings["profile"] = p
    entryAutoCustom = false
    exitAutoCustom = false
    _entryAutoCustomPending = false
    _exitAutoCustomPending = false
    _lastResolvedEntryCustom = ""
    _lastResolvedExitCustom = ""
    if (p === "fastest") {
      twoHop = true
      entryCountry = ""
      exitCountry = ""
      entryAuto = true
      exitAuto = true
      entryExcludeUser = false
      exitExcludeUser = false
      entryRandom = false
      exitRandom = false
      frontingMode = "onRetry"
    } else if (p === "safest") {
      twoHop = true
      entryCountry = ""
      exitCountry = ""
      entryAuto = true
      exitAuto = true
      entryExcludeUser = true
      exitExcludeUser = true
      entryRandom = false
      exitRandom = false
      frontingMode = "always"
    } else if (p === "most-private") {
      twoHop = false
      entryCountry = ""
      exitCountry = ""
      entryAuto = true
      exitAuto = true
      entryExcludeUser = true
      exitExcludeUser = true
      entryRandom = false
      exitRandom = false
      frontingMode = "onRetry"
    } else if (p === "random") {
      twoHop = true
      entryCountry = ""
      exitCountry = ""
      entryAuto = false
      exitAuto = false
      entryExcludeUser = false
      exitExcludeUser = false
      entryRandom = true
      exitRandom = true
      frontingMode = "onRetry"
    }
    if (profileSupported) {
      runAction(["nym-vpnc", "profile", "set", p])
    } else {
      if (p === "fastest") {
        setBridgeMode("off")
        runAction(["nym-vpnc", "tunnel", "set", "--two-hop", "on"])
      } else if (p === "safest") {
        setBridgeMode("on")
        runAction(["nym-vpnc", "tunnel", "set", "--two-hop", "on"])
      } else if (p === "most-private") {
        runAction(["nym-vpnc", "tunnel", "set", "--two-hop", "off"])
      } else if (p === "random") {
        runAction(["nym-vpnc", "tunnel", "set", "--two-hop", "on"])
      }
    }
  }

  function setGeoExclusion(enabled) {
    if (!installed) return
    geoExclusion = enabled === true
    _syncedSettings["geoExclusion"] = geoExclusion
    runAction(["nym-vpnc", "geo-exclusion", "set", "enabled", geoExclusion ? "on" : "off"])
  }

  function setGeoExclusionCountries(countries) {
    if (!installed) return
    // Daemon v2026.12.2 only accepts CN and RU; anything else is rejected
    // with "unsupported country code". Normalize to ISO shape here and let
    // the daemon error surface via lastError/actionStatus on rejection.
    var joined = normalizeGeoCountries(countries)
    var cmd = ["nym-vpnc", "geo-exclusion", "set", "excluded-countries"]
    if (joined !== "") {
      var codes = joined.split(" ")
      for (var i = 0; i < codes.length; i++) cmd.push(codes[i])
    }
    geoExclusionCountries = joined
    _syncedSettings["geoExclusionCountries"] = countries
    runAction(cmd)
  }

  function setSentry(enabled) {
    if (!installed) return
    sentry = enabled === true
    _syncedSettings["sentry"] = sentry
    runAction(["nym-vpnc", "sentry", "set", sentry ? "on" : "off"])
  }

  function setNetworkStats(enabled) {
    if (!installed) return
    networkStats = enabled === true
    _syncedSettings["networkStats"] = networkStats
    runAction(["nym-vpnc", "network-stats", "set", "--enabled", networkStats ? "on" : "off"])
  }

  function runDiagnostics() {
    if (!installed || diagnosticProcess.running) return
    diagnosing = true
    diagnosticSummary = "Running diagnostics…"
    actionStatus = "Running diagnostics…"
    diagnosticProcess.running = true
  }

  function setCustomDnsList(servers) {
    if (!installed) return
    var clean = []
    var seen = {}
    var source = Array.isArray(servers) ? servers : []
    for (var i = 0; i < source.length; i++) {
      var v = String(source[i] || "").trim()
      if (v === "" || seen[v]) continue
      seen[v] = true
      clean.push(v)
    }
    customDnsList = clean
    _syncedSettings["customDnsServers"] = clean.join(" ")
    if (clean.length === 0) {
      runAction(["nym-vpnc", "dns", "custom", "clear"])
      return
    }
    var cmd = ["nym-vpnc", "dns", "custom", "set"]
    for (var j = 0; j < clean.length; j++) {
      var item = clean[j]
      if (item.indexOf("://") >= 0) {
        cmd.push("--url")
        cmd.push(item)
      } else {
        cmd.push("--plain")
        cmd.push(item)
      }
    }
    runAction(cmd)
  }

  function setCustomDnsServers(servers) {
    if (!installed) return
    var raw = String(servers || "").trim()
    var parts = raw === "" ? [] : raw.split(/[\s,]+/).filter(function(s) { return s.length > 0 })
    setCustomDnsList(parts)
  }

  function enableSocks5(socksPort, rpcPort) {
    if (!installed) return
    var sp = Model.validatePort(socksPort) || 1080
    var rp = Model.validatePort(rpcPort) || 8545
    var cmd = [
      "nym-vpnc", "socks5", "enable",
      "--socks5-address", "127.0.0.1:" + sp,
      "--rpc-address", "127.0.0.1:" + rp
    ]
    if (exitCountry !== "") {
      cmd.push("--exit-country")
      cmd.push(exitCountry)
    } else {
      cmd.push("--exit-random")
    }
    if (socks5Enabled) {
      runAction(["nym-vpnc", "socks5", "disable"])
    }
    socks5Enabled = true
    runAction(cmd)
  }

  function disableSocks5() {
    if (!installed) return
    socks5Enabled = false
    runAction(["nym-vpnc", "socks5", "disable"])
  }

  function _loadCustomAutoSettings() {
    entryAutoCustom = setting("entryAutoCustom", false) === true
    exitAutoCustom = setting("exitAutoCustom", false) === true
    autoExcludedContinents = Model.asContinentIds(settings ? settings.autoExcludedContinents : [])
    autoExcludedCountries = Model.asCountryCodes(settings ? settings.autoExcludedCountries : [])
  }

  function _countryAvailable(list, code) {
    var cc = Model.asCountryCodes([code])[0] || ""
    if (cc === "") return false
    var rows = Array.isArray(list) ? list : []
    for (var i = 0; i < rows.length; i++) {
      if (rows[i] && String(rows[i].code || "").toUpperCase() === cc) return true
    }
    return false
  }

  function _hopNeedsCustomResolve(kind) {
    var isExit = kind === "exit"
    if (isExit ? !exitAutoCustom : !entryAutoCustom) return false
    var list = isExit ? exitCountries : entryCountries
    var cur = Model.asCountryCodes([isExit ? exitCountry : entryCountry])[0] || ""
    if (cur === "") return true
    var excludedSet = Model.effectiveExcludedSet(autoExcludedContinents, autoExcludedCountries, list)
    if (excludedSet[cur]) return true
    if (list && list.length > 0 && !_countryAvailable(list, cur)) return true
    return false
  }

  function customAutoConflictReason() {
    if (!running && !connecting) return ""
    var conflicts = []
    var entryCode = Model.asCountryCodes([connectedEntryCountry || entryCountry])[0] || ""
    var exitCode = Model.asCountryCodes([connectedExitCountry || exitCountry])[0] || ""
    if (entryAutoCustom && entryCode !== "") {
      var eSet = Model.effectiveExcludedSet(autoExcludedContinents, autoExcludedCountries, entryCountries)
      if (eSet[entryCode]) conflicts.push("entry (" + entryCode + ")")
    }
    if (exitAutoCustom && exitCode !== "") {
      var xSet = Model.effectiveExcludedSet(autoExcludedContinents, autoExcludedCountries, exitCountries)
      if (xSet[exitCode]) conflicts.push("exit (" + exitCode + ")")
    }
    if (conflicts.length === 0) return ""
    return "Current " + conflicts.join(" & ") + " is now excluded"
  }

  function setCustomAutoExclusions(continents, countries) {
    autoExcludedContinents = Model.asContinentIds(continents)
    autoExcludedCountries = Model.asCountryCodes(countries)
    if (!running && !connecting && (entryAutoCustom || exitAutoCustom)) {
      if (_hopNeedsCustomResolve("entry") || _hopNeedsCustomResolve("exit")) {
        customAutoReconcileTimer.restart()
      }
    }
  }

  function resolveCustomAutoHop(kind, opts) {
    if (!installed) return ""
    var isExit = kind === "exit"
    var list = isExit ? exitCountries : entryCountries
    if (!list || list.length === 0) {
      if (isExit) _exitAutoCustomPending = true
      else _entryAutoCustomPending = true
      refresh(true)
      return ""
    }
    var cfg = opts && typeof opts === "object" ? opts : {}
    var avoid = cfg.avoidCountry !== undefined ? cfg.avoidCountry : (isExit ? entryCountry : exitCountry)
    var picked = Model.pickCustomAutoCountry(list, autoExcludedContinents, autoExcludedCountries, {
      avoidCountry: avoid,
      preferDifferentFrom: cfg.preferDifferentFrom || ""
    })
    if (picked.code === "") {
      if (isExit) _exitAutoCustomPending = false
      else _entryAutoCustomPending = false
      if (!cfg.silent) {
        actionStatus = "No eligible countries match your Auto exclusions"
        actionStatusTimer.restart()
      }
      return ""
    }
    if (isExit) {
      exitCountry = picked.code
      exitAuto = false
      exitExcludeUser = false
      exitRandom = false
      _exitAutoCustomPending = false
      _lastResolvedExitCustom = picked.code
      _syncedSettings["defaultExitCountry"] = ""
    } else {
      entryCountry = picked.code
      entryAuto = false
      entryExcludeUser = false
      entryRandom = false
      _entryAutoCustomPending = false
      _lastResolvedEntryCustom = picked.code
      _syncedSettings["defaultEntryCountry"] = ""
    }
    recomputeOptimisticProfile()
    runAction(["nym-vpnc", "gateway", "set", isExit ? "--exit-country" : "--entry-country", picked.code])
    return picked.code
  }

  function rerollCustomAuto(kind) {
    if (!installed) return false
    var doEntry = kind === "entry" || (!kind && entryAutoCustom)
    var doExit = kind === "exit" || (!kind && exitAutoCustom)
    if (!doEntry && !doExit) return false

    var prevEntry = entryCountry
    var prevExit = exitCountry
    var pickedEntry = ""
    var pickedExit = ""

    if (doEntry) {
      pickedEntry = resolveCustomAutoHop("entry", {
        avoidCountry: doExit ? "" : prevExit,
        preferDifferentFrom: prevEntry
      })
    }
    if (doExit) {
      pickedExit = resolveCustomAutoHop("exit", {
        avoidCountry: pickedEntry !== "" ? pickedEntry : entryCountry,
        preferDifferentFrom: prevExit
      })
    }
    if (pickedEntry === "" && pickedExit === "") return false

    if (running || connecting) {
      runAction(["nym-vpnc", "reconnect"])
    }
    var parts = []
    if (pickedEntry !== "") parts.push("Entry " + pickedEntry)
    if (pickedExit !== "") parts.push("Exit " + pickedExit)
    actionStatus = (running ? "Reconnecting: " : "Picked ") + parts.join(" · ")
    actionStatusTimer.restart()
    return true
  }

  function setEntryCountry(code) {
    if (!installed) return
    var raw = String(code || "").trim().toLowerCase()
    if (raw === "auto-custom") {
      entryAutoCustom = true
      entryAuto = false
      entryExcludeUser = false
      entryRandom = false
      _syncedSettings["defaultEntryCountry"] = ""
      recomputeOptimisticProfile()
      var picked = resolveCustomAutoHop("entry", { avoidCountry: exitCountry })
      if (picked !== "" && (running || connecting)) {
        runAction(["nym-vpnc", "reconnect"])
      }
      return
    }
    entryAutoCustom = false
    _entryAutoCustomPending = false
    _lastResolvedEntryCustom = ""
    if (raw === "auto") {
      entryCountry = ""
      entryAuto = true
      entryExcludeUser = false
      entryRandom = false
      _syncedSettings["defaultEntryCountry"] = ""
      recomputeOptimisticProfile()
      runAction(["nym-vpnc", "gateway", "set", "--entry-auto-exclude-jurisdiction", "off"])
      return
    }
    if (raw === "auto-foreign") {
      entryCountry = ""
      entryAuto = true
      entryExcludeUser = true
      entryRandom = false
      _syncedSettings["defaultEntryCountry"] = ""
      recomputeOptimisticProfile()
      runAction(["nym-vpnc", "gateway", "set", "--entry-auto-exclude-jurisdiction", "on"])
      return
    }
    if (raw === "random") {
      entryCountry = ""
      entryAuto = false
      entryExcludeUser = false
      entryRandom = true
      _syncedSettings["defaultEntryCountry"] = ""
      recomputeOptimisticProfile()
      runAction(["nym-vpnc", "gateway", "set", "--entry-random"])
      return
    }
    var value = Model.asCountryCodes([code])[0] || ""
    if (value === "") return
    entryCountry = value
    entryAuto = false
    entryExcludeUser = false
    entryRandom = false
    _syncedSettings["defaultEntryCountry"] = value
    recomputeOptimisticProfile()
    runAction(["nym-vpnc", "gateway", "set", "--entry-country", value])
  }

  function _loadSplitSettings() {
    var rawSplit = settings ? settings.splitExclude : []
    splitExclude = Model.asSplitRules(rawSplit)
    var foundLegacy = Model.findLegacySplitRules(rawSplit)
    if (foundLegacy.length > 0) {
      splitLegacyRules = foundLegacy
      splitMigrationNeedsReset = true
      _splitReconciled = false
    }
    splitEnabled = setting("splitEnabled", true) !== false
  }

  function setSplitExclude(names) {
    splitExclude = Model.asSplitRules(names)
  }

  function setSplitEnabled(enabled) {
    var on = enabled !== false
    splitEnabled = on
    if (!installed || splitPath === "") return
    if (!on) {
      clearSplit()
    } else if (splitExclude.length > 0 || splitLegacyRules.length > 0 || splitUnmanagedExcluded.length > 0 || splitMigrationNeedsReset) {
      syncSplit()
    }
  }

  function resetSplitExclusions() {
    _splitReconciled = true
    clearSplit()
  }

  function clearSplit() {
    if (!installed || splitPath === "") return
    if (splitSyncProcess.running) {
      _splitPending = []
      _splitPendingClear = true
      return
    }
    _splitPending = null
    _splitPendingClear = false
    _splitClearing = true
    _splitReconcilingLegacy = false
    _splitSyncOutput = ""
    splitSyncProcess.command = ["python3", splitPath, "clear"]
    splitSyncProcess.running = true
  }

  function syncSplit(names) {
    if (!installed || splitPath === "") return
    if (!splitEnabled) {
      clearSplit()
      return
    }
    var list = names !== undefined ? Model.asSplitRules(names) : splitExclude
    if (splitSyncProcess.running) {
      if (!_splitPendingClear) {
        _splitPending = list
      }
      return
    }
    _splitPending = null
    _splitPendingClear = false
    _splitClearing = false
    _splitReconcilingLegacy = splitLegacyRules.length > 0
    var command = ["python3", splitPath, "sync"]
    for (var i = 0; i < list.length; i++) {
      command.push("--exclude")
      command.push(list[i])
    }
    for (var j = 0; j < splitLegacyRules.length; j++) {
      command.push("--legacy-exclude")
      command.push(splitLegacyRules[j])
    }
    _splitSyncOutput = ""
    splitSyncProcess.command = command
    splitSyncProcess.running = true
  }

  function listRunning() {
    if (!installed || splitListProcess.running || splitPath === "") return
    _splitListOutput = ""
    splitListProcess.command = ["python3", splitPath, "list-running"]
    splitListProcess.running = true
  }

  function listDesktopApps() {
    if (desktopAppsProcess.running || splitPath === "") return
    _desktopAppsOutput = ""
    desktopAppsProcess.command = ["python3", splitPath, "list-apps"]
    desktopAppsProcess.running = true
  }

  function probeSplit() {
    if (!installed || !daemon || _splitProbed || splitGetProcess.running || splitPath === "") return
    _splitProbed = true
    _splitGetOutput = ""
    splitGetProcess.command = ["python3", splitPath, "get"]
    splitGetProcess.running = true
  }

  function setExitCountry(code) {
    if (!installed) return
    var raw = String(code || "").trim().toLowerCase()
    if (raw === "auto-custom") {
      exitAutoCustom = true
      exitAuto = false
      exitExcludeUser = false
      exitRandom = false
      _syncedSettings["defaultExitCountry"] = ""
      recomputeOptimisticProfile()
      var picked = resolveCustomAutoHop("exit", { avoidCountry: entryCountry })
      if (picked !== "" && (running || connecting)) {
        runAction(["nym-vpnc", "reconnect"])
      }
      return
    }
    exitAutoCustom = false
    _exitAutoCustomPending = false
    _lastResolvedExitCustom = ""
    if (raw === "auto") {
      exitCountry = ""
      exitAuto = true
      exitExcludeUser = false
      exitRandom = false
      _syncedSettings["defaultExitCountry"] = ""
      recomputeOptimisticProfile()
      runAction(["nym-vpnc", "gateway", "set", "--exit-auto-exclude-jurisdiction", "off"])
      return
    }
    if (raw === "auto-foreign") {
      exitCountry = ""
      exitAuto = true
      exitExcludeUser = true
      exitRandom = false
      _syncedSettings["defaultExitCountry"] = ""
      recomputeOptimisticProfile()
      runAction(["nym-vpnc", "gateway", "set", "--exit-auto-exclude-jurisdiction", "on"])
      return
    }
    if (raw === "random") {
      exitCountry = ""
      exitAuto = false
      exitExcludeUser = false
      exitRandom = true
      _syncedSettings["defaultExitCountry"] = ""
      recomputeOptimisticProfile()
      runAction(["nym-vpnc", "gateway", "set", "--exit-random"])
      return
    }
    var value = Model.asCountryCodes([code])[0] || ""
    if (value === "") return
    exitCountry = value
    exitAuto = false
    exitExcludeUser = false
    exitRandom = false
    _syncedSettings["defaultExitCountry"] = value
    recomputeOptimisticProfile()
    runAction(["nym-vpnc", "gateway", "set", "--exit-country", value])
  }

  function loadAccountDetails() {
    if (!installed || !daemon || !accountSet) {
      clearAccountDetails()
      return
    }
    accountDetailsLoading = true
    if (!accountGetProcess.running) {
      _accountGetOutput = ""
      accountGetProcess.running = true
    }
    if (!deviceGetProcess.running) {
      _deviceGetOutput = ""
      deviceGetProcess.running = true
    }
  }

  function clearAccountDetails() {
    accountIdDetail = ""
    deviceIdDetail = ""
    accountDetailsLoading = false
  }

  function copyText(text) {
    var s = String(text || "")
    if (s === "") return
    Quickshell.execDetached(["wl-copy", "--", s])
    actionStatus = "Copied to clipboard"
    actionStatusTimer.restart()
  }

  function openAccount() {
    Quickshell.execDetached(["omarchy-launch-browser", "https://nym.com/pricing?ref=NYM-PEPIJN"])
  }

  function forgetAccount() {
    if (!installed || !accountSet || loginProcess.running) return
    var wasUp = running || connecting || active
    clearAccountDetails()
    _userIntentConnected = false
    _reconnectRetries = 0
    autoReconnectTimer.stop()
    _desired = 0
    connecting = false
    actionStatus = "Signing out…"
    if (wasUp) runAction(["nym-vpnc", "disconnect", "--wait"])
    runAction(["nym-vpnc", "account", "forget"])
  }

  function setAccount(phrase) {
    if (!installed || loginProcess.running || accountSet || loginPath === "") return
    if (!Model.isMnemonicShape(phrase)) {
      lastError = "Invalid recovery phrase"
      actionStatus = lastError
      actionStatusTimer.restart()
      return
    }
    _loginSecret = String(phrase)
    _loginOutput = ""
    _loginError = ""
    loggingIn = true
    lastError = ""
    actionStatus = "Signing in…"
    loginProcess.command = [loginPath]
    loginProcess.running = true
  }

  property var _actionQueue: []

  function runAction(command) {
    if (!command || command.length === 0) return
    if (actionProcess.running) {
      _actionQueue.push(command)
      return
    }
    _actionOutput = ""
    _actionError = ""
    actionProcess.command = command
    actionProcess.running = true
  }

  function elideStatus(text) {
    var value = String(text || "").replace(/\s+/g, " ").trim()
    return value.length > 240 ? value.substring(0, 237) + "…" : value
  }

  Timer {
    id: refreshTimer
    interval: root.refreshIntervalSec * 1000
    repeat: true
    running: true
    triggeredOnStart: true
    onTriggered: root.refresh()
  }

  Timer {
    id: startupRamp
    property int ticks: 0
    interval: 2000
    repeat: true
    running: true
    onTriggered: {
      ticks += 1
      if (!root.daemon || root.running || ticks >= 5) startupRamp.running = false
      else root.refresh()
    }
  }

  Timer {
    id: delayedRefresh
    interval: 800
    repeat: false
    onTriggered: root.refresh(true)
  }

  Timer {
    id: pollWatchdog
    interval: 20000
    repeat: false
    onTriggered: {
      if (dumpProcess.running) {
        dumpProcess.running = false
        root.refreshing = false
        if (root.lastError === "") root.lastError = "NymVPN status timed out"
      }
    }
  }

  Timer {
    id: actionStatusTimer
    interval: 2200
    repeat: false
    onTriggered: root.actionStatus = ""
  }

  Timer {
    id: customAutoReconcileTimer
    interval: 400
    repeat: false
    onTriggered: {
      if (!root.installed || !root.daemon || root.running || root.connecting || actionProcess.running) return
      var pickedEntry = ""
      if (root.entryAutoCustom && root._hopNeedsCustomResolve("entry")) {
        pickedEntry = root.resolveCustomAutoHop("entry", { avoidCountry: root.exitCountry, silent: true })
      }
      if (root.exitAutoCustom && root._hopNeedsCustomResolve("exit")) {
        root.resolveCustomAutoHop("exit", { avoidCountry: pickedEntry !== "" ? pickedEntry : root.entryCountry, silent: true })
      }
    }
  }

  Process {
    id: dumpProcess
    running: false
    command: []
    stdout: StdioCollector { id: dumpStdout; waitForEnd: true; onStreamFinished: root._dumpOutput = text }
    stderr: StdioCollector { id: dumpStderr; waitForEnd: true; onStreamFinished: root._dumpError = text }
    onExited: function(exitCode) {
      root.refreshing = false
      pollWatchdog.stop()
      var stdout = String(dumpStdout.text || root._dumpOutput || "")
      var stderr = String(dumpStderr.text || root._dumpError || "")
      if (stdout.trim() !== "") root.applySnapshot(stdout)
      else {
        root.lastError = root.elideStatus(stderr || "Could not read NymVPN status")
        if (!root.installed) root.statusText = "Not installed"
      }
      if (root.installed && root.daemon) {
        root.ensureListen()
        root.probeSplit()
        if (root.splitLegacyRules.length > 0 && root.splitEnabled && !root._splitReconciled && !splitSyncProcess.running && !splitGetProcess.running) {
          root._splitReconciled = true
          root.syncSplit()
        }
      } else {
        root._splitProbed = false
        root._splitReconciled = false
        root.splitSupported = true
        root.splitAttached = []
        root.splitUnmanagedExcluded = []
        root.runningProcesses = []
      }
    }
  }

  Process {
    id: listenProcess
    running: false
    command: []
    stdout: SplitParser {
      onRead: function(data) { root.applyListen(data) }
    }
    onExited: function() {
      if (root.installed && root.daemon) listenRestart.restart()
    }
  }

  Timer {
    id: listenRestart
    interval: 2000
    repeat: false
    onTriggered: root.ensureListen()
  }

  Timer {
    id: autoReconnectTimer
    interval: 3000
    repeat: false
    onTriggered: {
      if (root._userIntentConnected && !root.running && !root.connecting && root.tunnelState === "Error" && root._reconnectRetries < 3) {
        root._reconnectRetries += 1
        root.connectVpn()
      }
    }
  }

  Process {
    id: actionProcess
    running: false
    command: []
    stdout: StdioCollector { id: actionStdout; waitForEnd: true; onStreamFinished: root._actionOutput = text }
    stderr: StdioCollector { id: actionStderr; waitForEnd: true; onStreamFinished: root._actionError = text }
    onExited: function(exitCode) {
      var stdout = String(actionStdout.text || root._actionOutput || "")
      var stderr = String(actionStderr.text || root._actionError || "")
      if (exitCode !== 0) {
        var command = actionProcess.command || []
        var isMixnetRpc = false
        for (var m = 0; m < command.length; m++) {
          if (command[m] === "set-mixnet") {
            isMixnetRpc = true
            break
          }
        }
        if (isMixnetRpc && root._pendingMixnetFallback !== null) {
          var fb = root._pendingMixnetFallback
          root._pendingMixnetFallback = null
          Qt.callLater(function() { root.runAction(fb) })
          return
        }
        root._pendingMixnetFallback = null
        root._desired = -1
        root.connecting = false
        var connectFailed = false
        for (var i = 0; i < command.length; i++) {
          if (command[i] === "connect") {
            connectFailed = true
            break
          }
        }
        if (connectFailed && root.blockMessage !== "") {
          root.lastError = root.blockMessage
        } else {
          root.lastError = root.elideStatus(stderr || stdout || "NymVPN command failed")
        }
        root.actionStatus = root.lastError
        actionStatusTimer.restart()
        // Do not drop queued actions here: a failed auto-sync must not
        // swallow a user toggle queued behind it. The queue drains below.
      } else {
        root._pendingMixnetFallback = null
        root.lastError = ""
        root.actionStatus = ""
      }
      if (root._actionQueue && root._actionQueue.length > 0) {
        var nextCmd = root._actionQueue.shift()
        Qt.callLater(function() { root.runAction(nextCmd) })
      } else {
        delayedRefresh.restart()
      }
    }
  }

  Process {
    id: diagnosticProcess
    running: false
    command: ["nym-vpnc", "diagnostic", "run"]
    stdout: StdioCollector { id: diagStdout; waitForEnd: true }
    stderr: StdioCollector { id: diagStderr; waitForEnd: true }
    onExited: function(exitCode) {
      root.diagnosing = false
      if (exitCode === 0) {
        root.diagnosticSummary = "Diagnostics passed: Gateway & endpoints reachable"
      } else {
        var err = String(diagStderr.text || diagStdout.text || "Diagnostic check failed").trim()
        root.diagnosticSummary = root.elideStatus(err)
      }
      root.actionStatus = root.diagnosticSummary
      actionStatusTimer.restart()
    }
  }

  Process {
    id: loginProcess
    running: false
    command: []
    stdinEnabled: true
    stdout: StdioCollector { id: loginStdout; waitForEnd: true; onStreamFinished: root._loginOutput = text }
    stderr: StdioCollector { id: loginStderr; waitForEnd: true; onStreamFinished: root._loginError = text }
    onStarted: {
      write(root._loginSecret + "\n")
      root._loginSecret = ""
    }
    onExited: function(exitCode) {
      root.loggingIn = false
      root._loginSecret = ""
      var stdout = String(loginStdout.text || root._loginOutput || "").trim()
      var parsed = null
      try {
        parsed = JSON.parse(stdout)
      } catch (e) {
        parsed = null
      }
      if (parsed && typeof parsed === "object" && parsed.ok === true) {
        root.lastError = ""
        root.actionStatus = "Account saved"
        actionStatusTimer.restart()
      } else {
        var message = "Could not save account"
        if (parsed && parsed.error) {
          message = String(parsed.error)
          var detail = parsed.detail ? String(parsed.detail).trim() : ""
          if (detail !== "") message += ": " + detail
        }
        root.lastError = root.elideStatus(message)
        root.actionStatus = root.lastError
        actionStatusTimer.restart()
      }
      root._loginOutput = ""
      root._loginError = ""
      delayedRefresh.restart()
    }
  }

  onRunningChanged: if (running && splitEnabled && (splitExclude.length > 0 || splitLegacyRules.length > 0 || splitUnmanagedExcluded.length > 0 || splitMigrationNeedsReset)) syncSplit()

  Timer {
    id: splitSyncTimer
    interval: 2000
    repeat: true
    running: root.splitEnabled && root.splitExclude.length > 0 && root.installed && root.daemon
    onTriggered: root.syncSplit()
  }

  Process {
    id: splitSyncProcess
    running: false
    command: []
    stdout: StdioCollector { id: splitSyncStdout; waitForEnd: true; onStreamFinished: root._splitSyncOutput = text }
    onExited: function() {
      var stdout = String(splitSyncStdout.text || root._splitSyncOutput || "")
      var wasClear = root._splitClearing
      var wasLegacy = root._splitReconcilingLegacy
      root._splitClearing = false
      root._splitReconcilingLegacy = false
      var parsed = Model.parseSplitSync(stdout)
      if (parsed.valid) {
        if (parsed.ok && parsed.supported === false) {
          root.splitSupported = false
          root.splitAttached = []
          root.splitUnmanagedExcluded = []
          root.splitMigrationNeedsReset = false
        } else {
          if (parsed.supported === true) root.splitSupported = true
          if (parsed.ok) {
            root.splitAttached = parsed.attached
            root.splitUnmanagedExcluded = parsed.unmanagedExcluded
            if (wasClear) {
              root.splitMigrationNeedsReset = false
              if (root.splitLegacyRules.length > 0) {
                var clearedRules = root.splitExclude.slice()
                root.splitLegacyRules = []
                root.splitLegacyRulesCleared(clearedRules)
              }
              if (root.splitEnabled && root.splitExclude.length > 0 && root._splitPending === null) {
                Qt.callLater(function() { root.syncSplit() })
              }
            } else if (wasLegacy) {
              if (parsed.unmanagedExcluded.length === 0) {
                var cleanedRules = root.splitExclude.slice()
                root.splitLegacyRules = []
                root.splitMigrationNeedsReset = false
                root.splitLegacyRulesCleared(cleanedRules)
              } else {
                root.splitMigrationNeedsReset = true
              }
            } else if (parsed.legacyStateDetected && parsed.unmanagedExcluded.length > 0) {
              root.splitMigrationNeedsReset = true
            } else if (parsed.unmanagedExcluded.length === 0 && root.splitLegacyRules.length === 0) {
              root.splitMigrationNeedsReset = false
            }
          } else if (parsed.unmanagedExcluded.length > 0) {
            root.splitUnmanagedExcluded = parsed.unmanagedExcluded
            if (wasLegacy || parsed.legacyStateDetected) root.splitMigrationNeedsReset = true
          }
        }
      }
      try {
        var rawObj = JSON.parse(stdout)
        if (rawObj && Array.isArray(rawObj.wrappers)) root.splitWrappers = Model.asProcessNames(rawObj.wrappers)
      } catch (e) {}
      if (root._splitPending !== null) {
        var nextPending = root._splitPending
        var wantClear = !root.splitEnabled || root._splitPendingClear
        root._splitPending = null
        root._splitPendingClear = false
        if (wantClear) Qt.callLater(function() { root.clearSplit() })
        else Qt.callLater(function() { root.syncSplit(nextPending) })
      }
    }
  }

  Process {
    id: splitListProcess
    running: false
    command: []
    stdout: StdioCollector { id: splitListStdout; waitForEnd: true; onStreamFinished: root._splitListOutput = text }
    onExited: function() {
      var stdout = String(splitListStdout.text || root._splitListOutput || "")
      root.runningProcesses = Model.parseRunningProcesses(stdout)
    }
  }

  Process {
    id: desktopAppsProcess
    running: false
    command: []
    stdout: StdioCollector { id: desktopAppsStdout; waitForEnd: true; onStreamFinished: root._desktopAppsOutput = text }
    onExited: function() {
      var stdout = String(desktopAppsStdout.text || root._desktopAppsOutput || "")
      var apps = Model.parseDesktopApps(stdout)
      if (apps.length > 0) root.desktopApps = apps
    }
  }

  Process {
    id: accountGetProcess
    running: false
    command: ["nym-vpnc", "account", "get"]
    stdout: StdioCollector { id: accountGetStdout; waitForEnd: true; onStreamFinished: root._accountGetOutput = text }
    onExited: function() {
      var text = String(accountGetStdout.text || root._accountGetOutput || "")
      var lines = text.split(/\r?\n/)
      for (var i = 0; i < lines.length; i++) {
        var line = lines[i].trim()
        var lower = line.toLowerCase()
        if (lower.indexOf("account identity:") === 0 || lower.indexOf("identity:") === 0) {
          var val = line.split(":").slice(1).join(":").trim()
          if (val !== "" && val.toLowerCase() !== "unset" && val.toLowerCase() !== "none") {
            root.accountIdDetail = val
            break
          }
        }
      }
      if (!deviceGetProcess.running) root.accountDetailsLoading = false
    }
  }

  Process {
    id: deviceGetProcess
    running: false
    command: ["nym-vpnc", "device", "get"]
    stdout: StdioCollector { id: deviceGetStdout; waitForEnd: true; onStreamFinished: root._deviceGetOutput = text }
    onExited: function() {
      var text = String(deviceGetStdout.text || root._deviceGetOutput || "")
      var lines = text.split(/\r?\n/)
      for (var i = 0; i < lines.length; i++) {
        var line = lines[i].trim()
        if (line.toLowerCase().indexOf("device identity:") === 0) {
          root.deviceIdDetail = line.split(":").slice(1).join(":").trim()
          break
        }
      }
      if (!accountGetProcess.running) root.accountDetailsLoading = false
    }
  }

  Process {
    id: splitGetProcess
    running: false
    command: []
    stdout: StdioCollector { id: splitGetStdout; waitForEnd: true; onStreamFinished: root._splitGetOutput = text }
    onExited: function() {
      var stdout = String(splitGetStdout.text || root._splitGetOutput || "").trim()
      var parsed = Model.parseSplitGet(stdout)
      root.splitSupported = parsed.supported
      if (parsed.ok && parsed.supported && !root._splitReconciled) {
        var daemonPids = parsed.excludedPids || []
        if (root.splitEnabled && (root.splitLegacyRules.length > 0 || daemonPids.length > 0 || !parsed.hasStateFile || parsed.legacyPending)) {
          root._splitReconciled = true
          Qt.callLater(function() { root.syncSplit() })
        } else if (!root.splitEnabled && (root.splitLegacyRules.length > 0 || daemonPids.length > 0 || parsed.legacyPending)) {
          root._splitReconciled = true
          var placeholders = []
          for (var i = 0; i < daemonPids.length; i++) {
            placeholders.push({ pid: daemonPids[i], name: "", exe: "" })
          }
          root.splitUnmanagedExcluded = placeholders
          root.splitMigrationNeedsReset = (root.splitLegacyRules.length > 0 || !parsed.hasStateFile || parsed.legacyPending)
        } else {
          root._splitReconciled = true
        }
      }
    }
  }

  Component.onCompleted: {
    _loadSplitSettings()
    _loadCustomAutoSettings()
  }

  onSettingsChanged: {
    _loadSplitSettings()
    _loadCustomAutoSettings()
    if (installed && daemon) refresh()
  }
}
