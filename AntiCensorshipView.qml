import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import qs.Commons
import qs.Commons as Commons
import qs.Ui

Item {
  id: root

  property var nym
  property color foreground: Commons.Color.foreground
  property color accent: Commons.Color.accent
  property color urgent: Commons.Color.urgent
  property color dim: Qt.darker(foreground, 1.55)
  property string fontFamily: Style.font.family

  signal backRequested()

  readonly property bool editorActive: false
  readonly property int desiredHeight: Style.space(580)

  readonly property string currentBridgeMode: nym ? (nym.bridgeMode || "off") : "off"
  readonly property string currentTransport: nym ? (nym.transportPreference || "auto") : "auto"
  readonly property bool frontingAlways: nym ? (nym.frontingMode === "always") : false

  function bridgeModeCaption() {
    if (currentBridgeMode === "auto") {
      return "Tries plain WireGuard first, then switches to a bridge if it fails."
    }
    if (currentBridgeMode === "on") {
      return "Always uses a bridge. Only servers offering bridges can be your entry gateway."
    }
    return "Connect directly without a bridge. Fastest, but easiest to detect."
  }

  ColumnLayout {
    anchors.fill: parent
    spacing: Style.space(10)

    SubPageHeader {
      Layout.fillWidth: true
      title: "Anti-censorship"
      foreground: root.foreground
      accent: root.accent
      fontFamily: root.fontFamily
      onBackClicked: root.backRequested()
    }

    Flickable {
      Layout.fillWidth: true
      Layout.fillHeight: true
      contentWidth: width
      contentHeight: antiCol.implicitHeight
      clip: true
      boundsBehavior: Flickable.StopAtBounds
      flickableDirection: Flickable.VerticalFlick
      ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

      Column {
        id: antiCol
        width: parent.width
        spacing: Style.space(12)

        Text {
          width: parent.width
          textFormat: Text.PlainText
          text: "Improve your connection on restrictive networks and against VPN blocking."
          color: root.dim
          font.family: root.fontFamily
          font.pixelSize: Style.font.bodySmall
          wrapMode: Text.WordWrap
        }

        // Card 1: Disguise your traffic (Bridge mode + transport)
        BorderSurface {
          width: parent.width
          implicitHeight: bridgeCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: bridgeCol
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
                text: "Disguise your traffic"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.subtitle
                font.bold: true
              }

              Rectangle {
                implicitWidth: dvpnLbl.implicitWidth + Style.space(12)
                implicitHeight: Style.space(20)
                radius: Style.cornerRadius > 0 ? Math.min(height / 2, Style.space(10)) : 0
                color: "transparent"
                border.width: 1
                border.color: root.accent

                Text {
                  id: dvpnLbl
                  anchors.centerIn: parent
                  textFormat: Text.PlainText
                  text: "dVPN"
                  color: root.accent
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.caption
                  font.bold: true
                }
              }
            }

            Text {
              width: parent.width
              textFormat: Text.PlainText
              text: "Bridges help you slip past networks that detect and block VPN traffic. dVPN uses AmneziaWG by default to disguise WireGuard."
              color: root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              wrapMode: Text.WordWrap
            }

            ButtonGroup {
              width: parent.width
              foreground: root.foreground
              fontFamily: root.fontFamily
              focusable: false
              value: root.currentBridgeMode
              options: [
                { value: "off", label: "Off", tooltip: "Direct WireGuard, no bridge" },
                { value: "auto", label: "Auto", tooltip: "Plain WireGuard first, bridges on failure" },
                { value: "on", label: "On", tooltip: "Always route entry through a bridge" }
              ]
              onChanged: function(val) { if (nym) nym.setBridgeMode(val) }
            }

            Text {
              width: parent.width
              textFormat: Text.PlainText
              text: root.bridgeModeCaption()
              color: root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              wrapMode: Text.WordWrap
            }

            Text {
              width: parent.width
              textFormat: Text.PlainText
              text: "Changes require reconnection."
              color: root.urgent
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }

            // Conditional bridge transport pin
            Column {
              visible: root.currentBridgeMode !== "off"
              width: parent.width
              topPadding: Style.space(4)
              spacing: Style.space(6)

              Rectangle {
                width: parent.width
                height: 1
                color: root.foreground
                opacity: 0.1
              }

              Text {
                textFormat: Text.PlainText
                text: "Bridge transport"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                font.bold: true
              }

              Text {
                width: parent.width
                textFormat: Text.PlainText
                text: root.currentBridgeMode === "auto"
                  ? "Default tries QUIC first then TLS/SSH. In Auto mode, pins only apply if direct WireGuard fails."
                  : "Choose which transport your bridge connection uses."
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                wrapMode: Text.WordWrap
              }

              ButtonGroup {
                width: parent.width
                foreground: root.foreground
                fontFamily: root.fontFamily
                focusable: false
                value: root.currentTransport
                options: [
                  { value: "auto", label: "Default", tooltip: "Automatic transport selection" },
                  { value: "quic", label: "QUIC", tooltip: "Pin QUIC bridge transport" },
                  { value: "tls", label: "TLS", tooltip: "Pin TLS bridge transport" },
                  { value: "ssh", label: "SSH", tooltip: "Pin SSH bridge transport" }
                ]
                onChanged: function(val) { if (nym) nym.setTransportPreference(val) }
              }
            }
          }
        }

        // Card 2: Disguise your Nym connection (Domain fronting)
        BorderSurface {
          width: parent.width
          implicitHeight: frontCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Style.controlFill(false, frontMouse.containsMouse, root.foreground, root.accent)
          borderSpec: Border.controlSpec(frontMouse.containsMouse ? "hover-cursor" : "normal", root.foreground, root.accent)

          MouseArea {
            id: frontMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: if (nym) nym.setFrontingMode(root.frontingAlways ? "onRetry" : "always")
          }

          Column {
            id: frontCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: Style.space(10)
            spacing: Style.space(6)

            RowLayout {
              width: parent.width
              spacing: Style.space(8)

              Text {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: "Disguise your Nym connection"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.subtitle
                font.bold: true
                elide: Text.ElideRight
              }

              ToggleSwitch {
                checked: root.frontingAlways
                rounded: Style.cornerRadius > 0
                foreground: root.foreground
                accent: root.accent
                interactive: false
              }
            }

            Text {
              width: parent.width
              textFormat: Text.PlainText
              text: "Always route API control requests through domain fronting to stay connected even if Nym's servers are blocked."
              color: root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              wrapMode: Text.WordWrap
            }
          }
        }
      }
    }
  }
}
