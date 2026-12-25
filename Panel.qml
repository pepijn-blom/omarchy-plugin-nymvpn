import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model

Panel {
  id: root
  moduleName: "pepijn-blom.nymvpn"
  ipcTarget: "pepijn-blom.nymvpn"
  manageIpc: false

  property string focusSection: "header"
  property int profileIndex: 0
  property int modeIndex: 0
  property bool cursorActive: false
  property bool pendingLoginFocus: false
  property int phraseIndex: 0
  readonly property var service: nym

  // 3-level slide-over navigation stack ("home" -> level 1 -> level 2)
  property var pageStack: ["home"]
  property string level1Page: ""
  property string level2Page: ""
  property string settingsTab: "general"
  readonly property string currentPage: pageStack.length > 0 ? pageStack[pageStack.length - 1] : "home"
  readonly property int stackDepth: Math.max(0, pageStack.length - 1)

  readonly property var activePhrases: [
    "Mixing packets",
    "Covering traffic",
    "Hopping gateways",
    "Sealing metadata",
    "Shuffling hops",
    "Guarding routes"
  ]
  readonly property string heroPhraseText: activePhrases[phraseIndex % activePhrases.length]
  readonly property color foreground: bar ? bar.foreground : Commons.Color.foreground
  readonly property color accent: Commons.Color.accent
  readonly property color urgent: bar ? bar.urgent : Commons.Color.urgent
  readonly property color warningColor: Commons.Color.warning
  readonly property color dim: Qt.darker(foreground, 1.55)
  readonly property bool hasUrgentAlert: nym.quotaWarn || nym.bandwidthExceeded || (!nym.accountSet && nym.installed)
  readonly property bool hasLocalCountryWarn: nym.installed && (nym.entryIsUserCountry || nym.exitIsUserCountry)
  readonly property bool hasConnectedLocalWarn: nym.active && hasLocalCountryWarn
  readonly property string localCountryWarningLine: {
    if (!hasLocalCountryWarn || nym.userCountry === "") return ""
    if (nym.entryIsUserCountry && nym.exitIsUserCountry) return "Entry & Exit match your country (" + nym.userCountry + ")"
    if (nym.entryIsUserCountry) return "Entry matches your country (" + nym.userCountry + ")"
    return "Exit matches your country (" + nym.userCountry + ")"
  }
  readonly property string fontFamily: bar ? bar.fontFamily : Style.font.family
  readonly property color iconColor: nym.active ? foreground : dim
  readonly property string toggleHint: {
    if (!nym.active && nym.blockReason === "noAccount") return nym.blockMessage
    return nym.active ? "Turn NymVPN off" : "Turn NymVPN on"
  }
  readonly property string heroMeta: {
    if (nym.active) return heroPhraseText
    if (nym.connecting) return "Connecting…"
    if (nym.blockReason === "noAccount") return nym.blockMessage
    if (nym.lastError !== "") return nym.lastError
    return "NymVPN is disconnected"
  }
  readonly property color barIconColor: nym.active ? barForeground : Qt.darker(barForeground, 1.55)
  readonly property bool headerHasCursor: cursorActive && focusSection === "header" && nym.installed
  readonly property var recentEntryCodes: Model.asCountryCodes(settings.recentEntryCountries)
  readonly property var recentExitCodes: Model.asCountryCodes(settings.recentExitCountries)
  readonly property string entrySelectorValue: Model.gatewaySelectorValue(nym.entryCountry, nym.entryAuto, nym.entryExcludeUser, nym.entryRandom, nym.entryAutoCustom)
  readonly property string exitSelectorValue: Model.gatewaySelectorValue(nym.exitCountry, nym.exitAuto, nym.exitExcludeUser, nym.exitRandom, nym.exitAutoCustom)
  readonly property var customAutoAvailableCountries: nym.exitCountries && nym.exitCountries.length > 0 ? nym.exitCountries : nym.entryCountries
  readonly property var customAutoEligibility: Model.countEligibility(customAutoAvailableCountries, nym.autoExcludedContinents, nym.autoExcludedCountries)
  readonly property var entryOptions: Model.locationOptions(nym.entryCountries, [nym.entryCountry].concat(recentEntryCodes), {
    kind: "entry",
    selectedValue: entrySelectorValue,
    connectedCountry: nym.connectedEntryCountry,
    configuredCountry: nym.entryCountry,
    running: nym.running,
    excludedContinents: nym.autoExcludedContinents,
    excludedCountries: nym.autoExcludedCountries
  })
  readonly property var exitOptions: Model.locationOptions(nym.exitCountries, [nym.exitCountry].concat(recentExitCodes), {
    kind: "exit",
    selectedValue: exitSelectorValue,
    connectedCountry: nym.connectedExitCountry,
    configuredCountry: nym.exitCountry,
    running: nym.running,
    excludedContinents: nym.autoExcludedContinents,
    excludedCountries: nym.autoExcludedCountries
  })
  readonly property string usageLine: {
    if (!nym.quotaKnown) return nym.accountSet ? "Fair-use data unavailable" : ""
    var text = Model.usageText(nym.usedGb, nym.limitGb, true)
    var reset = Model.resetLabel(nym.resetUtc)
    return reset !== "" ? text + " · " + reset : text
  }
  readonly property double quotaRatio: {
    if (!nym.quotaKnown || nym.limitGb <= 0) return 0
    return Math.max(0, Math.min(1, nym.usedGb / nym.limitGb))
  }
  readonly property bool pickerOpen: entryPicker.popupOpen || exitPicker.popupOpen
  readonly property var splitNames: nym.splitExclude
  readonly property bool splitVisible: nym.installed && nym.splitSupported

  readonly property bool subEditorActive: {
    if (stackDepth === 1 && level1Loader.item && level1Loader.item.editorActive === true) return true
    if (stackDepth >= 2 && level2Loader.item && level2Loader.item.editorActive === true) return true
    return false
  }

  readonly property int activePageDesiredHeight: {
    if (stackDepth === 0) return column.implicitHeight
    if (stackDepth === 1 && level1Loader.item && level1Loader.item.desiredHeight) {
      return Math.max(column.implicitHeight, level1Loader.item.desiredHeight)
    }
    if (stackDepth >= 2 && level2Loader.item && level2Loader.item.desiredHeight) {
      return Math.max(column.implicitHeight, level2Loader.item.desiredHeight)
    }
    return Math.max(column.implicitHeight, Style.space(600))
  }

  property real animatedContentHeight: activePageDesiredHeight
  Behavior on animatedContentHeight {
    NumberAnimation { duration: 180; easing.type: Easing.OutCubic }
  }

  function pushPage(name) {
    if (!name || name === currentPage) return
    if (stackDepth === 0) {
      level1Page = name
      pageStack = ["home", name]
    } else if (stackDepth === 1) {
      level2Page = name
      pageStack = [pageStack[0], pageStack[1], name]
    } else {
      level2Page = name
      pageStack = [pageStack[0], pageStack[1], name]
    }
    if (name === "split") {
      nym.listDesktopApps()
      nym.listRunning()
    } else if (name === "account") {
      nym.loadAccountDetails()
    }
    Qt.callLater(function() { keyCatcher.forceActiveFocus() })
  }

  function popPage() {
    if (pageStack.length <= 1) return
    var leaving = currentPage
    pageStack = pageStack.slice(0, pageStack.length - 1)
    if (leaving === "account") nym.clearAccountDetails()
    Qt.callLater(function() { keyCatcher.forceActiveFocus() })
  }

  function resetStack() {
    pageStack = ["home"]
    nym.clearAccountDetails()
  }

  function settingsSummaryText() {
    var parts = []
    if (nym.adBlock) parts.push("Ad-block")
    if (nym.customDns) parts.push("Custom DNS")
    if (nym.bridgeMode !== "off" || nym.frontingMode === "always") parts.push("Anti-censorship")
    if (nym.socks5Enabled) parts.push("Proxy")
    if (parts.length === 0) return "Configure"
    return parts.slice(0, 2).join(" · ")
  }

  function persistableEntry(overrides) {
    var entry = { id: root.moduleName }
    for (var prop in settings) {
      if (prop === "id") continue
      entry[prop] = settings[prop]
    }
    entry.splitExclude = Model.asSplitRules(settings ? settings.splitExclude : []).slice()
    entry.autoExcludedContinents = Model.asContinentIds(settings ? settings.autoExcludedContinents : []).slice()
    entry.autoExcludedCountries = Model.asCountryCodes(settings ? settings.autoExcludedCountries : []).slice()
    if (overrides) {
      for (var key in overrides) {
        if (key === "id") continue
        entry[key] = overrides[key]
      }
    }
    if (overrides && overrides.splitExclude !== undefined)
      entry.splitExclude = Model.asSplitRules(overrides.splitExclude).slice()
    if (overrides && overrides.autoExcludedContinents !== undefined)
      entry.autoExcludedContinents = Model.asContinentIds(overrides.autoExcludedContinents).slice()
    if (overrides && overrides.autoExcludedCountries !== undefined)
      entry.autoExcludedCountries = Model.asCountryCodes(overrides.autoExcludedCountries).slice()
    return entry
  }

  function persistSettings(overrides) {
    if (!overrides || typeof overrides !== "object") return
    for (var key in overrides) {
      if (settings) settings[key] = overrides[key]
      if (root.settings) root.settings[key] = overrides[key]
    }
    if (!root.bar || !root.bar.shell || typeof root.bar.shell.updateEntryInline !== "function") return
    root.bar.shell.updateEntryInline(root.moduleName, persistableEntry(overrides))
  }

  function persistExclusions(continents, countries) {
    var nextCont = Model.asContinentIds(continents)
    var nextCountries = Model.asCountryCodes(countries)
    nym.setCustomAutoExclusions(nextCont, nextCountries)
    persistSettings({
      autoExcludedContinents: nextCont,
      autoExcludedCountries: nextCountries
    })
  }

  function persistSetting(key, val) {
    if (settings) settings[key] = val
    if (root.settings) root.settings[key] = val
    if (!root.bar || !root.bar.shell || typeof root.bar.shell.updateEntryInline !== "function") return
    var extra = {}
    extra[key] = val
    root.bar.shell.updateEntryInline(root.moduleName, persistableEntry(extra))
  }

  function persistRecent(kind, code) {
    var name = Model.asCountryCodes([code])[0] || ""
    if (name === "") return
    if (!root.bar || !root.bar.shell || typeof root.bar.shell.updateEntryInline !== "function") return
    var key = kind === "exit" ? "recentExitCountries" : "recentEntryCountries"
    var current = kind === "exit" ? root.recentExitCodes : root.recentEntryCodes
    var next = [name]
    for (var i = 0; i < current.length && next.length < 5; i++) {
      var existing = current[i]
      if (existing !== name) next.push(existing)
    }
    var extra = {}
    extra[key] = next
    root.bar.shell.updateEntryInline(root.moduleName, persistableEntry(extra))
  }

  function chooseEntry(code) {
    var raw = String(code || "").trim().toLowerCase()
    if (raw === "auto-custom") {
      persistSettings({ defaultEntryCountry: "", entryAutoCustom: true })
      nym.setEntryCountry("auto-custom")
      return
    }
    if (raw === "auto" || raw === "auto-foreign" || raw === "random") {
      persistSettings({ defaultEntryCountry: "", entryAutoCustom: false })
      nym.setEntryCountry(raw)
      return
    }
    persistRecent("entry", code)
    persistSettings({ defaultEntryCountry: code, entryAutoCustom: false })
    nym.setEntryCountry(code)
  }

  function chooseExit(code) {
    var raw = String(code || "").trim().toLowerCase()
    if (raw === "auto-custom") {
      persistSettings({ defaultExitCountry: "", exitAutoCustom: true })
      nym.setExitCountry("auto-custom")
      return
    }
    if (raw === "auto" || raw === "auto-foreign" || raw === "random") {
      persistSettings({ defaultExitCountry: "", exitAutoCustom: false })
      nym.setExitCountry(raw)
      return
    }
    persistRecent("exit", code)
    persistSettings({ defaultExitCountry: code, exitAutoCustom: false })
    nym.setExitCountry(code)
  }

  function toggleSetting(key) {
    if (key === "adBlock") {
      var nextAd = !nym.adBlock
      nym.setAdBlock(nextAd)
      persistSetting("adBlock", nextAd)
    } else if (key === "ipv6") {
      var nextIpv6 = !nym.ipv6
      nym.setIpv6(nextIpv6)
      persistSetting("ipv6", nextIpv6)
    } else if (key === "lanAllow") {
      var nextLan = !nym.lanAllow
      nym.setLanAllow(nextLan)
      persistSetting("lanAllow", nextLan)
    } else if (key === "gatewayIndependence") {
      var nextIndep = !nym.gatewayIndependence
      nym.setGatewayIndependence(nextIndep)
      persistSetting("gatewayIndependence", nextIndep)
    } else if (key === "residentialExit") {
      var nextRes = !nym.residentialExit
      nym.setResidentialExit(nextRes)
      persistSetting("residentialExit", nextRes)
    } else if (key === "geoExclusion") {
      var nextGeo = !nym.geoExclusion
      nym.setGeoExclusion(nextGeo)
      persistSetting("geoExclusion", nextGeo)
    } else if (key === "sentry") {
      var nextSentry = !nym.sentry
      nym.setSentry(nextSentry)
      persistSetting("sentry", nextSentry)
    } else if (key === "networkStats") {
      var nextStats = !nym.networkStats
      nym.setNetworkStats(nextStats)
      persistSetting("networkStats", nextStats)
    } else if (key === "autoConnect") {
      var nextAc = !nym.autoConnect
      nym.setAutoConnect(nextAc)
      persistSetting("autoConnect", nextAc)
    }
  }

  function normalizeGeoInput(codes) {
    var raw = String(codes || "").trim().toUpperCase()
    var parts = raw.split(/[\s,]+/).filter(function(s) { return /^[A-Z]{2}$/.test(s) })
    var seen = {}
    var out = []
    for (var i = 0; i < parts.length; i++) {
      if (!seen[parts[i]]) {
        seen[parts[i]] = true
        out.push(parts[i])
      }
    }
    return out.join(" ")
  }

  function applyGeoCountries(codes) {
    var joined = normalizeGeoInput(codes)
    persistSetting("geoExclusionCountries", joined)
    nym.setGeoExclusionCountries(joined)
  }

  function appendGeoCountry(code, currentText) {
    var base = (currentText !== undefined && currentText !== null) ? currentText : nym.geoExclusionCountries
    var joined = normalizeGeoInput(String(base || "") + " " + String(code || ""))
    persistSetting("geoExclusionCountries", joined)
    nym.setGeoExclusionCountries(joined)
    return joined
  }

  function persistSplitExclude(names) {
    var next = Model.asSplitRules(names)
    if (settings) settings.splitExclude = next
    if (root.settings) root.settings.splitExclude = next
    nym.setSplitExclude(next)
    if (!root.bar || !root.bar.shell || typeof root.bar.shell.updateEntryInline !== "function") return
    root.bar.shell.updateEntryInline(root.moduleName, persistableEntry({ splitExclude: next }))
  }

  function addSplitName(name) {
    var rule = Model.asSplitRule(name)
    if (rule === "") return
    var next = Model.asSplitRules(root.splitNames.concat([rule]))
    persistSplitExclude(next)
    if (nym.splitEnabled) nym.syncSplit(next)
    nym.listRunning()
  }

  function removeSplitName(name) {
    var key = Model.asSplitRule(name)
    var next = []
    var current = root.splitNames
    for (var i = 0; i < current.length; i++) {
      if (current[i] !== key) next.push(current[i])
    }
    persistSplitExclude(next)
    if (nym.splitEnabled) nym.syncSplit(next)
  }

  function setSplitEnabledState(enabled) {
    var parsed = Model.parseIpcBool(enabled)
    var on = parsed !== null ? parsed : (enabled !== false)
    persistSetting("splitEnabled", on)
    nym.setSplitEnabled(on)
  }

  function ensureCursor() {
    if (profileIndex < 0) profileIndex = 0
    if (profileIndex > 3) profileIndex = 3
    if (modeIndex < 0) modeIndex = 0
    if (modeIndex > 1) modeIndex = 1
    if (focusSection === "account" && nym.accountSet) focusSection = "profile"
    if (focusSection === "splitNav" && !splitVisible) focusSection = "mixnetNav"
    if (focusSection !== "header" && !nym.installed) focusSection = "header"
  }

  function moveCursor(dx, dy) {
    cursorActive = true
    if ((currentPage === "split" || currentPage === "exclusions") && level1Loader.item) {
      if (dy !== 0) level1Loader.item.moveRow(dy)
      else if (dx !== 0) level1Loader.item.toggleCurrentRow(dx)
      return
    }
    if (stackDepth > 0) return

    ensureCursor()
    if (focusSection === "profile" && dx !== 0) {
      profileIndex = Math.max(0, Math.min(3, profileIndex + dx))
      return
    }
    if (focusSection === "mode" && dx !== 0) {
      modeIndex = Math.max(0, Math.min(1, modeIndex + dx))
      return
    }
    if ((focusSection === "exclusionsNav" || focusSection === "splitNav" || focusSection === "mixnetNav" || focusSection === "settingsNav") && dx > 0) {
      activateCursor()
      return
    }
    if (dy === 0) return

    var order = ["header"]
    if (nym.installed && !nym.accountSet) order.push("account")
    if (nym.installed) {
      order.push("profile", "mode", "entry", "exit", "exclusionsNav")
      if (splitVisible) order.push("splitNav")
      order.push("mixnetNav", "settingsNav")
    }
    var index = order.indexOf(focusSection)
    if (index < 0) index = 0
    index = Math.max(0, Math.min(order.length - 1, index + dy))
    focusSection = order[index]
  }

  function wipeMnemonic() {
    phraseField.text = ""
  }

  function submitMnemonic() {
    var phrase = phraseField.text
    wipeMnemonic()
    nym.setAccount(phrase)
  }

  function focusLogin() {
    cursorActive = true
    focusSection = "account"
    Qt.callLater(function() { phraseField.forceActiveFocus() })
  }

  function revealBlockedConnect() {
    nym.warnConnectBlocked()
    if (nym.blockReason === "noAccount") {
      if (!opened) {
        pendingLoginFocus = true
        open()
      } else {
        resetStack()
        focusLogin()
      }
      return
    }
    if (nym.blockReason === "noDaemon" && !opened) open()
  }

  function requestToggle() {
    if (nym.connecting) {
      nym.hardDisconnect()
      return true
    }
    if (nym.tunnelState === "Error") {
      return nym.connectVpn()
    }
    if (nym.active || nym.running) {
      nym.disconnectVpn()
      return true
    }
    if (nym.blockReason !== "") {
      revealBlockedConnect()
      return false
    }
    nym.connectVpn()
    return true
  }

  function activateCursor() {
    if ((currentPage === "split" || currentPage === "exclusions") && level1Loader.item) {
      level1Loader.item.toggleCurrentRow()
      return
    }
    if (stackDepth > 0) return

    ensureCursor()
    if (focusSection === "header") requestToggle()
    else if (focusSection === "profile") {
      var presets = ["fastest", "safest", "most-private", "random"]
      var chosen = presets[profileIndex] || "fastest"
      nym.setProfile(chosen)
      persistSettings({ profile: chosen, entryAutoCustom: false, exitAutoCustom: false })
    } else if (focusSection === "mode") {
      var nextTwoHop = modeIndex === 0
      nym.setTwoHop(nextTwoHop)
      persistSetting("twoHop", nextTwoHop)
    } else if (focusSection === "entry") entryPicker.open()
    else if (focusSection === "exit") exitPicker.open()
    else if (focusSection === "exclusionsNav") pushPage("exclusions")
    else if (focusSection === "splitNav") pushPage("split")
    else if (focusSection === "mixnetNav") pushPage("mixnet")
    else if (focusSection === "settingsNav") {
      settingsTab = "general"
      pushPage("settings")
    }
    else if (focusSection === "account") focusLogin()
  }

  function setHeaderCursor() {
    cursorActive = true
    focusSection = "header"
  }

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  onOpenedChanged: {
    if (opened) {
      resetStack()
      if (!pendingLoginFocus) cursorActive = false
      nym.refresh(true)
      nym.listRunning()
      if (nym.splitEnabled && (root.splitNames.length > 0 || nym.splitLegacyRules.length > 0 || nym.splitUnmanagedExcluded.length > 0 || nym.splitMigrationNeedsReset)) nym.syncSplit()
      if (pendingLoginFocus) {
        pendingLoginFocus = false
        Qt.callLater(function() { root.focusLogin() })
      } else {
        Qt.callLater(function() { keyCatcher.forceActiveFocus() })
      }
    } else {
      resetStack()
      pendingLoginFocus = false
      wipeMnemonic()
    }
  }

  Service {
    id: nym
    settings: root.settings
    onSplitLegacyRulesCleared: function(rules) { root.persistSplitExclude(rules) }
    onCustomAutoModeCleared: function(kind) {
      if (kind === "exit") root.persistSetting("exitAutoCustom", false)
      else root.persistSetting("entryAutoCustom", false)
    }
  }

  ShellIpc {
    target: root.ipcTarget
    function open(): void { root.open() }
    function close(): void { root.close() }
    function show(): void { root.open() }
    function hide(): void { root.close() }
    function toggle(): void { root.toggle() }
    function refresh(): string { nym.refresh(true); return "ok" }
    function connectVpn(): string {
      if (nym.blockReason !== "") {
        root.revealBlockedConnect()
        return nym.blockMessage
      }
      nym.connectVpn()
      return "ok"
    }
    function disconnectVpn(): string { nym.disconnectVpn(); return "ok" }
    function hardDisconnect(): string { nym.hardDisconnect(); return "ok" }
    function reset(): string { nym.hardReset(); return "ok" }
    function toggleVpn(): string {
      if (!root.requestToggle()) return nym.blockMessage
      return "ok"
    }
    function status(): string { return nym.statusText }
    function setIpv6(enabled: string): string {
      var on = Model.parseIpcBool(enabled)
      if (on === null) return "Invalid boolean"
      nym.setIpv6(on)
      root.persistSetting("ipv6", on)
      return "ok"
    }
    function setTwoHop(enabled: string): string {
      var on = Model.parseIpcBool(enabled)
      if (on === null) return "Invalid boolean"
      nym.setTwoHop(on)
      root.persistSetting("twoHop", on)
      return "ok"
    }
    function setAdBlock(enabled: string): string {
      var on = Model.parseIpcBool(enabled)
      if (on === null) return "Invalid boolean"
      nym.setAdBlock(on)
      root.persistSetting("adBlock", on)
      return "ok"
    }
    function setLanAllow(enabled: string): string {
      var on = Model.parseIpcBool(enabled)
      if (on === null) return "Invalid boolean"
      nym.setLanAllow(on)
      root.persistSetting("lanAllow", on)
      return "ok"
    }
    function setGatewayIndependence(enabled: string): string {
      var on = Model.parseIpcBool(enabled)
      if (on === null) return "Invalid boolean"
      nym.setGatewayIndependence(on)
      root.persistSetting("gatewayIndependence", on)
      return "ok"
    }
    function setCircumvention(enabled: string): string {
      var on = Model.parseIpcBool(enabled)
      if (on === null) return "Invalid boolean"
      nym.setCircumvention(on)
      root.persistSetting("circumvention", on)
      return "ok"
    }
    function setBridgeMode(mode: string): string {
      nym.setBridgeMode(mode)
      root.persistSetting("bridgeMode", nym.bridgeMode)
      return "ok"
    }
    function setTransportPreference(pref: string): string {
      nym.setTransportPreference(pref)
      root.persistSetting("transportPreference", nym.transportPreference)
      return "ok"
    }
    function setFrontingMode(mode: string): string {
      nym.setFrontingMode(mode)
      root.persistSetting("frontingMode", nym.frontingMode)
      return "ok"
    }
    function setResidentialExit(enabled: string): string {
      var on = Model.parseIpcBool(enabled)
      if (on === null) return "Invalid boolean"
      nym.setResidentialExit(on)
      root.persistSetting("residentialExit", on)
      return "ok"
    }
    function setCustomDns(enabled: string): string {
      var on = Model.parseIpcBool(enabled)
      if (on === null) return "Invalid boolean"
      nym.setCustomDns(on)
      root.persistSetting("customDns", on)
      return "ok"
    }
    function setProfile(name: string): string {
      nym.setProfile(name)
      root.persistSettings({ profile: name, entryAutoCustom: false, exitAutoCustom: false })
      return "ok"
    }
    function setGeoExclusion(enabled: string): string {
      var on = Model.parseIpcBool(enabled)
      if (on === null) return "Invalid boolean"
      nym.setGeoExclusion(on)
      root.persistSetting("geoExclusion", on)
      return "ok"
    }
    function setSentry(enabled: string): string {
      var on = Model.parseIpcBool(enabled)
      if (on === null) return "Invalid boolean"
      nym.setSentry(on)
      root.persistSetting("sentry", on)
      return "ok"
    }
    function setNetworkStats(enabled: string): string {
      var on = Model.parseIpcBool(enabled)
      if (on === null) return "Invalid boolean"
      nym.setNetworkStats(on)
      root.persistSetting("networkStats", on)
      return "ok"
    }
    function setSplitEnabled(enabled: string): string {
      var on = Model.parseIpcBool(enabled)
      if (on === null) return "Invalid boolean"
      root.setSplitEnabledState(on)
      return "ok"
    }
    function openSplitTunnel(): string {
      if (!root.opened) root.open()
      root.resetStack()
      root.pushPage("split")
      return "ok"
    }
    function openMixnetTuning(): string {
      if (!root.opened) root.open()
      root.resetStack()
      root.pushPage("mixnet")
      return "ok"
    }
    function openSettings(): string {
      if (!root.opened) root.open()
      root.settingsTab = "general"
      root.resetStack()
      root.pushPage("settings")
      return "ok"
    }
    function openSettingsTab(tab: string): string {
      var t = String(tab || "general").trim().toLowerCase()
      if (t !== "general" && t !== "network" && t !== "proxy" && t !== "telemetry") {
        return "Invalid tab (expected general, network, proxy, or telemetry)"
      }
      if (!root.opened) root.open()
      root.settingsTab = t
      root.resetStack()
      root.pushPage("settings")
      return "ok"
    }
    function openAntiCensorship(): string {
      if (!root.opened) root.open()
      root.settingsTab = "network"
      root.resetStack()
      root.pushPage("settings")
      root.pushPage("anticensorship")
      return "ok"
    }
    function openDns(): string {
      if (!root.opened) root.open()
      root.settingsTab = "network"
      root.resetStack()
      root.pushPage("settings")
      root.pushPage("dns")
      return "ok"
    }
    function openProxy(): string {
      if (!root.opened) root.open()
      root.settingsTab = "proxy"
      root.resetStack()
      root.pushPage("settings")
      return "ok"
    }
    function openAccount(): string {
      if (!root.opened) root.open()
      root.resetStack()
      root.pushPage("account")
      return "ok"
    }
    function openAutoExclusions(): string {
      if (!root.opened) root.open()
      root.resetStack()
      root.pushPage("exclusions")
      return "ok"
    }
    function rerollCustomAuto(): string {
      return nym.rerollCustomAuto() ? "ok" : "No custom auto hop active"
    }
    function goBack(): string {
      root.popPage()
      return "ok"
    }
    function runDiagnostics(): string {
      nym.runDiagnostics()
      return "ok"
    }
    function setEntryCountry(code: string): string {
      root.chooseEntry(code)
      return "ok"
    }
    function setExitCountry(code: string): string {
      root.chooseExit(code)
      return "ok"
    }
  }

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    tooltipText: {
      if (!nym.installed) return "NymVPN: Not installed"
      if (!nym.daemon) return "NymVPN: Daemon unavailable"
      if (nym.active) {
        var mode = nym.twoHop ? "Fast (2-hop)" : "Mixnet"
        var eCode = nym.connectedEntryCountry || nym.entryCountry || (nym.entryRandom ? "Random" : "Auto")
        var xCode = nym.connectedExitCountry || nym.exitCountry || (nym.exitRandom ? "Random" : "Auto")
        var tip = "NymVPN: Connected (" + mode + ", " + eCode + " → " + xCode + ")"
        if (root.localCountryWarningLine !== "") tip += " · Warning: " + root.localCountryWarningLine
        return tip
      }
      if (nym.connecting) return "NymVPN: Connecting…"
      return "NymVPN: Disconnected (Right-click to connect)"
    }
    iconComponent: Component {
      Item {
        NymVpnIcon {
          anchors.centerIn: parent
          iconSize: parent.width > 1 ? Math.min(parent.width, parent.height) : Style.bar.iconCanvas
          color: root.barIconColor
          badgeColor: root.hasUrgentAlert ? root.urgent : root.warningColor
          crossed: !nym.active && !nym.connecting
          warning: root.hasUrgentAlert || root.hasConnectedLocalWarn
          active: nym.active
          connecting: nym.connecting
          mixnet: !nym.twoHop
        }
      }
    }
    onPressed: function(buttonCode) {
      if (buttonCode === Qt.RightButton) root.requestToggle()
      else if (buttonCode === Qt.MiddleButton) nym.refresh(true)
      else root.toggle()
    }
  }

  KeyboardPanel {
    id: panel
    anchorItem: button
    owner: root
    bar: root.bar
    open: root.opened
    focusTarget: keyCatcher
    contentWidth: panel.fittedContentWidth(Style.space(396))
    contentHeight: panel.fittedContentHeight(root.animatedContentHeight, Style.space(720))

    PanelKeyCatcher {
      id: keyCatcher
      anchors.fill: parent
      blocked: root.pickerOpen || phraseField.activeFocus || root.subEditorActive
      onMoveRequested: function(dx, dy) {
        if (!root.cursorActive) { root.cursorActive = true; return }
        root.moveCursor(dx, dy)
      }
      onActivateRequested: if (root.cursorActive) root.activateCursor()
      onCloseRequested: {
        if (root.stackDepth > 0) root.popPage()
        else root.close()
      }
      onTabRequested: function(direction) { root.switchPanel(direction) }
      onTextKey: function(t) {
        if (t === "/" && (root.currentPage === "split" || root.currentPage === "exclusions") && level1Loader.item) {
          level1Loader.item.focusSearch()
        } else if (t === "t" || t === "T") {
          root.requestToggle()
        } else if (t === "r" || t === "R") {
          nym.refresh()
        } else if (t === "x" || t === "X" || t === "d" || t === "D") {
          nym.hardDisconnect()
        }
      }
      Keys.onPressed: function(event) {
        if (!keyCatcher.blocked && root.stackDepth > 0 && event.key === Qt.Key_Backspace) {
          root.popPage()
          event.accepted = true
        }
      }

      Item {
        id: slideViewport
        anchors.fill: parent
        clip: true

        // Layer 0: Home screen
        Item {
          id: homeLayer
          width: slideViewport.width
          height: slideViewport.height
          x: root.stackDepth === 0 ? 0 : -width * 0.22
          opacity: root.stackDepth === 0 ? 1.0 : 0.0
          enabled: root.stackDepth === 0
          visible: opacity > 0.01

          Behavior on x { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
          Behavior on opacity { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

          Flickable {
            id: panelFlick
            anchors.fill: parent
            contentWidth: width
            contentHeight: column.implicitHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            flickableDirection: Flickable.VerticalFlick
            interactive: contentHeight > height
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            Column {
              id: column
              width: panelFlick.width
              spacing: Style.space(10)

              Item {
                id: header
                width: parent.width
                implicitHeight: hero.implicitHeight
                readonly property bool ringVisible: root.headerHasCursor
                function focusHero() { root.setHeaderCursor() }

                PanelHero {
                  id: hero
                  width: parent.width
                  title: "NymVPN"
                  meta: root.heroMeta
                  detail: nym.installed ? (nym.twoHop ? "Fast · 2-hop WireGuard" : "Mixnet · 5-hop") : ""
                  foreground: root.foreground
                  fontFamily: root.fontFamily
                  iconOpacity: nym.active ? 1.0 : 0.5
                  iconComponent: Component {
                    NymVpnIcon {
                      iconSize: Style.font.display
                      color: root.iconColor
                      badgeColor: root.hasUrgentAlert ? root.urgent : root.warningColor
                      crossed: !nym.active && !nym.connecting
                      warning: root.hasUrgentAlert || root.hasConnectedLocalWarn
                      active: nym.active
                      connecting: nym.connecting
                      mixnet: !nym.twoHop
                    }
                  }
                  trailingControl: Component {
                    Row {
                      spacing: Style.space(6)

                      PanelActionButton {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: nym.installed
                        iconText: "󰑐"
                        tooltipText: "Refresh status (r)"
                        foreground: nym.refreshing ? root.accent : root.dim
                        hoverColor: root.foreground
                        fontFamily: hero.fontFamily
                        enabled: !nym.refreshing
                        opacity: nym.refreshing ? 0.55 : 1.0
                        onClicked: nym.refresh(true)
                      }

                      ToggleSwitch {
                        id: powerSwitch
                        anchors.verticalCenter: parent.verticalCenter
                        visible: nym.installed
                        checked: nym.active
                        busy: nym.busy
                        hasCursor: header.ringVisible
                        foreground: hero.foreground
                        onHovered: function(on) { if (on) header.focusHero() }
                        onToggled: root.requestToggle()

                        PanelToolTip {
                          visible: powerSwitch.containsMouse
                          text: root.toggleHint
                          fontFamily: hero.fontFamily
                        }
                      }
                    }
                  }
                }
              }

              Text {
                textFormat: Text.PlainText
                visible: nym.actionStatus !== "" || nym.lastError !== ""
                width: parent.width
                text: nym.actionStatus !== "" ? nym.actionStatus : nym.lastError
                color: (nym.lastError !== "" && nym.actionStatus === "") || nym.actionStatus === nym.blockMessage ? root.urgent : root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                wrapMode: Text.WordWrap
              }

              Row {
                visible: nym.installed && (nym.connecting || nym.tunnelState === "Error" || (nym.lastError !== "" && nym.lastError !== nym.blockMessage))
                width: parent.width
                spacing: Style.space(8)

                Button {
                  text: "Force Disconnect"
                  iconText: "󰅖"
                  foreground: root.urgent
                  fontFamily: root.fontFamily
                  fontSize: Style.font.bodySmall
                  bordered: true
                  onClicked: nym.hardDisconnect()
                }

                Button {
                  text: nym.diagnosing ? "Testing…" : "Diagnostics"
                  iconText: "󰞏"
                  foreground: root.foreground
                  fontFamily: root.fontFamily
                  fontSize: Style.font.bodySmall
                  bordered: true
                  enabled: !nym.diagnosing
                  onClicked: nym.runDiagnostics()
                }
              }

              CursorSurface {
                visible: !nym.installed
                width: parent.width
                implicitHeight: missingText.implicitHeight + Style.spacing.rowPaddingX
                foreground: root.foreground

                Text {
                  id: missingText
                  anchors.left: parent.left
                  anchors.right: parent.right
                  anchors.verticalCenter: parent.verticalCenter
                  anchors.margins: Style.space(12)
                  textFormat: Text.PlainText
                  text: "nym-vpnc is not installed or not on PATH. Install NymVPN, then keep nym-vpnd running."
                  color: root.dim
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.body
                  wrapMode: Text.WordWrap
                }
              }

              // Sign-in prompt when logged out
              Column {
                visible: nym.installed && !nym.accountSet
                width: parent.width
                spacing: Style.space(8)

                CursorSurface {
                  width: parent.width
                  implicitHeight: accountTitle.implicitHeight + Style.spacing.rowPaddingX
                  hasCursor: root.cursorActive && root.focusSection === "account" && !phraseField.activeFocus
                  foreground: root.foreground

                  MouseArea {
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onEntered: {
                      root.cursorActive = true
                      root.focusSection = "account"
                    }
                    onClicked: root.focusLogin()
                  }

                  RowLayout {
                    id: accountTitle
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: Style.space(10)
                    anchors.rightMargin: Style.space(10)
                    spacing: Style.space(8)

                    Text {
                      text: "󰌆"
                      color: root.foreground
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.heading
                      Layout.alignment: Qt.AlignVCenter
                    }

                    ColumnLayout {
                      Layout.fillWidth: true
                      spacing: Style.space(1)

                      Text {
                        Layout.fillWidth: true
                        textFormat: Text.PlainText
                        text: "No NymVPN account on this device"
                        color: root.foreground
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.body
                        elide: Text.ElideRight
                      }

                      Text {
                        Layout.fillWidth: true
                        textFormat: Text.PlainText
                        text: "Paste your recovery phrase to sign in"
                        color: root.dim
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.caption
                        wrapMode: Text.WordWrap
                      }
                    }
                  }
                }

                TextField {
                  id: phraseField
                  width: parent.width
                  password: true
                  passwordMaskDelay: 0
                  placeholderText: "Recovery phrase"
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.body
                  foreground: root.foreground
                  hasCursor: root.cursorActive && root.focusSection === "account"
                  enabled: !nym.loggingIn
                  inputMethodHints: Qt.ImhHiddenText | Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                  onHoveredChanged: if (hovered) {
                    root.cursorActive = true
                    root.focusSection = "account"
                  }
                  onAccepted: root.submitMnemonic()
                  Keys.onEscapePressed: {
                    root.wipeMnemonic()
                    keyCatcher.forceActiveFocus()
                  }
                  onVisibleChanged: if (!visible) root.wipeMnemonic()
                }

                Row {
                  width: parent.width
                  spacing: Style.space(8)

                  Button {
                    text: "Sign in"
                    iconText: "󰌆"
                    foreground: root.foreground
                    fontFamily: root.fontFamily
                    fontSize: Style.font.bodySmall
                    bordered: true
                    enabled: !nym.loggingIn && Model.isMnemonicShape(phraseField.text)
                    onClicked: root.submitMnemonic()
                  }

                  Button {
                    text: "Create account"
                    foreground: root.foreground
                    fontFamily: root.fontFamily
                    fontSize: Style.font.bodySmall
                    bordered: true
                    enabled: !nym.loggingIn
                    onClicked: nym.openAccount()
                  }
                }
              }

              MixWave {
                visible: nym.installed
                width: parent.width
                foreground: root.foreground
                active: nym.active
                connecting: nym.connecting
                mixnet: !nym.twoHop
                playing: root.opened && root.stackDepth === 0
              }

              // Status & Allowance card (no right-edge clipping; allowance clicks through to Your Account)
              BorderSurface {
                visible: nym.installed
                width: parent.width
                implicitHeight: summaryCardCol.implicitHeight + Style.space(20)
                radius: Style.cornerRadius
                color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)
                borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

                Column {
                  id: summaryCardCol
                  anchors.left: parent.left
                  anchors.right: parent.right
                  anchors.top: parent.top
                  anchors.margins: Style.space(10)
                  spacing: Style.space(8)

                  // Route row with full daemon endpoint tooltip
                  Item {
                    width: parent.width
                    implicitHeight: routeRow.implicitHeight

                    RowLayout {
                      id: routeRow
                      width: parent.width
                      spacing: Style.space(8)

                      Text {
                        textFormat: Text.PlainText
                        text: "Route"
                        color: root.dim
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.bodySmall
                      }

                      Text {
                        visible: !nym.running
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignRight
                        textFormat: Text.PlainText
                        text: Model.formatConnectedRoute({
                          running: nym.running,
                          connecting: nym.connecting,
                          twoHop: nym.twoHop,
                          entryCountry: nym.entryCountry,
                          exitCountry: nym.exitCountry,
                          connectedEntryCountry: nym.connectedEntryCountry,
                          connectedExitCountry: nym.connectedExitCountry,
                          entryRandom: nym.entryRandom,
                          exitRandom: nym.exitRandom,
                          statusText: nym.statusText
                        })
                        color: root.foreground
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.bodySmall
                        elide: Text.ElideRight
                      }

                      Row {
                        visible: nym.running
                        Layout.fillWidth: true
                        layoutDirection: Qt.LeftToRight
                        spacing: 0

                        Item {
                          width: Math.max(0, parent.width - routeSegments.implicitWidth)
                          height: 1
                        }

                        Row {
                          id: routeSegments
                          spacing: 0

                          Text {
                            textFormat: Text.PlainText
                            text: (nym.twoHop ? "Fast" : "Mixnet") + " · "
                            color: root.accent
                            font.family: root.fontFamily
                            font.pixelSize: Style.font.bodySmall
                            font.bold: true
                          }

                          Text {
                            textFormat: Text.PlainText
                            text: nym.connectedEntryCountry || nym.entryCountry || (nym.entryRandom ? "Random" : "Auto")
                            color: nym.entryIsUserCountry ? root.warningColor : root.accent
                            font.family: root.fontFamily
                            font.pixelSize: Style.font.bodySmall
                            font.bold: true
                          }

                          Text {
                            textFormat: Text.PlainText
                            text: " → "
                            color: root.accent
                            font.family: root.fontFamily
                            font.pixelSize: Style.font.bodySmall
                            font.bold: true
                          }

                          Text {
                            textFormat: Text.PlainText
                            text: nym.connectedExitCountry || nym.exitCountry || (nym.exitRandom ? "Random" : "Auto")
                            color: nym.exitIsUserCountry ? root.warningColor : root.accent
                            font.family: root.fontFamily
                            font.pixelSize: Style.font.bodySmall
                            font.bold: true
                          }
                        }
                      }
                    }

                    MouseArea {
                      id: routeHover
                      anchors.fill: parent
                      hoverEnabled: true
                      acceptedButtons: Qt.NoButton
                    }

                    PanelToolTip {
                      visible: routeHover.containsMouse && (nym.statusText !== "" || root.localCountryWarningLine !== "")
                      text: root.localCountryWarningLine !== ""
                        ? (nym.statusText !== "" ? (nym.statusText + "\nWarning: " + root.localCountryWarningLine) : ("Warning: " + root.localCountryWarningLine))
                        : nym.statusText
                      fontFamily: root.fontFamily
                    }
                  }

                  Rectangle {
                    visible: nym.accountSet
                    width: parent.width
                    height: 1
                    color: root.foreground
                    opacity: 0.1
                  }

                  // Allowance strip (links to Your account)
                  Item {
                    visible: nym.accountSet
                    width: parent.width
                    implicitHeight: allowanceCol.implicitHeight

                    MouseArea {
                      id: allowanceMouse
                      anchors.fill: parent
                      hoverEnabled: true
                      cursorShape: Qt.PointingHandCursor
                      onClicked: root.pushPage("account")
                    }

                    Column {
                      id: allowanceCol
                      width: parent.width
                      spacing: Style.space(5)

                      RowLayout {
                        width: parent.width
                        spacing: Style.space(6)

                        Text {
                          textFormat: Text.PlainText
                          text: "Data"
                          color: root.dim
                          font.family: root.fontFamily
                          font.pixelSize: Style.font.bodySmall
                        }

                        Text {
                          Layout.fillWidth: true
                          horizontalAlignment: Text.AlignRight
                          textFormat: Text.PlainText
                          text: root.usageLine !== "" ? root.usageLine : "Checking…"
                          color: (nym.quotaWarn || nym.bandwidthExceeded) ? root.urgent : root.foreground
                          font.family: root.fontFamily
                          font.pixelSize: Style.font.bodySmall
                          elide: Text.ElideRight
                        }

                        Text {
                          textFormat: Text.PlainText
                          text: "󰅂"
                          color: allowanceMouse.containsMouse ? root.accent : root.dim
                          font.family: root.fontFamily
                          font.pixelSize: Style.font.caption
                        }
                      }

                      Rectangle {
                        width: parent.width
                        height: Style.space(3)
                        radius: height / 2
                        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.14)

                        Rectangle {
                          width: root.quotaRatio > 0 ? Math.max(Style.space(4), parent.width * root.quotaRatio) : 0
                          height: parent.height
                          radius: height / 2
                          color: (nym.quotaWarn || nym.bandwidthExceeded) ? root.urgent : root.accent
                        }
                      }
                    }
                  }
                }
              }

              // Profile + Folded Inline Mode Toggle
              Column {
                visible: nym.installed
                width: parent.width
                spacing: Style.space(8)

                RowLayout {
                  width: parent.width
                  spacing: Style.space(6)

                  PanelSectionHeader {
                    text: "PROFILE"
                    foreground: root.foreground
                    fontFamily: root.fontFamily
                  }

                  Rectangle {
                    id: customPill
                    visible: nym.profile === "custom"
                    implicitWidth: customText.implicitWidth + Style.space(10)
                    implicitHeight: Style.space(18)
                    radius: Style.cornerRadius > 0 ? Math.min(height / 2, Style.space(9)) : 0
                    color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.16)
                    border.width: 1
                    border.color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.6)

                    Text {
                      id: customText
                      anchors.centerIn: parent
                      textFormat: Text.PlainText
                      text: "Custom"
                      color: root.accent
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                      font.bold: true
                    }

                    MouseArea {
                      id: customTipMouse
                      anchors.fill: parent
                      hoverEnabled: true
                      acceptedButtons: Qt.NoButton
                    }

                    PanelToolTip {
                      visible: customTipMouse.containsMouse
                      text: "Settings diverge from presets. Pick a preset below to reset."
                      fontFamily: root.fontFamily
                    }
                  }

                  Item { Layout.fillWidth: true }

                  // Compact inline Mode toggle: [ Fast | Mixnet ]
                  Rectangle {
                    id: inlineModePill
                    implicitWidth: modeRow.implicitWidth + Style.space(4)
                    implicitHeight: Style.space(24)
                    radius: Style.cornerRadius > 0 ? Math.min(height / 2, Style.space(12)) : 0
                    color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.07)
                    border.width: 1
                    border.color: (root.cursorActive && root.focusSection === "mode")
                      ? root.accent
                      : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.18)

                    Row {
                      id: modeRow
                      anchors.centerIn: parent
                      spacing: Style.space(2)

                      Rectangle {
                        readonly property bool selected: nym.twoHop
                        readonly property bool cursorHit: root.cursorActive && root.focusSection === "mode" && root.modeIndex === 0
                        width: fastLbl.implicitWidth + Style.space(12)
                        height: Style.space(20)
                        radius: inlineModePill.radius > 0 ? Math.max(2, inlineModePill.radius - 2) : 0
                        color: selected
                          ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
                          : (cursorHit ? Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.12) : "transparent")
                        border.width: (selected || cursorHit) ? 1 : 0
                        border.color: cursorHit ? root.foreground : Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.65)

                        Text {
                          id: fastLbl
                          anchors.centerIn: parent
                          textFormat: Text.PlainText
                          text: "󱐋 Fast"
                          color: parent.selected ? root.foreground : root.dim
                          font.family: root.fontFamily
                          font.pixelSize: Style.font.caption
                          font.bold: parent.selected
                        }

                        MouseArea {
                          anchors.fill: parent
                          hoverEnabled: true
                          cursorShape: Qt.PointingHandCursor
                          onEntered: {
                            root.cursorActive = true
                            root.focusSection = "mode"
                            root.modeIndex = 0
                          }
                          onClicked: {
                            root.modeIndex = 0
                            nym.setTwoHop(true)
                            root.persistSetting("twoHop", true)
                          }
                        }
                      }

                      Rectangle {
                        readonly property bool selected: !nym.twoHop
                        readonly property bool cursorHit: root.cursorActive && root.focusSection === "mode" && root.modeIndex === 1
                        width: mixLbl.implicitWidth + Style.space(12)
                        height: Style.space(20)
                        radius: inlineModePill.radius > 0 ? Math.max(2, inlineModePill.radius - 2) : 0
                        color: selected
                          ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
                          : (cursorHit ? Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.12) : "transparent")
                        border.width: (selected || cursorHit) ? 1 : 0
                        border.color: cursorHit ? root.foreground : Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.65)

                        Text {
                          id: mixLbl
                          anchors.centerIn: parent
                          textFormat: Text.PlainText
                          text: "󰺵 Mixnet"
                          color: parent.selected ? root.foreground : root.dim
                          font.family: root.fontFamily
                          font.pixelSize: Style.font.caption
                          font.bold: parent.selected
                        }

                        MouseArea {
                          anchors.fill: parent
                          hoverEnabled: true
                          cursorShape: Qt.PointingHandCursor
                          onEntered: {
                            root.cursorActive = true
                            root.focusSection = "mode"
                            root.modeIndex = 1
                          }
                          onClicked: {
                            root.modeIndex = 1
                            nym.setTwoHop(false)
                            root.persistSetting("twoHop", false)
                          }
                        }
                      }
                    }
                  }
                }

                ButtonGroup {
                  id: profileGroup
                  width: parent.width
                  foreground: root.foreground
                  fontFamily: root.fontFamily
                  focusable: false
                  cursorIndex: root.cursorActive && root.focusSection === "profile" ? root.profileIndex : -1
                  value: nym.profile === "custom" ? "" : nym.profile
                  options: [
                    { value: "fastest", label: "Fastest", tooltip: "Closest servers, 2-hop WireGuard" },
                    { value: "safest", label: "Safest", tooltip: "2-hop cross-jurisdiction with domain fronting" },
                    { value: "most-private", label: "Private", tooltip: "5-hop mixnet routing with cover traffic" },
                    { value: "random", label: "Random", tooltip: "Randomized 2-hop entry & exit" }
                  ]
                  onHovered: function(index, isHovered) {
                    if (isHovered) {
                      root.cursorActive = true
                      root.focusSection = "profile"
                      root.profileIndex = index
                    }
                  }
                  onChanged: function(value) {
                    if (value === "") return
                    nym.setProfile(value)
                    root.persistSettings({ profile: value, entryAutoCustom: false, exitAutoCustom: false })
                  }
                }
              }

              PanelSeparator {
                visible: nym.installed
                foreground: root.foreground
              }

              // Locations
              Column {
                visible: nym.installed
                width: parent.width
                spacing: Style.space(8)

                PanelSectionHeader {
                  text: "LOCATIONS"
                  foreground: root.foreground
                  fontFamily: root.fontFamily
                }

                SearchableDropdown {
                  id: entryPicker
                  width: parent.width
                  label: "Entry"
                  placeholderText: "Search entry countries"
                  emptyText: "No entry countries"
                  fontFamily: root.fontFamily
                  foreground: (nym.entryIsUserCountry && !entryPicker.popupOpen) ? root.warningColor : root.foreground
                  accent: nym.entryIsUserCountry ? root.warningColor : root.accent
                  hasCursor: root.cursorActive && root.focusSection === "entry"
                  options: root.entryOptions
                  value: root.entrySelectorValue
                  onHovered: function(on) {
                    if (on) {
                      root.cursorActive = true
                      root.focusSection = "entry"
                    }
                  }
                  onChanged: function(value) { root.chooseEntry(value) }
                }

                Text {
                  visible: nym.entryIsUserCountry && nym.userCountry !== ""
                  width: parent.width
                  textFormat: Text.PlainText
                  text: "󰀪 Entry is in your country (" + nym.userCountry + ")"
                  color: root.warningColor
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.caption
                  elide: Text.ElideRight
                }

                SearchableDropdown {
                  id: exitPicker
                  width: parent.width
                  label: "Exit"
                  placeholderText: "Search exit countries"
                  emptyText: "No exit countries"
                  fontFamily: root.fontFamily
                  foreground: (nym.exitIsUserCountry && !exitPicker.popupOpen) ? root.warningColor : root.foreground
                  accent: nym.exitIsUserCountry ? root.warningColor : root.accent
                  hasCursor: root.cursorActive && root.focusSection === "exit"
                  options: root.exitOptions
                  value: root.exitSelectorValue
                  onHovered: function(on) {
                    if (on) {
                      root.cursorActive = true
                      root.focusSection = "exit"
                    }
                  }
                  onChanged: function(value) { root.chooseExit(value) }
                }

                Text {
                  visible: nym.exitIsUserCountry && nym.userCountry !== ""
                  width: parent.width
                  textFormat: Text.PlainText
                  text: "󰀪 Exit is in your country (" + nym.userCountry + ")"
                  color: root.warningColor
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.caption
                  elide: Text.ElideRight
                }

                // Inline quick-control strip when Auto · Custom exclusions is active
                RowLayout {
                  visible: nym.entryAutoCustom || nym.exitAutoCustom
                  width: parent.width
                  spacing: Style.space(6)

                  Text {
                    Layout.fillWidth: true
                    textFormat: Text.PlainText
                    text: {
                      var elig = root.customAutoEligibility
                      if (elig.total > 0 && elig.eligible === 0) return "0 eligible countries — edit exclusions"
                      var summary = Model.exclusionSummaryText(nym.autoExcludedContinents, nym.autoExcludedCountries, root.customAutoAvailableCountries)
                      return summary === "None" ? "Custom auto: no exclusions set" : ("Custom auto: " + summary)
                    }
                    color: (root.customAutoEligibility.total > 0 && root.customAutoEligibility.eligible === 0) ? root.urgent : root.dim
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.caption
                    elide: Text.ElideRight
                  }

                  Button {
                    visible: root.customAutoEligibility.eligible > 0
                    text: "Re-roll"
                    iconText: "󰑐"
                    fontFamily: root.fontFamily
                    fontSize: Style.font.caption
                    foreground: root.foreground
                    bordered: true
                    onClicked: nym.rerollCustomAuto()
                  }

                  Button {
                    text: "Edit"
                    fontFamily: root.fontFamily
                    fontSize: Style.font.caption
                    foreground: root.accent
                    bordered: true
                    onClicked: root.pushPage("exclusions")
                  }
                }
              }

              PanelSeparator {
                visible: nym.installed
                foreground: root.foreground
              }

              // Configure drill-down rows (no toggle on Split tunneling on Screen 1)
              Column {
                visible: nym.installed
                width: parent.width
                spacing: Style.space(6)

                MenuNavRow {
                  width: parent.width
                  iconText: "󰖟"
                  title: "Auto exclusions"
                  valueText: Model.exclusionSummaryText(nym.autoExcludedContinents, nym.autoExcludedCountries, root.customAutoAvailableCountries)
                  valueAccent: (nym.autoExcludedContinents.length > 0 || nym.autoExcludedCountries.length > 0) && root.customAutoEligibility.eligible > 0
                  valueUrgent: root.customAutoEligibility.total > 0 && root.customAutoEligibility.eligible === 0
                  hasCursor: root.cursorActive && root.focusSection === "exclusionsNav"
                  foreground: root.foreground
                  accent: root.accent
                  urgent: root.urgent
                  fontFamily: root.fontFamily
                  onHovered: function(on) {
                    if (on) {
                      root.cursorActive = true
                      root.focusSection = "exclusionsNav"
                    }
                  }
                  onClicked: root.pushPage("exclusions")
                }

                MenuNavRow {
                  visible: root.splitVisible
                  width: parent.width
                  iconText: "󰒍"
                  title: "Split tunneling"
                  valueText: Model.splitSummaryText(nym.splitEnabled, root.splitNames, nym.splitAttached, nym.splitUnmanagedExcluded.length, nym.splitMigrationNeedsReset)
                  valueAccent: nym.splitEnabled && (root.splitNames.length > 0 || nym.splitMigrationNeedsReset || nym.splitUnmanagedExcluded.length > 0)
                  hasCursor: root.cursorActive && root.focusSection === "splitNav"
                  foreground: root.foreground
                  accent: root.accent
                  urgent: root.urgent
                  fontFamily: root.fontFamily
                  onHovered: function(on) {
                    if (on) {
                      root.cursorActive = true
                      root.focusSection = "splitNav"
                    }
                  }
                  onClicked: root.pushPage("split")
                }

                MenuNavRow {
                  width: parent.width
                  iconText: "󰺵"
                  title: "Mixnet tuning"
                  valueText: Model.mixnetSummaryText({
                    averagePacketDelay: nym.mixnetAveragePacketDelay,
                    messageSendingDelay: nym.mixnetMessageSendingDelay,
                    disablePoissonRate: nym.mixnetDisablePoissonRate
                  })
                  valueAccent: !nym.twoHop
                  hasCursor: root.cursorActive && root.focusSection === "mixnetNav"
                  foreground: root.foreground
                  accent: root.accent
                  urgent: root.urgent
                  fontFamily: root.fontFamily
                  onHovered: function(on) {
                    if (on) {
                      root.cursorActive = true
                      root.focusSection = "mixnetNav"
                    }
                  }
                  onClicked: root.pushPage("mixnet")
                }

                MenuNavRow {
                  width: parent.width
                  iconText: "󰒓"
                  title: "Settings"
                  valueText: root.settingsSummaryText()
                  hasCursor: root.cursorActive && root.focusSection === "settingsNav"
                  foreground: root.foreground
                  accent: root.accent
                  urgent: root.urgent
                  fontFamily: root.fontFamily
                  onHovered: function(on) {
                    if (on) {
                      root.cursorActive = true
                      root.focusSection = "settingsNav"
                    }
                  }
                  onClicked: {
                    root.settingsTab = "general"
                    root.pushPage("settings")
                  }
                }
              }
            }
          }
        }

        // Layer 1: Split Tunneling, Mixnet Tuning, Settings, or Account
        Item {
          id: level1Layer
          width: slideViewport.width
          height: slideViewport.height
          x: root.stackDepth === 0 ? width : (root.stackDepth === 1 ? 0 : -width * 0.22)
          opacity: root.stackDepth === 1 ? 1.0 : 0.0
          enabled: root.stackDepth === 1
          visible: root.stackDepth >= 1 || x < width - 1

          Behavior on x { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
          Behavior on opacity { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

          Loader {
            id: level1Loader
            anchors.fill: parent
            active: level1Layer.visible && root.level1Page !== ""
            sourceComponent: {
              if (root.level1Page === "exclusions") return exclusionsComponent
              if (root.level1Page === "split") return splitComponent
              if (root.level1Page === "mixnet") return mixnetComponent
              if (root.level1Page === "settings") return settingsComponent
              if (root.level1Page === "account") return accountComponent
              return null
            }
          }
        }

        // Layer 2: Anti-censorship, DNS customization, or Your account
        Item {
          id: level2Layer
          width: slideViewport.width
          height: slideViewport.height
          x: root.stackDepth >= 2 ? 0 : width
          opacity: root.stackDepth >= 2 ? 1.0 : 0.0
          enabled: root.stackDepth >= 2
          visible: root.stackDepth >= 2 || x < width - 1

          Behavior on x { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
          Behavior on opacity { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }

          Loader {
            id: level2Loader
            anchors.fill: parent
            active: level2Layer.visible && root.level2Page !== ""
            sourceComponent: {
              if (root.level2Page === "anticensorship") return antiCensorshipComponent
              if (root.level2Page === "dns") return dnsComponent
              if (root.level2Page === "account") return accountComponent
              return null
            }
          }
        }
      }
    }
  }

  Component {
    id: exclusionsComponent
    AutoExclusionsView {
      nym: root.service
      excludedContinents: root.service.autoExcludedContinents
      excludedCountries: root.service.autoExcludedCountries
      foreground: root.foreground
      accent: root.accent
      urgent: root.urgent
      warningColor: root.warningColor
      fontFamily: root.fontFamily
      onBackRequested: root.popPage()
      onExclusionsChanged: function(continents, countries) { root.persistExclusions(continents, countries) }
      onRerollRequested: root.service.rerollCustomAuto()
      onFocusCatcherRequested: keyCatcher.forceActiveFocus()
    }
  }

  Component {
    id: splitComponent
    SplitTunnelView {
      nym: root.service
      splitNames: root.splitNames
      splitEnabled: root.service.splitEnabled
      foreground: root.foreground
      accent: root.accent
      urgent: root.urgent
      fontFamily: root.fontFamily
      onBackRequested: root.popPage()
      onToggleMasterRequested: function(on) { root.setSplitEnabledState(on) }
      onAddRuleRequested: function(rule) { root.addSplitName(rule) }
      onRemoveRuleRequested: function(rule) { root.removeSplitName(rule) }
      onResetExclusionsRequested: root.service.resetSplitExclusions()
      onFocusCatcherRequested: keyCatcher.forceActiveFocus()
    }
  }

  Component {
    id: mixnetComponent
    MixnetTuningView {
      nym: root.service
      foreground: root.foreground
      accent: root.accent
      urgent: root.urgent
      fontFamily: root.fontFamily
      onBackRequested: root.popPage()
    }
  }

  Component {
    id: settingsComponent
    SettingsView {
      nym: root.service
      settings: root.settings
      activeTab: root.settingsTab
      foreground: root.foreground
      accent: root.accent
      urgent: root.urgent
      fontFamily: root.fontFamily
      onBackRequested: root.popPage()
      onOpenSubPageRequested: function(page) { root.pushPage(page) }
      onToggleSettingRequested: function(key) { root.toggleSetting(key) }
      onApplyGeoCountriesRequested: function(codes) { root.applyGeoCountries(codes) }
      onAppendGeoCountryRequested: function(code, cur) { root.appendGeoCountry(code, cur) }
      onPersistSettingRequested: function(key, val) { root.persistSetting(key, val) }
      onTabChanged: function(tab) { root.settingsTab = tab }
      onFocusCatcherRequested: keyCatcher.forceActiveFocus()
    }
  }

  Component {
    id: antiCensorshipComponent
    AntiCensorshipView {
      nym: root.service
      foreground: root.foreground
      accent: root.accent
      urgent: root.urgent
      fontFamily: root.fontFamily
      onBackRequested: root.popPage()
    }
  }

  Component {
    id: dnsComponent
    DnsView {
      nym: root.service
      foreground: root.foreground
      accent: root.accent
      urgent: root.urgent
      fontFamily: root.fontFamily
      onBackRequested: root.popPage()
      onFocusCatcherRequested: keyCatcher.forceActiveFocus()
    }
  }

  Component {
    id: accountComponent
    AccountView {
      nym: root.service
      foreground: root.foreground
      accent: root.accent
      urgent: root.urgent
      fontFamily: root.fontFamily
      onBackRequested: root.popPage()
    }
  }

  Timer {
    id: phraseTimer
    interval: 2800
    running: root.opened && nym.active && root.stackDepth === 0
    repeat: true
    onTriggered: phraseSwap.restart()
  }

  SequentialAnimation {
    id: phraseSwap
    PropertyAnimation {
      target: hero; property: "metaOpacity"
      to: 0.0; duration: 180; easing.type: Easing.OutQuad
    }
    ScriptAction {
      script: root.phraseIndex = (root.phraseIndex + 1) % root.activePhrases.length
    }
    PropertyAnimation {
      target: hero; property: "metaOpacity"
      to: 1.0; duration: 260; easing.type: Easing.InQuad
    }
  }
}
