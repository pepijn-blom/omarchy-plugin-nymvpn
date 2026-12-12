import QtQuick
import QtQuick.Layouts
import qs.Commons
import qs.Commons as Commons
import qs.Ui

BorderSurface {
  id: root

  property string iconText: ""
  property string title: ""
  property string subtitle: ""
  property string valueText: ""
  property bool valueAccent: false
  property bool valueUrgent: false
  property bool hasCursor: false
  property bool showChevron: true
  property color foreground: Commons.Color.foreground
  property color accent: Commons.Color.accent
  property color urgent: Commons.Color.urgent
  property string fontFamily: Style.font.family

  signal clicked()
  signal hovered(bool isHovered)

  implicitHeight: rowContent.implicitHeight + Style.space(16)
  implicitWidth: Style.space(260)
  radius: Style.cornerRadius

  readonly property bool _hot: hasCursor || rowMouse.containsMouse
  readonly property var _borderSpec: Border.controlSpec(activeFocus ? "focus" : (_hot ? "hover-cursor" : "normal"), foreground, accent)

  color: Style.controlFill(activeFocus, _hot, foreground, accent)
  borderSpec: _borderSpec

  Behavior on color { ColorAnimation { duration: 100 } }

  MouseArea {
    id: rowMouse
    anchors.fill: parent
    hoverEnabled: true
    cursorShape: Qt.PointingHandCursor
    onEntered: root.hovered(true)
    onExited: root.hovered(false)
    onClicked: root.clicked()
  }

  RowLayout {
    id: rowContent
    anchors.left: parent.left
    anchors.right: parent.right
    anchors.verticalCenter: parent.verticalCenter
    anchors.leftMargin: root.borderLeft + Style.spacing.rowPaddingX
    anchors.rightMargin: root.borderRight + Style.spacing.rowPaddingX
    spacing: Style.space(10)

    Text {
      visible: root.iconText !== ""
      textFormat: Text.PlainText
      text: root.iconText
      color: root._hot ? root.accent : root.foreground
      font.family: root.fontFamily
      font.pixelSize: Style.font.heading
      Layout.alignment: Qt.AlignVCenter
    }

    ColumnLayout {
      Layout.fillWidth: true
      spacing: Style.space(2)

      Text {
        Layout.fillWidth: true
        textFormat: Text.PlainText
        text: root.title
        color: root.foreground
        font.family: root.fontFamily
        font.pixelSize: Style.font.subtitle
        font.bold: true
        elide: Text.ElideRight
      }

      Text {
        Layout.fillWidth: true
        visible: root.subtitle !== ""
        textFormat: Text.PlainText
        text: root.subtitle
        color: Qt.darker(root.foreground, 1.55)
        font.family: root.fontFamily
        font.pixelSize: Style.font.caption
        elide: Text.ElideRight
      }
    }

    Text {
      visible: root.valueText !== ""
      textFormat: Text.PlainText
      text: root.valueText
      color: root.valueUrgent ? root.urgent : (root.valueAccent ? root.accent : Qt.darker(root.foreground, 1.4))
      font.family: root.fontFamily
      font.pixelSize: Style.font.caption
      font.bold: root.valueAccent || root.valueUrgent
      elide: Text.ElideRight
      Layout.maximumWidth: Style.space(130)
      Layout.alignment: Qt.AlignVCenter
    }

    Text {
      visible: root.showChevron
      textFormat: Text.PlainText
      text: "󰅂"
      color: Qt.darker(root.foreground, 1.45)
      font.family: root.fontFamily
      font.pixelSize: Style.font.body
      Layout.alignment: Qt.AlignVCenter
    }
  }
}
