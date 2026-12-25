import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model

Item {
  id: root

  property var nym
  property var settings: ({})
  property string activeTab: "general"
  property color foreground: Commons.Color.foreground
  property color accent: Commons.Color.accent
  property color urgent: Commons.Color.urgent
  property color dim: Qt.darker(foreground, 1.55)
  property string fontFamily: Style.font.family

  signal backRequested()
  signal openSubPageRequested(string page)
  signal toggleSettingRequested(string key)
  signal applyGeoCountriesRequested(string codes)
  signal appendGeoCountryRequested(string code, string currentText)
  signal persistSettingRequested(string key, var value)
  signal tabChanged(string tab)
  signal focusCatcherRequested()

  readonly property bool editorActive: (activeTab === "network" && geoCountriesField.activeFocus)
    || (activeTab === "proxy" && proxyTabView.editorActive)
  readonly property int desiredHeight: Style.space(660)

  onActiveTabChanged: {
    settingsFlickable.contentY = 0
  }

  function antiCensorshipSummary() {
    if (!nym) return "Off"
    var parts = []
    if (nym.bridgeMode === "on") parts.push("Bridge On")
    else if (nym.bridgeMode === "auto") parts.push("Auto")
    if (nym.frontingMode === "always") parts.push("Fronting")
    if (parts.length === 0) return "Off"
    return parts.join(" · ")
  }

  function dnsSummary() {
    if (!nym || !nym.customDns) return "Default"
    var count = nym.customDnsList ? nym.customDnsList.length : 0
    return count > 0 ? ("Custom (" + count + ")") : "Custom"
  }

  function accountSummary() {
    if (!nym || !nym.accountSet) return "Not signed in"
    if (nym.subscriptionValidUntilUtc !== "") {
      return "Until " + Model.formatDateLabel(nym.subscriptionValidUntilUtc)
    }
    return "Active"
  }

  ColumnLayout {
    anchors.fill: parent
    spacing: Style.space(10)

    SubPageHeader {
      Layout.fillWidth: true
      title: "Settings"
      foreground: root.foreground
      accent: root.accent
      fontFamily: root.fontFamily
      onBackClicked: root.backRequested()
    }

    ButtonGroup {
      Layout.fillWidth: true
      foreground: root.foreground
      fontFamily: root.fontFamily
      fontSize: Style.font.bodySmall
      spacing: Style.space(6)
      focusable: false
      value: root.activeTab
      options: [
        { value: "general", label: "General", tooltip: "Privacy, tunnel toggles, and account" },
        { value: "network", label: "Network", tooltip: "Anti-censorship, DNS, and geo-exclusion" },
        { value: "proxy", label: (nym && nym.socks5Enabled) ? "Proxy •" : "Proxy", tooltip: "SOCKS5 & HTTP RPC mixnet proxy for apps and wallets" },
        { value: "telemetry", label: "Telemetry", tooltip: "Crash reporting, anonymous metrics, and diagnostics" }
      ]
      onChanged: function(val) {
        if (geoCountriesField.activeFocus) root.focusCatcherRequested()
        settingsFlickable.contentY = 0
        root.tabChanged(val)
      }
    }

    Flickable {
      id: settingsFlickable
      visible: root.activeTab !== "proxy"
      Layout.fillWidth: true
      Layout.fillHeight: true
      contentWidth: width
      contentHeight: settingsCol.implicitHeight
      clip: true
      boundsBehavior: Flickable.StopAtBounds
      flickableDirection: Flickable.VerticalFlick
      ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

      Column {
        id: settingsCol
        width: parent.width
        spacing: Style.space(10)

        Column {
          visible: root.activeTab === "general"
          width: parent.width
          spacing: Style.space(10)

          PanelSectionHeader {
            text: "PRIVACY & TUNNEL"
            foreground: root.foreground
            fontFamily: root.fontFamily
          }

          SettingToggle {
            width: parent.width
            label: "Block ads"
            description: "Block ads and trackers"
            help: "Filters DNS queries inside the tunnel to block advertisements, web tracking scripts, and known malicious phishing domains."
            checked: nym ? nym.adBlock : false
            foreground: root.foreground
            accent: root.accent
            fontFamily: root.fontFamily
            onClicked: root.toggleSettingRequested("adBlock")
          }

          SettingToggle {
            width: parent.width
            label: "Bypass LAN"
            description: "Direct access to the local network"
            help: "Allows direct communication with local network devices (printers, NAS, local SSH) without routing local traffic into the VPN tunnel."
            checked: nym ? nym.lanAllow : true
            foreground: root.foreground
            accent: root.accent
            fontFamily: root.fontFamily
            onClicked: root.toggleSettingRequested("lanAllow")
          }

          SettingToggle {
            width: parent.width
            label: "IPv6"
            description: "Allow IPv6 connections"
            help: "Routes IPv6 traffic through the tunnel. Keep disabled if your local network lacks global IPv6 routing."
            checked: nym ? nym.ipv6 : false
            foreground: root.foreground
            accent: root.accent
            fontFamily: root.fontFamily
            onClicked: root.toggleSettingRequested("ipv6")
          }

          SettingToggle {
            width: parent.width
            label: "Gateway independence"
            description: "Separate node family, ASN, and subnet"
            help: "Enforces that your entry and exit gateways belong to distinct infrastructure providers, ASNs, and subnets."
            checked: nym ? nym.gatewayIndependence : false
            foreground: root.foreground
            accent: root.accent
            fontFamily: root.fontFamily
            onClicked: root.toggleSettingRequested("gatewayIndependence")
          }

          SettingToggle {
            width: parent.width
            label: "Residential exit"
            description: "Prefer residential exit nodes"
            help: "Prefers exit nodes with residential IP addresses rather than commercial datacenters to reduce blocks on sensitive sites."
            checked: nym ? nym.residentialExit : false
            foreground: root.foreground
            accent: root.accent
            fontFamily: root.fontFamily
            onClicked: root.toggleSettingRequested("residentialExit")
          }

          SettingToggle {
            width: parent.width
            label: "Auto-connect"
            description: "Connect automatically when nym-vpnd starts"
            help: "Instructs nym-vpnd to reconnect the tunnel automatically at system boot."
            checked: nym ? nym.autoConnect : false
            foreground: root.foreground
            accent: root.accent
            fontFamily: root.fontFamily
            onClicked: root.toggleSettingRequested("autoConnect")
          }

          PanelSeparator {
            foreground: root.foreground
          }

          PanelSectionHeader {
            text: "ACCOUNT"
            foreground: root.foreground
            fontFamily: root.fontFamily
          }

          MenuNavRow {
            visible: nym && nym.accountSet
            width: parent.width
            iconText: "󰀄"
            title: "Your account"
            subtitle: "Allowance, subscription, IDs & sign out"
            valueText: root.accountSummary()
            valueUrgent: nym && (nym.quotaWarn || nym.bandwidthExceeded)
            foreground: root.foreground
            accent: root.accent
            urgent: root.urgent
            fontFamily: root.fontFamily
            onClicked: root.openSubPageRequested("account")
          }

          Text {
            visible: !nym || !nym.accountSet
            width: parent.width
            textFormat: Text.PlainText
            text: "Sign in from the main panel to view account & device details."
            color: root.dim
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            wrapMode: Text.WordWrap
          }
        }

        Column {
          visible: root.activeTab === "network"
          width: parent.width
          spacing: Style.space(10)

          PanelSectionHeader {
            text: "NETWORK & ADVANCED"
            foreground: root.foreground
            fontFamily: root.fontFamily
          }

          MenuNavRow {
            width: parent.width
            iconText: "󰒃"
            title: "Anti-censorship"
            subtitle: "Bridges, transport pin, domain fronting"
            valueText: root.antiCensorshipSummary()
            valueAccent: nym && (nym.bridgeMode !== "off" || nym.frontingMode === "always")
            foreground: root.foreground
            accent: root.accent
            urgent: root.urgent
            fontFamily: root.fontFamily
            onClicked: root.openSubPageRequested("anticensorship")
          }

          MenuNavRow {
            width: parent.width
            iconText: "󰖟"
            title: "DNS customization"
            subtitle: "Default Quad9 & custom resolvers"
            valueText: root.dnsSummary()
            valueAccent: nym && nym.customDns
            foreground: root.foreground
            accent: root.accent
            urgent: root.urgent
            fontFamily: root.fontFamily
            onClicked: root.openSubPageRequested("dns")
          }

          SettingToggle {
            width: parent.width
            label: "Geo-exclusion (traffic bypass)"
            description: (nym && nym.geoExclusion && nym.geoExclusionCountries)
              ? ("Direct bypass for traffic to: " + nym.geoExclusionCountries)
              : "Send traffic to CN/RU outside VPN (not server exclusions)"
            help: "Routes traffic destined for websites/IPs in supported countries directly outside NymVPN via a local proxy (useful in censored regions for local apps or banking). Limited by nym-vpnd to a few built-in GeoIP lists (currently CN and RU). Does NOT exclude VPN gateway servers—use Auto exclusions on the Home screen to exclude server countries."
            checked: nym ? nym.geoExclusion : false
            foreground: root.foreground
            accent: root.accent
            fontFamily: root.fontFamily
            onClicked: root.toggleSettingRequested("geoExclusion")
          }

          BorderSurface {
            visible: nym && nym.geoExclusion
            width: parent.width
            implicitHeight: visible ? (geoCol.implicitHeight + Style.space(16)) : 0
            radius: Style.cornerRadius
            color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.05)
            borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

            Column {
              id: geoCol
              anchors.left: parent.left
              anchors.right: parent.right
              anchors.top: parent.top
              anchors.margins: Style.space(8)
              spacing: Style.space(6)

              Text {
                textFormat: Text.PlainText
                text: "DESTINATION TRAFFIC BYPASS (CN / RU ONLY)"
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                font.bold: true
              }

              Text {
                width: parent.width
                textFormat: Text.PlainText
                text: "Traffic going TO websites/IPs in these countries bypasses NymVPN directly (like split tunneling by destination). nym-vpnd only ships GeoIP lists for a few countries (currently CN and RU) and rejects others. To exclude VPN server locations instead, use Auto exclusions on the Home screen."
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                wrapMode: Text.WordWrap
                lineHeight: 1.25
              }

              TextField {
                id: geoCountriesField
                width: parent.width
                placeholderText: "e.g. CN RU"
                text: nym ? (nym.geoExclusionCountries || "") : ""
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                foreground: root.foreground
                onAccepted: {
                  root.applyGeoCountriesRequested(text)
                  root.focusCatcherRequested()
                }
                Keys.onEscapePressed: root.focusCatcherRequested()
              }

              Connections {
                target: root.nym
                function onGeoExclusionCountriesChanged() {
                  if (!geoCountriesField.activeFocus && root.nym) {
                    geoCountriesField.text = root.nym.geoExclusionCountries
                  }
                }
              }

              Row {
                spacing: Style.space(6)

                Button {
                  text: "+ CN"
                  fontSize: Style.font.caption
                  bordered: true
                  foreground: root.foreground
                  fontFamily: root.fontFamily
                  onClicked: root.appendGeoCountryRequested("CN", geoCountriesField.text)
                }

                Button {
                  text: "+ RU"
                  fontSize: Style.font.caption
                  bordered: true
                  foreground: root.foreground
                  fontFamily: root.fontFamily
                  onClicked: root.appendGeoCountryRequested("RU", geoCountriesField.text)
                }

                Button {
                  text: "Clear"
                  fontSize: Style.font.caption
                  bordered: true
                  foreground: root.dim
                  fontFamily: root.fontFamily
                  onClicked: {
                    geoCountriesField.text = ""
                    root.applyGeoCountriesRequested("")
                  }
                }

                Button {
                  text: "Apply"
                  fontSize: Style.font.caption
                  bordered: true
                  foreground: root.foreground
                  fontFamily: root.fontFamily
                  onClicked: {
                    root.applyGeoCountriesRequested(geoCountriesField.text)
                    root.focusCatcherRequested()
                  }
                }
              }
            }
          }

        }

        Column {
          visible: root.activeTab === "telemetry"
          width: parent.width
          spacing: Style.space(10)

          PanelSectionHeader {
            text: "TELEMETRY & DIAGNOSTICS"
            foreground: root.foreground
            fontFamily: root.fontFamily
          }

          SettingToggle {
            width: parent.width
            label: "Crash reporting"
            description: "Send crash logs to Nym"
            help: "Sends crash logs and stack traces to Nym's development team to help diagnose issues. Disable for telemetric silence."
            checked: nym ? nym.sentry : false
            foreground: root.foreground
            accent: root.accent
            fontFamily: root.fontFamily
            onClicked: root.toggleSettingRequested("sentry")
          }

          SettingToggle {
            width: parent.width
            label: "Anonymous metrics"
            description: "Share anonymous network health stats"
            help: "Shares anonymous packet and routing health stats. No user identity or destination traffic is collected."
            checked: nym ? nym.networkStats : false
            foreground: root.foreground
            accent: root.accent
            fontFamily: root.fontFamily
            onClicked: root.toggleSettingRequested("networkStats")
          }

          RowLayout {
            width: parent.width
            spacing: Style.space(8)

            Button {
              Layout.fillWidth: true
              text: (nym && nym.diagnosing) ? "Running diagnostics…" : "Run diagnostics"
              iconText: "󰞏"
              foreground: root.foreground
              fontFamily: root.fontFamily
              fontSize: Style.font.bodySmall
              bordered: true
              enabled: nym && !nym.diagnosing
              onClicked: if (nym) nym.runDiagnostics()
            }
          }

          Text {
            visible: nym && nym.diagnosticSummary !== ""
            width: parent.width
            textFormat: Text.PlainText
            text: nym ? nym.diagnosticSummary : ""
            color: (nym && nym.diagnosticSummary.indexOf("passed") >= 0) ? root.accent : root.dim
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            wrapMode: Text.WordWrap
          }
        }
      }
    }

    ProxyView {
      id: proxyTabView
      visible: root.activeTab === "proxy"
      Layout.fillWidth: true
      Layout.fillHeight: true
      embedded: true
      nym: root.nym
      settings: root.settings
      foreground: root.foreground
      accent: root.accent
      urgent: root.urgent
      fontFamily: root.fontFamily
      onPersistSettingRequested: function(key, val) { root.persistSettingRequested(key, val) }
      onFocusCatcherRequested: root.focusCatcherRequested()
    }
  }
}
