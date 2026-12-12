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
  property color foreground: Commons.Color.foreground
  property color accent: Commons.Color.accent
  property color urgent: Commons.Color.urgent
  property color dim: Qt.darker(foreground, 1.55)
  property string fontFamily: Style.font.family

  signal backRequested()
  signal focusCatcherRequested()

  readonly property bool editorActive: dnsInput.activeFocus
  readonly property int desiredHeight: Style.space(600)

  property bool showDefaultDns: false
  property var draftServers: []
  property string inputError: ""

  readonly property bool hasUnsavedChanges: {
    var live = nym && Array.isArray(nym.customDnsList) ? nym.customDnsList : []
    if (draftServers.length !== live.length) return true
    for (var i = 0; i < draftServers.length; i++) {
      if (draftServers[i] !== live[i]) return true
    }
    return false
  }

  function syncFromDaemon() {
    draftServers = nym && Array.isArray(nym.customDnsList) ? nym.customDnsList.slice() : []
    inputError = ""
  }

  function addServer(raw) {
    var validated = Model.validateDnsInput(raw)
    if (validated === "") {
      inputError = "Enter a valid IPv4, IPv6, or DNS URL (e.g. tls://dns.quad9.net)"
      return
    }
    if (draftServers.indexOf(validated) >= 0) {
      inputError = "Duplicate DNS server"
      return
    }
    if (draftServers.length >= 5) {
      inputError = "Maximum 5 custom DNS servers"
      return
    }
    var next = draftServers.slice()
    next.push(validated)
    draftServers = next
    inputError = ""
    dnsInput.text = ""
  }

  function removeAt(idx) {
    var next = draftServers.slice()
    next.splice(idx, 1)
    draftServers = next
    inputError = ""
  }

  function moveItem(idx, delta) {
    var target = idx + delta
    if (target < 0 || target >= draftServers.length) return
    var next = draftServers.slice()
    var tmp = next[idx]
    next[idx] = next[target]
    next[target] = tmp
    draftServers = next
  }

  function applyPreset(list) {
    draftServers = list.slice()
    inputError = ""
    if (nym) nym.setCustomDnsList(draftServers)
  }

  function saveDrafts() {
    if (nym) nym.setCustomDnsList(draftServers)
    root.focusCatcherRequested()
  }

  Component.onCompleted: syncFromDaemon()

  Connections {
    target: root.nym
    function onCustomDnsListChanged() {
      if (!root.hasUnsavedChanges) root.syncFromDaemon()
    }
  }

  ColumnLayout {
    anchors.fill: parent
    spacing: Style.space(10)

    SubPageHeader {
      Layout.fillWidth: true
      title: "DNS customization"
      foreground: root.foreground
      accent: root.accent
      fontFamily: root.fontFamily
      onBackClicked: root.backRequested()
    }

    Flickable {
      Layout.fillWidth: true
      Layout.fillHeight: true
      contentWidth: width
      contentHeight: dnsCol.implicitHeight
      clip: true
      boundsBehavior: Flickable.StopAtBounds
      flickableDirection: Flickable.VerticalFlick
      ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

      Column {
        id: dnsCol
        width: parent.width
        spacing: Style.space(10)

        Text {
          width: parent.width
          textFormat: Text.PlainText
          text: "By default, using Nym's recommended DNS servers. Configure custom servers below if needed."
          color: root.dim
          font.family: root.fontFamily
          font.pixelSize: Style.font.bodySmall
          wrapMode: Text.WordWrap
        }

        // Toggle default DNS viewer
        MouseArea {
          width: parent.width
          implicitHeight: viewDefLbl.implicitHeight + Style.space(4)
          cursorShape: Qt.PointingHandCursor
          onClicked: root.showDefaultDns = !root.showDefaultDns

          Text {
            id: viewDefLbl
            textFormat: Text.PlainText
            text: root.showDefaultDns ? "Hide default DNS" : "View default DNS"
            color: root.accent
            font.family: root.fontFamily
            font.pixelSize: Style.font.bodySmall
            font.underline: true
          }
        }

        BorderSurface {
          visible: root.showDefaultDns
          width: parent.width
          implicitHeight: visible ? (defCol.implicitHeight + Style.space(16)) : 0
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.05)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: defCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: Style.space(8)
            spacing: Style.space(6)

            RowLayout {
              width: parent.width

              Text {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: "Use Quad9 in default DNS"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                font.bold: true
              }

              ToggleSwitch {
                checked: nym ? nym.defaultDnsQuad9 : true
                rounded: Style.cornerRadius > 0
                foreground: root.foreground
                accent: root.accent
                onToggled: if (nym) nym.setDefaultDnsQuad9(!nym.defaultDnsQuad9)
              }
            }

            Repeater {
              model: nym && nym.defaultDnsList ? nym.defaultDnsList.length : 0

              Text {
                width: defCol.width
                textFormat: Text.PlainText
                text: (nym && nym.defaultDnsList && index >= 0 && index < nym.defaultDnsList.length) ? nym.defaultDnsList[index] : ""
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                elide: Text.ElideRight
              }
            }

            Text {
              visible: !nym || !nym.defaultDnsList || nym.defaultDnsList.length === 0
              textFormat: Text.PlainText
              text: "No default resolvers reported"
              color: root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }
          }
        }

        // Main Custom DNS Card
        BorderSurface {
          width: parent.width
          implicitHeight: customCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: customCol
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
                text: "Use custom DNS servers"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.subtitle
                font.bold: true
              }

              ToggleSwitch {
                checked: nym ? nym.customDns : false
                rounded: Style.cornerRadius > 0
                foreground: root.foreground
                accent: root.accent
                onToggled: if (nym) nym.setCustomDns(!nym.customDns)
              }
            }

            Text {
              width: parent.width
              textFormat: Text.PlainText
              text: "Configure your own DNS for ad-blocking, filtering, or preferred providers. May limit Nym connectivity."
              color: root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              wrapMode: Text.WordWrap
            }

            Text {
              textFormat: Text.PlainText
              text: "Custom DNS servers (" + root.draftServers.length + "/5)"
              color: root.accent
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              font.bold: true
            }

            Column {
              width: parent.width
              spacing: Style.space(4)

              Repeater {
                model: root.draftServers.length

                BorderSurface {
                  width: parent.width
                  implicitHeight: Style.space(34)
                  radius: Style.cornerRadius > 0 ? Math.max(2, Style.cornerRadius - 2) : 0
                  color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.05)
                  borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

                  RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: Style.space(8)
                    anchors.rightMargin: Style.space(4)
                    spacing: Style.space(4)

                    Text {
                      Layout.fillWidth: true
                      textFormat: Text.PlainText
                      text: (index >= 0 && index < root.draftServers.length) ? root.draftServers[index] : ""
                      color: root.foreground
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.bodySmall
                      elide: Text.ElideRight
                    }

                    PanelActionButton {
                      visible: index > 0
                      iconText: "󰅃"
                      tooltipText: "Move up"
                      foreground: root.dim
                      hoverColor: root.foreground
                      fontFamily: root.fontFamily
                      onClicked: root.moveItem(index, -1)
                    }

                    PanelActionButton {
                      visible: index < root.draftServers.length - 1
                      iconText: "󰅀"
                      tooltipText: "Move down"
                      foreground: root.dim
                      hoverColor: root.foreground
                      fontFamily: root.fontFamily
                      onClicked: root.moveItem(index, 1)
                    }

                    PanelActionButton {
                      iconText: "󰆴"
                      tooltipText: "Remove"
                      foreground: root.dim
                      hoverColor: root.urgent
                      fontFamily: root.fontFamily
                      onClicked: root.removeAt(index)
                    }
                  }
                }
              }
            }

            RowLayout {
              width: parent.width
              spacing: Style.space(6)

              TextField {
                id: dnsInput
                Layout.fillWidth: true
                placeholderText: "IPv4, IPv6, or tls:// / https:// URL"
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                foreground: root.foreground
                onAccepted: root.addServer(text)
                Keys.onEscapePressed: root.focusCatcherRequested()
              }

              Button {
                text: "Add"
                foreground: root.foreground
                fontFamily: root.fontFamily
                fontSize: Style.font.caption
                bordered: true
                enabled: dnsInput.text.trim() !== "" && root.draftServers.length < 5
                onClicked: root.addServer(dnsInput.text)
              }
            }

            Text {
              visible: root.inputError !== ""
              width: parent.width
              textFormat: Text.PlainText
              text: root.inputError
              color: root.urgent
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              wrapMode: Text.WordWrap
            }

            Row {
              spacing: Style.space(6)

              Button {
                text: "Cloudflare"
                fontSize: Style.font.caption
                bordered: true
                foreground: root.foreground
                fontFamily: root.fontFamily
                onClicked: root.applyPreset(["1.1.1.1", "1.0.0.1"])
              }

              Button {
                text: "Quad9"
                fontSize: Style.font.caption
                bordered: true
                foreground: root.foreground
                fontFamily: root.fontFamily
                onClicked: root.applyPreset(["9.9.9.9", "149.112.112.112"])
              }
            }

            Button {
              width: parent.width
              text: "Save changes"
              foreground: root.accent
              fontFamily: root.fontFamily
              fontSize: Style.font.bodySmall
              bordered: true
              enabled: root.hasUnsavedChanges
              opacity: enabled ? 1.0 : 0.45
              onClicked: root.saveDrafts()
            }
          }
        }
      }
    }
  }
}
