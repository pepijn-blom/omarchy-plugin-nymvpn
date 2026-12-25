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

  readonly property bool editorActive: false
  readonly property int desiredHeight: Style.space(660)

  // Local draft values (initialized from daemon; committed on Save)
  property bool dirty: false
  property bool draftDisablePoisson: false
  property bool draftDisableBgCover: false
  property int draftMessageDelay: 20
  property int draftLoopCoverDelay: 200
  property int draftPacketDelay: 15

  readonly property int liveMessageDelay: contSlider.dragging
    ? continuousDelayForStop(Math.round(contSlider.liveValue))
    : draftMessageDelay

  readonly property int livePacketDelay: delaySlider.dragging
    ? Math.round(delaySlider.liveValue)
    : draftPacketDelay

  readonly property int liveLatencyMs: Model.mixnetExpectedLatencyMs(livePacketDelay)
  readonly property string liveRateText: Model.mixnetPacketRateLabel(liveMessageDelay, draftDisablePoisson)

  readonly property int currentDaemonMessageDelay: nym && nym.mixnetMessageSendingDelay !== null ? Number(nym.mixnetMessageSendingDelay) : 20
  readonly property int currentDaemonLoopDelay: nym && nym.mixnetLoopCoverDelay !== null ? Number(nym.mixnetLoopCoverDelay) : 200
  readonly property int currentDaemonPacketDelay: nym && nym.mixnetAveragePacketDelay !== null ? Number(nym.mixnetAveragePacketDelay) : 15
  readonly property bool currentDaemonDisablePoisson: nym ? nym.mixnetDisablePoissonRate === true : false
  readonly property bool currentDaemonDisableBg: nym ? nym.mixnetDisableBackgroundCover === true : false

  readonly property bool hasUnsavedChanges:
    draftDisablePoisson !== currentDaemonDisablePoisson ||
    draftDisableBgCover !== currentDaemonDisableBg ||
    draftMessageDelay !== currentDaemonMessageDelay ||
    draftLoopCoverDelay !== currentDaemonLoopDelay ||
    draftPacketDelay !== currentDaemonPacketDelay

  readonly property bool hasNonDefaults:
    draftDisablePoisson !== false ||
    draftDisableBgCover !== false ||
    draftMessageDelay !== 20 ||
    draftLoopCoverDelay !== 200 ||
    draftPacketDelay !== 15 ||
    currentDaemonDisablePoisson !== false ||
    currentDaemonDisableBg !== false ||
    currentDaemonMessageDelay !== 20 ||
    currentDaemonLoopDelay !== 200 ||
    currentDaemonPacketDelay !== 15

  function syncDraftsFromDaemon() {
    draftDisablePoisson = currentDaemonDisablePoisson
    draftDisableBgCover = currentDaemonDisableBg
    draftMessageDelay = currentDaemonMessageDelay
    draftLoopCoverDelay = currentDaemonLoopDelay
    draftPacketDelay = currentDaemonPacketDelay
    dirty = false
  }

  function continuousStopForDelay(ms) {
    if (ms >= 25) return 0
    if (ms >= 15) return 1
    return 2
  }

  function continuousDelayForStop(idx) {
    if (idx <= 0) return 30
    if (idx === 1) return 20
    return 10
  }

  function bgStopForDelay(ms) {
    if (ms >= 200) return 0
    if (ms >= 40) return 1
    if (ms >= 20) return 2
    return 3
  }

  function bgDelayForStop(idx) {
    if (idx <= 0) return 200
    if (idx === 1) return 40
    if (idx === 2) return 20
    return 10
  }

  function saveDrafts() {
    if (!nym) return
    dirty = false
    nym.setMixnetTrafficConfig({
      loopCoverDelay: draftLoopCoverDelay,
      averagePacketDelay: draftPacketDelay,
      messageSendingDelay: draftMessageDelay,
      disablePoissonRate: draftDisablePoisson,
      disableBackgroundCoverTraffic: draftDisableBgCover
    })
  }

  function restoreDefaults() {
    dirty = false
    draftDisablePoisson = false
    draftDisableBgCover = false
    draftMessageDelay = 20
    draftLoopCoverDelay = 200
    draftPacketDelay = 15
    if (nym) nym.restoreMixnetDefaults()
  }

  Component.onCompleted: syncDraftsFromDaemon()

  Connections {
    target: root.nym
    function onMixnetLoopCoverDelayChanged() { if (!root.dirty) root.syncDraftsFromDaemon() }
    function onMixnetAveragePacketDelayChanged() { if (!root.dirty) root.syncDraftsFromDaemon() }
    function onMixnetMessageSendingDelayChanged() { if (!root.dirty) root.syncDraftsFromDaemon() }
    function onMixnetDisablePoissonRateChanged() { if (!root.dirty) root.syncDraftsFromDaemon() }
    function onMixnetDisableBackgroundCoverChanged() { if (!root.dirty) root.syncDraftsFromDaemon() }
  }

  ColumnLayout {
    anchors.fill: parent
    spacing: Style.space(10)

    SubPageHeader {
      Layout.fillWidth: true
      title: "Mixnet tuning"
      foreground: root.foreground
      accent: root.accent
      fontFamily: root.fontFamily
      onBackClicked: root.backRequested()
    }

    Flickable {
      Layout.fillWidth: true
      Layout.fillHeight: true
      contentWidth: width
      contentHeight: mixCol.implicitHeight
      clip: true
      boundsBehavior: Flickable.StopAtBounds
      flickableDirection: Flickable.VerticalFlick
      ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

      Column {
        id: mixCol
        width: parent.width
        spacing: Style.space(10)

        Text {
          width: parent.width
          textFormat: Text.PlainText
          text: nym && nym.twoHop
            ? "Customize your 5-hop mixnet traffic patterns. Active when Mixnet mode is selected."
            : "Customize your 5-hop mixnet traffic patterns."
          color: root.dim
          font.family: root.fontFamily
          font.pixelSize: Style.font.bodySmall
          wrapMode: Text.WordWrap
        }

        // Card 1: Expected performance (live preview)
        BorderSurface {
          width: parent.width
          implicitHeight: perfCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.05)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: perfCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: Style.space(10)
            spacing: Style.space(8)

            Text {
              width: parent.width
              textFormat: Text.PlainText
              text: "Expected performance of current settings:"
              color: root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }

            RowLayout {
              width: parent.width

              Text {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: "Packet rate"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
              }

              Text {
                textFormat: Text.PlainText
                text: root.liveRateText
                color: root.accent
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                font.bold: true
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
                text: "Latency"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
              }

              Text {
                textFormat: Text.PlainText
                text: "At least " + root.liveLatencyMs + " ms"
                color: root.accent
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                font.bold: true
              }
            }

            Text {
              width: parent.width
              textFormat: Text.PlainText
              text: "Expected round-trip latency (RTT) on a standard network"
              color: root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              wrapMode: Text.WordWrap
            }
          }
        }

        // Card 2: Send continuous traffic
        BorderSurface {
          width: parent.width
          implicitHeight: contCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: contCol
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
                text: "Send continuous traffic"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.subtitle
                font.bold: true
              }

              ToggleSwitch {
                checked: !root.draftDisablePoisson
                rounded: Style.cornerRadius > 0
                foreground: root.foreground
                accent: root.accent
                onToggled: {
                  root.dirty = true
                  root.draftDisablePoisson = !root.draftDisablePoisson
                }
              }
            }

            Text {
              width: parent.width
              textFormat: Text.PlainText
              text: root.draftDisablePoisson
                ? "Packets will be sent as they become available. This could reveal traffic patterns."
                : "Cover traffic is always sent to keep the pattern uniform. Adjust the sending rate of your packets."
              color: root.draftDisablePoisson ? root.urgent : root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              wrapMode: Text.WordWrap
            }

            Column {
              width: parent.width
              spacing: Style.space(4)
              enabled: !root.draftDisablePoisson
              opacity: enabled ? 1.0 : 0.45

              RowLayout {
                width: parent.width
                Text {
                  Layout.fillWidth: true
                  textFormat: Text.PlainText
                  text: "Slower"
                  color: root.dim
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.caption
                }
                Text {
                  textFormat: Text.PlainText
                  text: "Faster"
                  color: root.dim
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.caption
                }
              }

              PanelSlider {
                id: contSlider
                width: parent.width
                integer: true
                step: 1
                minimum: 0
                maximum: 2
                value: root.continuousStopForDelay(root.draftMessageDelay)
                enabled: !root.draftDisablePoisson
                onReleased: function(v) {
                  root.dirty = true
                  root.draftMessageDelay = root.continuousDelayForStop(Math.round(v))
                }
              }

              RowLayout {
                width: parent.width

                Repeater {
                  model: [
                    { delay: 30, title: "Low", sub: "0.7 Mbps", align: Text.AlignLeft },
                    { delay: 20, title: "Balanced", sub: "1 Mbps", align: Text.AlignHCenter },
                    { delay: 10, title: "High", sub: "2 Mbps", align: Text.AlignRight }
                  ]

                  MouseArea {
                    Layout.fillWidth: true
                    implicitHeight: contStopCol.implicitHeight
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                      root.dirty = true
                      root.draftMessageDelay = modelData.delay
                    }

                    Column {
                      id: contStopCol
                      width: parent.width
                      readonly property bool selected: root.draftMessageDelay === modelData.delay

                      Text {
                        width: parent.width
                        horizontalAlignment: modelData.align
                        textFormat: Text.PlainText
                        text: modelData.title
                        color: contStopCol.selected ? root.accent : root.dim
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.caption
                        font.bold: contStopCol.selected
                      }
                      Text {
                        width: parent.width
                        horizontalAlignment: modelData.align
                        textFormat: Text.PlainText
                        text: modelData.sub
                        color: contStopCol.selected ? root.accent : root.dim
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.caption
                      }
                    }
                  }
                }
              }
            }
          }
        }

        // Card 3: Background cover traffic rate
        BorderSurface {
          width: parent.width
          implicitHeight: bgCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: bgCol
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
                text: "Background cover traffic"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.subtitle
                font.bold: true
              }

              ToggleSwitch {
                checked: !root.draftDisableBgCover
                rounded: Style.cornerRadius > 0
                foreground: root.foreground
                accent: root.accent
                onToggled: {
                  root.dirty = true
                  root.draftDisableBgCover = !root.draftDisableBgCover
                }
              }
            }

            Text {
              width: parent.width
              textFormat: Text.PlainText
              text: "Choose how much background cover traffic to send."
              color: root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              wrapMode: Text.WordWrap
            }

            Column {
              width: parent.width
              spacing: Style.space(4)
              enabled: !root.draftDisableBgCover
              opacity: enabled ? 1.0 : 0.45

              RowLayout {
                width: parent.width
                Text {
                  Layout.fillWidth: true
                  textFormat: Text.PlainText
                  text: "Faster"
                  color: root.dim
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.caption
                }
                Text {
                  textFormat: Text.PlainText
                  text: "+ Anonymity"
                  color: root.dim
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.caption
                }
              }

              PanelSlider {
                id: bgSlider
                width: parent.width
                integer: true
                step: 1
                minimum: 0
                maximum: 3
                value: root.bgStopForDelay(root.draftLoopCoverDelay)
                enabled: !root.draftDisableBgCover
                onReleased: function(v) {
                  root.dirty = true
                  root.draftLoopCoverDelay = root.bgDelayForStop(Math.round(v))
                }
              }

              RowLayout {
                width: parent.width

                Repeater {
                  model: [
                    { delay: 200, label: "Low", align: Text.AlignLeft },
                    { delay: 40, label: "5x", align: Text.AlignHCenter },
                    { delay: 20, label: "10x", align: Text.AlignHCenter },
                    { delay: 10, label: "20x", align: Text.AlignRight }
                  ]

                  MouseArea {
                    Layout.fillWidth: true
                    implicitHeight: bgLbl.implicitHeight
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                      root.dirty = true
                      root.draftLoopCoverDelay = modelData.delay
                    }

                    Text {
                      id: bgLbl
                      width: parent.width
                      horizontalAlignment: modelData.align
                      textFormat: Text.PlainText
                      text: modelData.label
                      color: root.draftLoopCoverDelay === modelData.delay ? root.accent : root.dim
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                      font.bold: root.draftLoopCoverDelay === modelData.delay
                    }
                  }
                }
              }
            }
          }
        }

        // Card 4: Packet mixing
        BorderSurface {
          width: parent.width
          implicitHeight: delayCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: delayCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: Style.space(10)
            spacing: Style.space(8)

            RowLayout {
              width: parent.width

              Text {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: "Packet mixing"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.subtitle
                font.bold: true
              }

              Text {
                textFormat: Text.PlainText
                text: root.livePacketDelay + " ms"
                color: root.livePacketDelay === 0 ? root.urgent : root.accent
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                font.bold: true
              }
            }

            Text {
              width: parent.width
              textFormat: Text.PlainText
              text: root.livePacketDelay === 0
                ? "Timing protection is currently turned off and could affect your privacy."
                : "Adjust timing delays to change how well your packets are mixed."
              color: root.livePacketDelay === 0 ? root.urgent : root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              wrapMode: Text.WordWrap
            }

            RowLayout {
              width: parent.width
              Text {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: "Faster"
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
              }
              Text {
                textFormat: Text.PlainText
                text: "+ Anonymity"
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
              }
            }

            PanelSlider {
              id: delaySlider
              width: parent.width
              integer: true
              step: 1
              minimum: 0
              maximum: 200
              value: root.draftPacketDelay
              onReleased: function(v) {
                root.dirty = true
                root.draftPacketDelay = Math.round(v)
              }
            }

            RowLayout {
              width: parent.width

              Repeater {
                model: [
                  { ms: 0, title: "Low", sub: "0 ms", align: Text.AlignLeft },
                  { ms: 15, title: "Default", sub: "15 ms", align: Text.AlignHCenter },
                  { ms: 200, title: "High", sub: "200 ms", align: Text.AlignRight }
                ]

                MouseArea {
                  Layout.fillWidth: true
                  implicitHeight: delayStopCol.implicitHeight
                  cursorShape: Qt.PointingHandCursor
                  onClicked: {
                    root.dirty = true
                    root.draftPacketDelay = modelData.ms
                  }

                  Column {
                    id: delayStopCol
                    width: parent.width
                    readonly property bool selected: root.livePacketDelay === modelData.ms

                    Text {
                      width: parent.width
                      horizontalAlignment: modelData.align
                      textFormat: Text.PlainText
                      text: modelData.title
                      color: delayStopCol.selected ? root.accent : root.dim
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                      font.bold: delayStopCol.selected
                    }
                    Text {
                      width: parent.width
                      horizontalAlignment: modelData.align
                      textFormat: Text.PlainText
                      text: modelData.sub
                      color: delayStopCol.selected ? root.accent : root.dim
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                    }
                  }
                }
              }
            }
          }
        }
      }
    }

    // Sticky actions footer (always visible without scrolling)
    Rectangle {
      Layout.fillWidth: true
      height: 1
      color: root.foreground
      opacity: 0.12
    }

    ColumnLayout {
      Layout.fillWidth: true
      spacing: Style.space(6)

      Button {
        Layout.fillWidth: true
        text: "Save custom settings"
        foreground: root.accent
        fontFamily: root.fontFamily
        fontSize: Style.font.bodySmall
        bordered: true
        enabled: root.hasUnsavedChanges
        opacity: enabled ? 1.0 : 0.45
        onClicked: root.saveDrafts()
      }

      RowLayout {
        Layout.fillWidth: true
        spacing: Style.space(6)

        Button {
          visible: root.hasUnsavedChanges
          Layout.fillWidth: true
          text: "Discard changes"
          foreground: root.dim
          fontFamily: root.fontFamily
          fontSize: Style.font.bodySmall
          bordered: true
          onClicked: root.syncDraftsFromDaemon()
        }

        Button {
          Layout.fillWidth: true
          text: "Reset to defaults"
          foreground: root.foreground
          fontFamily: root.fontFamily
          fontSize: Style.font.bodySmall
          bordered: true
          enabled: root.hasNonDefaults
          opacity: enabled ? 1.0 : 0.45
          onClicked: root.restoreDefaults()
        }
      }
    }
  }
}
