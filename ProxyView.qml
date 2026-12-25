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
  property bool embedded: false
  property color foreground: Commons.Color.foreground
  property color accent: Commons.Color.accent
  property color urgent: Commons.Color.urgent
  property color dim: Qt.darker(foreground, 1.55)
  property string fontFamily: Style.font.family

  signal backRequested()
  signal persistSettingRequested(string key, var value)
  signal focusCatcherRequested()

  readonly property bool editorActive: socksPortField.activeFocus || rpcPortField.activeFocus
  readonly property int desiredHeight: Style.space(580)

  property string portError: ""

  function parsedSocksPort() {
    return Model.validatePort(socksPortField.text) || 1080
  }

  function parsedRpcPort() {
    return Model.validatePort(rpcPortField.text) || 8545
  }

  function extractPort(addr, fallback) {
    var s = String(addr || "")
    var idx = s.lastIndexOf(":")
    if (idx < 0) return fallback
    var p = Model.validatePort(s.slice(idx + 1))
    return p > 0 ? p : fallback
  }

  function toggleProxy() {
    if (!nym) return
    if (nym.socks5Enabled) {
      nym.disableSocks5()
      return
    }
    var sp = Model.validatePort(socksPortField.text)
    var rp = Model.validatePort(rpcPortField.text)
    if (!sp || !rp) {
      portError = "Ports must be integers between 1 and 65535"
      return
    }
    portError = ""
    root.persistSettingRequested("socks5Port", sp)
    root.persistSettingRequested("httpRpcPort", rp)
    nym.enableSocks5(sp, rp)
  }

  function applyPortChanges() {
    var sp = Model.validatePort(socksPortField.text)
    var rp = Model.validatePort(rpcPortField.text)
    if (!sp || !rp) {
      portError = "Ports must be integers between 1 and 65535"
      return
    }
    portError = ""
    root.persistSettingRequested("socks5Port", sp)
    root.persistSettingRequested("httpRpcPort", rp)
    if (nym && nym.socks5Enabled) {
      nym.enableSocks5(sp, rp)
    }
    root.focusCatcherRequested()
  }

  Component.onCompleted: {
    var initSocks = nym && nym.socks5Listen !== ""
      ? extractPort(nym.socks5Listen, 1080)
      : (settings && settings.socks5Port ? Number(settings.socks5Port) : 1080)
    var initRpc = nym && nym.httpRpcListen !== ""
      ? extractPort(nym.httpRpcListen, 8545)
      : (settings && settings.httpRpcPort ? Number(settings.httpRpcPort) : 8545)
    socksPortField.text = String(initSocks || 1080)
    rpcPortField.text = String(initRpc || 8545)
  }

  ColumnLayout {
    anchors.fill: parent
    spacing: Style.space(10)

    SubPageHeader {
      visible: !root.embedded
      Layout.fillWidth: true
      Layout.preferredHeight: root.embedded ? 0 : implicitHeight
      title: "App & wallet proxy"
      foreground: root.foreground
      accent: root.accent
      fontFamily: root.fontFamily
      onBackClicked: root.backRequested()
    }

    Flickable {
      Layout.fillWidth: true
      Layout.fillHeight: true
      contentWidth: width
      contentHeight: proxyCol.implicitHeight
      clip: true
      boundsBehavior: Flickable.StopAtBounds
      flickableDirection: Flickable.VerticalFlick
      ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

      Column {
        id: proxyCol
        width: parent.width
        spacing: Style.space(10)

        Text {
          width: parent.width
          textFormat: Text.PlainText
          text: "Routes individual apps through the 5-hop Nym mixnet via SOCKS5 (even while 2-hop Fast mode is active) and wallets via HTTP RPC."
          color: root.dim
          font.family: root.fontFamily
          font.pixelSize: Style.font.bodySmall
          wrapMode: Text.WordWrap
        }

        // Card 1: Enable & Status
        BorderSurface {
          width: parent.width
          implicitHeight: statusCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: statusCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: Style.space(10)
            spacing: Style.space(8)

            RowLayout {
              width: parent.width
              spacing: Style.space(8)

              Text {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: "Enable proxy"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.subtitle
                font.bold: true
              }

              ToggleSwitch {
                checked: nym ? nym.socks5Enabled : false
                rounded: Style.cornerRadius > 0
                foreground: root.foreground
                accent: root.accent
                onToggled: root.toggleProxy()
              }
            }

            Rectangle {
              width: parent.width
              height: 1
              color: root.foreground
              opacity: 0.1
            }

            RowLayout {
              width: parent.width

              Text {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: "Proxy status:"
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
              }

              Text {
                textFormat: Text.PlainText
                text: nym ? nym.socks5State : "Disabled"
                color: (nym && nym.socks5Enabled) ? root.accent : root.urgent
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                font.bold: true
              }
            }

            RowLayout {
              width: parent.width

              Text {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: "Active connections:"
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
              }

              Text {
                textFormat: Text.PlainText
                text: nym ? String(nym.socks5Connections) : "0"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
              }
            }

            Text {
              width: parent.width
              textFormat: Text.PlainText
              text: "Exit gateway: " + ((nym && nym.exitCountry !== "") ? nym.exitCountry : "Random")
              color: root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }

            Text {
              visible: nym && nym.socks5Error !== ""
              width: parent.width
              textFormat: Text.PlainText
              text: nym ? nym.socks5Error : ""
              color: root.urgent
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              wrapMode: Text.WordWrap
            }
          }
        }

        // Card 2: SOCKS5 port
        BorderSurface {
          width: parent.width
          implicitHeight: socksCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: socksCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: Style.space(10)
            spacing: Style.space(6)

            Text {
              textFormat: Text.PlainText
              text: "# SOCKS5 configuration (for apps)"
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.subtitle
              font.bold: true
            }

            RowLayout {
              width: parent.width
              spacing: Style.space(6)

              TextField {
                id: socksPortField
                Layout.fillWidth: true
                placeholderText: "1080"
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                foreground: root.foreground
                onAccepted: root.applyPortChanges()
                Keys.onEscapePressed: root.focusCatcherRequested()
              }

              Button {
                text: "Reset"
                fontFamily: root.fontFamily
                fontSize: Style.font.caption
                foreground: root.foreground
                bordered: true
                onClicked: {
                  socksPortField.text = "1080"
                  root.portError = ""
                }
              }
            }

            Text {
              textFormat: Text.PlainText
              text: "SOCKS5 listen address"
              color: root.accent
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }

            RowLayout {
              width: parent.width

              Text {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: (nym && nym.socks5Enabled && nym.socks5Listen !== "")
                  ? nym.socks5Listen
                  : ("127.0.0.1:" + root.parsedSocksPort())
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
              }

              PanelActionButton {
                iconText: "󰆏"
                tooltipText: "Copy SOCKS5 address"
                foreground: root.foreground
                hoverColor: root.accent
                fontFamily: root.fontFamily
                onClicked: if (nym) nym.copyText((nym.socks5Enabled && nym.socks5Listen !== "") ? nym.socks5Listen : ("127.0.0.1:" + root.parsedSocksPort()))
              }
            }
          }
        }

        // Card 3: HTTP RPC port
        BorderSurface {
          width: parent.width
          implicitHeight: rpcCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: rpcCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: Style.space(10)
            spacing: Style.space(6)

            Text {
              textFormat: Text.PlainText
              text: "# HTTP RPC configuration (for wallets)"
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.subtitle
              font.bold: true
            }

            RowLayout {
              width: parent.width
              spacing: Style.space(6)

              TextField {
                id: rpcPortField
                Layout.fillWidth: true
                placeholderText: "8545"
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                foreground: root.foreground
                onAccepted: root.applyPortChanges()
                Keys.onEscapePressed: root.focusCatcherRequested()
              }

              Button {
                text: "Reset"
                fontFamily: root.fontFamily
                fontSize: Style.font.caption
                foreground: root.foreground
                bordered: true
                onClicked: {
                  rpcPortField.text = "8545"
                  root.portError = ""
                }
              }
            }

            Text {
              textFormat: Text.PlainText
              text: "HTTP RPC listen address"
              color: root.accent
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }

            RowLayout {
              width: parent.width

              Text {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: (nym && nym.socks5Enabled && nym.httpRpcListen !== "")
                  ? nym.httpRpcListen
                  : ("127.0.0.1:" + root.parsedRpcPort())
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
              }

              PanelActionButton {
                iconText: "󰆏"
                tooltipText: "Copy HTTP RPC address"
                foreground: root.foreground
                hoverColor: root.accent
                fontFamily: root.fontFamily
                onClicked: if (nym) nym.copyText((nym.socks5Enabled && nym.httpRpcListen !== "") ? nym.httpRpcListen : ("127.0.0.1:" + root.parsedRpcPort()))
              }
            }
          }
        }

        Text {
          visible: root.portError !== ""
          width: parent.width
          textFormat: Text.PlainText
          text: root.portError
          color: root.urgent
          font.family: root.fontFamily
          font.pixelSize: Style.font.caption
          wrapMode: Text.WordWrap
        }

        Button {
          visible: nym && nym.socks5Enabled
          width: parent.width
          text: "Apply port changes"
          foreground: root.accent
          fontFamily: root.fontFamily
          fontSize: Style.font.bodySmall
          bordered: true
          onClicked: root.applyPortChanges()
        }
      }
    }
  }
}
