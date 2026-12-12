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
  readonly property int desiredHeight: Style.space(580)

  property bool logoutConfirming: false

  readonly property double quotaRatio: {
    if (!nym || !nym.quotaKnown || nym.limitGb <= 0) return 0
    return Math.max(0, Math.min(1, nym.usedGb / nym.limitGb))
  }

  Timer {
    id: confirmResetTimer
    interval: 4000
    repeat: false
    onTriggered: root.logoutConfirming = false
  }

  Component.onCompleted: {
    if (nym) nym.loadAccountDetails()
  }

  ColumnLayout {
    anchors.fill: parent
    spacing: Style.space(10)

    SubPageHeader {
      Layout.fillWidth: true
      title: "Your account"
      rightIcon: "󰑐"
      rightTooltip: "Refresh account status"
      rightBusy: nym ? (nym.refreshing || nym.accountDetailsLoading) : false
      foreground: root.foreground
      accent: root.accent
      fontFamily: root.fontFamily
      onBackClicked: root.backRequested()
      onRightClicked: {
        if (nym) {
          nym.refresh(true)
          nym.loadAccountDetails()
        }
      }
    }

    Flickable {
      Layout.fillWidth: true
      Layout.fillHeight: true
      contentWidth: width
      contentHeight: accCol.implicitHeight
      clip: true
      boundsBehavior: Flickable.StopAtBounds
      flickableDirection: Flickable.VerticalFlick
      ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

      Column {
        id: accCol
        width: parent.width
        spacing: Style.space(10)

        // Card 1: Account status & allowance
        BorderSurface {
          width: parent.width
          implicitHeight: quotaCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: quotaCol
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
                text: "Daily allowance used"
                color: root.accent
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                font.bold: true
              }

              Text {
                textFormat: Text.PlainText
                text: "Daily limit"
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
              }
            }

            Rectangle {
              width: parent.width
              height: Style.space(5)
              radius: height / 2
              color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.14)

              Rectangle {
                width: root.quotaRatio > 0 ? Math.max(Style.space(4), parent.width * root.quotaRatio) : 0
                height: parent.height
                radius: height / 2
                color: (nym && (nym.quotaWarn || nym.bandwidthExceeded)) ? root.urgent : root.accent
              }
            }

            RowLayout {
              width: parent.width

              Text {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: (nym && nym.quotaKnown) ? (Model.formatAmount(nym.usedGb) + " GB") : "Unknown"
                color: (nym && (nym.quotaWarn || nym.bandwidthExceeded)) ? root.urgent : root.accent
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
                font.bold: true
              }

              Text {
                textFormat: Text.PlainText
                text: (nym && nym.quotaKnown)
                  ? (Number(nym.limitGb).toLocaleString(Qt.locale(), "f", 0) + " GB")
                  : "—"
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.bodySmall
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
                text: "Resets daily"
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
              }

              Text {
                textFormat: Text.PlainText
                text: (nym && nym.resetUtc !== "") ? Model.resetLabel(nym.resetUtc) : "—"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
              }
            }
          }
        }

        // Card 2: Subscription
        BorderSurface {
          width: parent.width
          implicitHeight: subCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: subCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: Style.space(10)
            spacing: Style.space(4)

            Text {
              textFormat: Text.PlainText
              text: "Subscription"
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.subtitle
              font.bold: true
            }

            Text {
              width: parent.width
              textFormat: Text.PlainText
              text: (nym && nym.subscriptionValidUntilUtc !== "")
                ? ("Plan valid until " + Model.formatDateLabel(nym.subscriptionValidUntilUtc))
                : ((nym && nym.subscriptionStatus !== "") ? ("Status: " + nym.subscriptionStatus) : "Active account")
              color: root.accent
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              wrapMode: Text.WordWrap
            }

            Text {
              visible: nym && nym.remainingDevices > 0
              textFormat: Text.PlainText
              text: nym.remainingDevices + " device slots remaining"
              color: root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }
          }
        }

        // Card 3: Account ID
        BorderSurface {
          width: parent.width
          implicitHeight: accIdCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: accIdCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: Style.space(10)
            spacing: Style.space(4)

            Text {
              textFormat: Text.PlainText
              text: "# Account ID"
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.bodySmall
              font.bold: true
            }

            RowLayout {
              width: parent.width
              spacing: Style.space(6)

              Text {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: (nym && nym.accountIdDetail !== "") ? nym.accountIdDetail : "Loading…"
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                wrapMode: Text.WrapAnywhere
              }

              PanelActionButton {
                iconText: "󰆏"
                tooltipText: "Copy Account ID"
                foreground: root.foreground
                hoverColor: root.accent
                fontFamily: root.fontFamily
                enabled: nym && nym.accountIdDetail !== ""
                onClicked: if (nym) nym.copyText(nym.accountIdDetail)
              }
            }
          }
        }

        // Card 4: Device ID
        BorderSurface {
          width: parent.width
          implicitHeight: devIdCol.implicitHeight + Style.space(20)
          radius: Style.cornerRadius
          color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.04)
          borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

          Column {
            id: devIdCol
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: Style.space(10)
            spacing: Style.space(4)

            Text {
              textFormat: Text.PlainText
              text: "Device ID"
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.bodySmall
              font.bold: true
            }

            RowLayout {
              width: parent.width
              spacing: Style.space(6)

              Text {
                Layout.fillWidth: true
                textFormat: Text.PlainText
                text: (nym && nym.deviceIdDetail !== "") ? nym.deviceIdDetail : "Loading…"
                color: root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                wrapMode: Text.WrapAnywhere
              }

              PanelActionButton {
                iconText: "󰆏"
                tooltipText: "Copy Device ID"
                foreground: root.foreground
                hoverColor: root.accent
                fontFamily: root.fontFamily
                enabled: nym && nym.deviceIdDetail !== ""
                onClicked: if (nym) nym.copyText(nym.deviceIdDetail)
              }
            }
          }
        }

        // Two-step Log out button
        Button {
          visible: nym && nym.accountSet
          width: parent.width
          text: root.logoutConfirming ? "Confirm log out?" : "Log out"
          iconText: "󰍃"
          foreground: root.urgent
          fontFamily: root.fontFamily
          fontSize: Style.font.bodySmall
          bordered: true
          enabled: nym && !nym.busy && !nym.loggingIn
          onClicked: {
            if (!root.logoutConfirming) {
              root.logoutConfirming = true
              confirmResetTimer.restart()
            } else {
              confirmResetTimer.stop()
              root.logoutConfirming = false
              nym.forgetAccount()
              root.backRequested()
            }
          }
        }
      }
    }
  }
}
