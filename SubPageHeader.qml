import QtQuick
import QtQuick.Layouts
import qs.Commons
import qs.Commons as Commons
import qs.Ui

Item {
  id: root

  property string title: ""
  property string rightIcon: ""
  property string rightTooltip: ""
  property bool rightActive: false
  property bool rightBusy: false
  property color foreground: Commons.Color.foreground
  property color accent: Commons.Color.accent
  property string fontFamily: Style.font.family

  signal backClicked()
  signal rightClicked()

  implicitHeight: headerRow.implicitHeight + Style.space(10)
  width: parent ? parent.width : Style.space(360)

  Column {
    anchors.fill: parent
    spacing: Style.space(8)

    RowLayout {
      id: headerRow
      width: parent.width
      spacing: Style.space(8)

      PanelActionButton {
        id: backBtn
        iconText: "󰁍"
        tooltipText: "Back (Esc)"
        foreground: root.foreground
        hoverColor: root.accent
        fontFamily: root.fontFamily
        onClicked: root.backClicked()
      }

      Text {
        Layout.fillWidth: true
        textFormat: Text.PlainText
        text: root.title
        color: root.foreground
        font.family: root.fontFamily
        font.pixelSize: Style.font.heading
        font.bold: true
        horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideRight
      }

      Item {
        width: backBtn.width
        height: backBtn.height

        PanelActionButton {
          anchors.centerIn: parent
          visible: root.rightIcon !== ""
          iconText: root.rightIcon
          tooltipText: root.rightTooltip
          foreground: root.rightActive ? root.accent : root.foreground
          hoverColor: root.accent
          fontFamily: root.fontFamily
          enabled: !root.rightBusy
          opacity: root.rightBusy ? 0.5 : 1.0
          onClicked: root.rightClicked()
        }
      }
    }

    Rectangle {
      width: parent.width
      height: 1
      color: root.foreground
      opacity: 0.12
    }
  }
}
