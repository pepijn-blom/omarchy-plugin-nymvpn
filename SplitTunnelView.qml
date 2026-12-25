import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Model.js" as Model

Item {
  id: root

  property var nym
  property var splitNames: []
  property bool splitEnabled: true
  property color foreground: Commons.Color.foreground
  property color accent: Commons.Color.accent
  property color urgent: Commons.Color.urgent
  property color dim: Qt.darker(foreground, 1.55)
  property string fontFamily: Style.font.family

  signal backRequested()
  signal toggleMasterRequested(bool enabled)
  signal addRuleRequested(string rule)
  signal removeRuleRequested(string rule)
  signal resetExclusionsRequested()
  signal focusCatcherRequested()

  readonly property bool editorActive: searchField.activeFocus
  readonly property int desiredHeight: Style.space(660)

  property bool infoOpen: false
  property string activeTab: "apps"
  property string searchQuery: ""
  property int cursorIndex: -1

  readonly property var catalog: Model.buildSplitCatalog(
    nym ? nym.desktopApps : [],
    nym ? nym.runningProcesses : [],
    splitNames,
    nym ? nym.splitAttached : [],
    nym ? nym.splitWrappers : []
  )

  readonly property var visibleItems: Model.filterSplitCatalog(catalog, activeTab, searchQuery)
  readonly property string quickAddRule: Model.canQuickAddSplitQuery(searchQuery, splitNames)
  readonly property int directCount: splitNames ? splitNames.length : 0
  readonly property var legacyRules: (nym && Array.isArray(nym.splitLegacyRules)) ? nym.splitLegacyRules : []
  readonly property var unmanagedExcluded: (nym && Array.isArray(nym.splitUnmanagedExcluded)) ? nym.splitUnmanagedExcluded : []
  readonly property bool needsReset: nym ? nym.splitMigrationNeedsReset === true : false

  function formatUnmanagedList() {
    var shown = []
    var maxItems = 3
    for (var i = 0; i < unmanagedExcluded.length && i < maxItems; i++) {
      var row = unmanagedExcluded[i]
      if (!row) continue
      if (row.name && row.name !== "") shown.push(row.name + " (PID " + row.pid + ")")
      else shown.push("PID " + row.pid)
    }
    if (shown.length === 0) return ""
    var suffix = unmanagedExcluded.length > maxItems ? ", +" + (unmanagedExcluded.length - maxItems) + " more" : ""
    return shown.join(", ") + suffix
  }

  function resetBannerBody() {
    var count = unmanagedExcluded.length
    var countText = count === 1 ? "1 process exclusion remains" : (count + " process exclusions remain")
    var parts = []
    if (legacyRules.length > 0) {
      parts.push("Dropped legacy rules (" + legacyRules.join(", ") + ").")
    }
    if (count > 0) {
      var detail = formatUnmanagedList()
      parts.push(countText + " active in NymVPN outside your saved rules" + (detail !== "" ? ": " + detail + "." : "."))
    } else if (needsReset) {
      parts.push("Previous split-tunnel state could not be verified against the daemon.")
    }
    if (root.splitEnabled && root.directCount > 0) {
      parts.push("Reset clears active daemon exclusions and reapplies saved path rules.")
    } else {
      parts.push("Reset clears active daemon exclusions to match this view.")
    }
    return parts.join(" ")
  }

  function resetView() {
    infoOpen = false
    activeTab = "apps"
    searchQuery = ""
    searchField.text = ""
    cursorIndex = -1
  }

  function focusSearch() {
    searchField.forceActiveFocus()
  }

  function clearSearch() {
    searchField.text = ""
    searchQuery = ""
    root.focusCatcherRequested()
  }

  function moveRow(dy) {
    if (visibleItems.length === 0) {
      cursorIndex = -1
      return
    }
    if (cursorIndex < 0) cursorIndex = 0
    else cursorIndex = Math.max(0, Math.min(visibleItems.length - 1, cursorIndex + dy))
    ensureCursorVisible()
  }

  function ensureCursorVisible() {
    if (cursorIndex < 0 || cursorIndex >= rowRepeater.count) return
    var item = rowRepeater.itemAt(cursorIndex)
    if (!item) return
    var topY = item.y
    var botY = item.y + item.height
    if (topY < listFlick.contentY) {
      listFlick.contentY = Math.max(0, topY - Style.space(8))
    } else if (botY > listFlick.contentY + listFlick.height) {
      listFlick.contentY = Math.min(Math.max(0, listFlick.contentHeight - listFlick.height), botY - listFlick.height + Style.space(8))
    }
  }

  function toggleRowItem(item, dir) {
    if (!item) return
    var wantDirect = dir === undefined ? !item.isDirect : (dir < 0)
    if (wantDirect === item.isDirect) return
    if (wantDirect) {
      if (item.canToggle === false || !item.toggleKey || String(item.toggleKey).charAt(0) !== "/") return
      root.addRuleRequested(item.toggleKey)
    } else {
      root.removeRuleRequested(item.key)
    }
  }

  function toggleCurrentRow(dir) {
    if (cursorIndex < 0 || cursorIndex >= visibleItems.length) return
    toggleRowItem(visibleItems[cursorIndex], dir)
  }

  function submitQuickAdd() {
    if (quickAddRule === "") return
    var target = quickAddRule
    searchField.text = ""
    searchQuery = ""
    root.addRuleRequested(target)
    root.focusCatcherRequested()
  }

  function rowStatusText(item) {
    if (!item) return ""
    if (item.isDirect) {
      if (!root.splitEnabled) return "Paused (split tunneling off)"
      if (item.attachedPids && item.attachedPids.length > 0) {
        return item.attachedPids.length + (item.attachedPids.length === 1 ? " process bypassed" : " processes bypassed")
      }
      if (item.hasWrapper) return "Bypass wrapper active"
      if (item.isRunning) return "Attaching…"
      return "Direct rule saved"
    }
    if (item.canToggle === false) {
      return "Executable path unresolved"
    }
    if (item.isRunning && item.runningPids) {
      return "Running (" + item.runningPids.length + ")"
    }
    return item.subtitle || ""
  }

  function showSectionHeader(idx) {
    if (idx < 0 || idx >= visibleItems.length) return false
    var item = visibleItems[idx]
    if (activeTab === "apps" && searchQuery.trim() === "") {
      if (item.isDirect) return idx === 0
      if (idx === 0) return true
      var prev = visibleItems[idx - 1]
      if (prev.isDirect) return true
      return prev.sectionLetter !== item.sectionLetter
    }
    return false
  }

  function sectionHeaderLabel(idx) {
    var item = visibleItems[idx]
    if (!item) return ""
    if (activeTab === "apps" && searchQuery.trim() === "" && item.isDirect) {
      return "DIRECT (" + directCount + ")"
    }
    return item.sectionLetter
  }

  onVisibleItemsChanged: {
    if (cursorIndex >= visibleItems.length) cursorIndex = visibleItems.length - 1
  }

  ColumnLayout {
    anchors.fill: parent
    spacing: Style.space(10)

    SubPageHeader {
      Layout.fillWidth: true
      title: "Split tunneling"
      rightIcon: "󰋼"
      rightTooltip: "How split tunneling works"
      rightActive: root.infoOpen
      foreground: root.foreground
      accent: root.accent
      fontFamily: root.fontFamily
      onBackClicked: root.backRequested()
      onRightClicked: root.infoOpen = !root.infoOpen
    }

    // Collapsible info card
    Item {
      Layout.fillWidth: true
      clip: true
      visible: height > 0
      Layout.preferredHeight: root.infoOpen ? infoCard.implicitHeight : 0
      opacity: root.infoOpen ? 1 : 0

      Behavior on Layout.preferredHeight { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
      Behavior on opacity { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }

      BorderSurface {
        id: infoCard
        width: parent.width
        implicitHeight: infoCol.implicitHeight + Style.space(20)
        radius: Style.cornerRadius
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
        borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

        ColumnLayout {
          id: infoCol
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.top: parent.top
          anchors.margins: Style.space(10)
          spacing: Style.space(6)

          Text {
            Layout.fillWidth: true
            textFormat: Text.PlainText
            text: "Direct vs. Via NymVPN"
            color: root.foreground
            font.family: root.fontFamily
            font.pixelSize: Style.font.subtitle
            font.bold: true
          }

          Text {
            Layout.fillWidth: true
            textFormat: Text.PlainText
            text: "All apps route via NymVPN by default. Switch an app to Direct to let its traffic bypass the tunnel over your normal connection."
            color: root.dim
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            wrapMode: Text.WordWrap
            lineHeight: 1.25
          }

          Text {
            Layout.fillWidth: true
            textFormat: Text.PlainText
            text: "Linux notes: split-tunnel rules accept only full executable paths (/…) so unrelated apps sharing a basename or runtime (such as Electron or Python) are never bypassed. Already-open sockets keep their old route until restart, and webapps share their browser's process."
            color: root.dim
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            wrapMode: Text.WordWrap
            lineHeight: 1.25
          }

          Row {
            Layout.alignment: Qt.AlignRight

            Button {
              text: "Got it"
              fontFamily: root.fontFamily
              fontSize: Style.font.caption
              foreground: root.foreground
              bordered: true
              onClicked: root.infoOpen = false
            }
          }
        }
      }
    }

    // Master toggle card (only on Screen 2)
    BorderSurface {
      Layout.fillWidth: true
      implicitHeight: masterCol.implicitHeight + Style.space(16)
      radius: Style.cornerRadius
      color: Style.controlFill(false, masterMouse.containsMouse, root.foreground, root.accent)
      borderSpec: Border.controlSpec(masterMouse.containsMouse ? "hover-cursor" : "normal", root.foreground, root.accent)

      MouseArea {
        id: masterMouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.toggleMasterRequested(!root.splitEnabled)
      }

      ColumnLayout {
        id: masterCol
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.leftMargin: parent.borderLeft + Style.spacing.rowPaddingX
        anchors.rightMargin: parent.borderRight + Style.spacing.rowPaddingX
        spacing: Style.space(4)

        RowLayout {
          Layout.fillWidth: true
          spacing: Style.space(8)

          Text {
            Layout.fillWidth: true
            textFormat: Text.PlainText
            text: "Enable split tunneling"
            color: root.foreground
            font.family: root.fontFamily
            font.pixelSize: Style.font.subtitle
            font.bold: true
            elide: Text.ElideRight
          }

          ToggleSwitch {
            checked: root.splitEnabled
            rounded: Style.cornerRadius > 0
            foreground: root.foreground
            accent: root.accent
            interactive: false
          }
        }

        Text {
          Layout.fillWidth: true
          textFormat: Text.PlainText
          text: root.splitEnabled
            ? "Excluded apps connect directly outside NymVPN."
            : "Paused — all traffic currently routes via NymVPN."
          color: root.splitEnabled ? root.urgent : root.dim
          font.family: root.fontFamily
          font.pixelSize: Style.font.caption
          wrapMode: Text.WordWrap
        }
      }
    }

    // Visible warning banner when legacy rules were dropped or external daemon exclusions remain active
    BorderSurface {
      visible: root.needsReset || root.unmanagedExcluded.length > 0
      Layout.fillWidth: true
      implicitHeight: resetBannerCol.implicitHeight + Style.space(16)
      radius: Style.cornerRadius
      color: Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, 0.14)
      borderSpec: Border.controlSpec("normal", root.foreground, root.urgent)

      ColumnLayout {
        id: resetBannerCol
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.leftMargin: parent.borderLeft + Style.spacing.rowPaddingX
        anchors.rightMargin: parent.borderRight + Style.spacing.rowPaddingX
        spacing: Style.space(6)

        Text {
          Layout.fillWidth: true
          textFormat: Text.PlainText
          text: root.legacyRules.length > 0 ? "Legacy exclusions need reset" : (root.needsReset ? "Daemon exclusions need reset" : "External exclusions active")
          color: root.foreground
          font.family: root.fontFamily
          font.pixelSize: Style.font.subtitle
          font.bold: true
        }

        Text {
          Layout.fillWidth: true
          textFormat: Text.PlainText
          text: root.resetBannerBody()
          color: root.dim
          font.family: root.fontFamily
          font.pixelSize: Style.font.caption
          wrapMode: Text.WordWrap
          lineHeight: 1.25
        }

        Row {
          Layout.alignment: Qt.AlignRight

          Button {
            text: (nym && nym.splitSyncing) ? "Resetting…" : "Reset exclusions"
            enabled: !(nym && nym.splitSyncing)
            fontFamily: root.fontFamily
            fontSize: Style.font.caption
            foreground: root.foreground
            bordered: true
            onClicked: root.resetExclusionsRequested()
          }
        }
      }
    }

    // Search + tabs
    ColumnLayout {
      Layout.fillWidth: true
      spacing: Style.space(6)

      TextField {
        id: searchField
        Layout.fillWidth: true
        placeholderText: "Search apps or enter executable path ( / )"
        font.family: root.fontFamily
        font.pixelSize: Style.font.bodySmall
        foreground: root.foreground
        onTextChanged: root.searchQuery = text
        onAccepted: root.submitQuickAdd()
        Keys.onEscapePressed: root.clearSearch()
      }

      ButtonGroup {
        Layout.fillWidth: true
        foreground: root.foreground
        fontFamily: root.fontFamily
        focusable: false
        value: root.activeTab
        options: [
          { value: "apps", label: "Apps", tooltip: "Installed apps and saved rules" },
          { value: "direct", label: "Direct (" + root.directCount + ")", tooltip: "Excluded apps bypassing NymVPN" },
          { value: "running", label: "Running", tooltip: "Currently active processes" }
        ]
        onChanged: function(val) {
          root.activeTab = val
          root.cursorIndex = -1
        }
      }

      // Quick-add custom binary/path row
      BorderSurface {
        visible: root.quickAddRule !== ""
        Layout.fillWidth: true
        implicitHeight: quickRow.implicitHeight + Style.space(12)
        radius: Style.cornerRadius
        color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.14)
        borderSpec: Border.controlSpec(quickMouse.containsMouse ? "hover-cursor" : "normal", root.foreground, root.accent)

        MouseArea {
          id: quickMouse
          anchors.fill: parent
          hoverEnabled: true
          cursorShape: Qt.PointingHandCursor
          onClicked: root.submitQuickAdd()
        }

        RowLayout {
          id: quickRow
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.verticalCenter: parent.verticalCenter
          anchors.leftMargin: Style.space(10)
          anchors.rightMargin: Style.space(10)
          spacing: Style.space(8)

          Text {
            text: "󰐕"
            color: root.accent
            font.family: root.fontFamily
            font.pixelSize: Style.font.body
          }

          Text {
            Layout.fillWidth: true
            textFormat: Text.PlainText
            text: "Exclude executable \"" + root.quickAddRule + "\""
            color: root.foreground
            font.family: root.fontFamily
            font.pixelSize: Style.font.bodySmall
            font.bold: true
            elide: Text.ElideRight
          }

          Text {
            textFormat: Text.PlainText
            text: "Enter"
            color: root.dim
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
          }
        }
      }
    }

    // Scrollable catalog list
    Flickable {
      id: listFlick
      Layout.fillWidth: true
      Layout.fillHeight: true
      contentWidth: width
      contentHeight: listColumn.implicitHeight
      clip: true
      boundsBehavior: Flickable.StopAtBounds
      flickableDirection: Flickable.VerticalFlick
      opacity: root.splitEnabled ? 1.0 : 0.6
      ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

      Behavior on opacity { NumberAnimation { duration: 150 } }

      Column {
        id: listColumn
        width: listFlick.width
        spacing: Style.space(6)

        Text {
          visible: root.visibleItems.length === 0
          width: parent.width
          topPadding: Style.space(20)
          horizontalAlignment: Text.AlignHCenter
          textFormat: Text.PlainText
          text: root.searchQuery.trim() !== ""
            ? (root.quickAddRule !== "" ? "No listed match — press Enter to add custom rule" : "No matching apps or processes")
            : (root.activeTab === "direct" ? "No apps set to Direct" : "No items available")
          color: root.dim
          font.family: root.fontFamily
          font.pixelSize: Style.font.bodySmall
          wrapMode: Text.WordWrap
        }

        Repeater {
          id: rowRepeater
          model: root.visibleItems.length

          Column {
            id: entryDelegate
            readonly property var itemData: (index >= 0 && index < root.visibleItems.length) ? root.visibleItems[index] : null
            readonly property bool isHot: itemData !== null && (root.cursorIndex === index || itemMouse.containsMouse)

            visible: itemData !== null
            width: listColumn.width
            spacing: Style.space(4)

            Text {
              visible: entryDelegate.itemData !== null && root.showSectionHeader(index)
              width: parent.width
              topPadding: index === 0 ? 0 : Style.space(6)
              textFormat: Text.PlainText
              text: entryDelegate.itemData !== null ? root.sectionHeaderLabel(index) : ""
              color: root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              font.bold: true
            }

            BorderSurface {
              width: parent.width
              implicitHeight: appRow.implicitHeight + Style.space(12)
              radius: Style.cornerRadius
              color: Style.controlFill(false, entryDelegate.isHot, root.foreground, root.accent)
              borderSpec: Border.controlSpec(entryDelegate.isHot ? "hover-cursor" : "normal", root.foreground, root.accent)

              MouseArea {
                id: itemMouse
                anchors.fill: parent
                hoverEnabled: true
                enabled: entryDelegate.itemData !== null && (entryDelegate.itemData.isDirect || entryDelegate.itemData.canToggle !== false)
                cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                onEntered: root.cursorIndex = index
                onClicked: if (entryDelegate.itemData) root.toggleRowItem(entryDelegate.itemData)
              }

              RowLayout {
                id: appRow
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                anchors.leftMargin: Style.space(8)
                anchors.rightMargin: Style.space(8)
                spacing: Style.space(8)

                // App icon or monogram
                Item {
                  width: Style.space(26)
                  height: Style.space(26)
                  Layout.alignment: Qt.AlignVCenter

                  Image {
                    id: appIconImg
                    anchors.fill: parent
                    source: {
                      var ic = entryDelegate.itemData ? String(entryDelegate.itemData.icon || "") : ""
                      if (ic === "") return ""
                      return ic.charAt(0) === "/" ? ("file://" + ic) : Quickshell.iconPath(ic, true)
                    }
                    sourceSize.width: Style.space(26)
                    sourceSize.height: Style.space(26)
                    fillMode: Image.PreserveAspectFit
                    asynchronous: true
                    smooth: true
                    visible: status === Image.Ready
                  }

                  Rectangle {
                    anchors.fill: parent
                    radius: Style.cornerRadius > 0 ? Math.min(width / 2, Style.space(6)) : 0
                    color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.1)
                    visible: appIconImg.status !== Image.Ready

                    Text {
                      anchors.centerIn: parent
                      textFormat: Text.PlainText
                      text: entryDelegate.itemData && entryDelegate.itemData.label ? entryDelegate.itemData.label.charAt(0).toUpperCase() : "?"
                      color: root.foreground
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                      font.bold: true
                    }
                  }
                }

                ColumnLayout {
                  Layout.fillWidth: true
                  spacing: Style.space(1)

                  Text {
                    Layout.fillWidth: true
                    textFormat: Text.PlainText
                    text: entryDelegate.itemData ? entryDelegate.itemData.label : ""
                    color: root.foreground
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.bodySmall
                    font.bold: entryDelegate.itemData ? entryDelegate.itemData.isDirect : false
                    elide: Text.ElideRight
                  }

                  Text {
                    Layout.fillWidth: true
                    textFormat: Text.PlainText
                    text: root.rowStatusText(entryDelegate.itemData)
                    color: (entryDelegate.itemData && entryDelegate.itemData.isDirect && root.splitEnabled) ? root.accent : root.dim
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.caption
                    elide: Text.ElideRight
                  }
                }

                // 2-state [ Direct | Via NymVPN ] segmented pill
                Rectangle {
                  id: pillBox
                  readonly property bool isDirect: entryDelegate.itemData ? entryDelegate.itemData.isDirect : false
                  readonly property bool canEnableDirect: entryDelegate.itemData ? entryDelegate.itemData.canToggle !== false : false
                  Layout.alignment: Qt.AlignVCenter
                  implicitWidth: pillRow.implicitWidth + Style.space(4)
                  implicitHeight: Style.space(26)
                  radius: Style.cornerRadius > 0 ? Math.min(height / 2, Style.space(12)) : 0
                  color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.08)
                  border.width: 1
                  border.color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.16)

                  Row {
                    id: pillRow
                    anchors.centerIn: parent
                    spacing: Style.space(2)

                    Rectangle {
                      width: directLbl.implicitWidth + Style.space(12)
                      height: Style.space(22)
                      radius: pillBox.radius > 0 ? Math.max(2, pillBox.radius - 2) : 0
                      opacity: (pillBox.isDirect || pillBox.canEnableDirect) ? 1.0 : 0.35
                      color: pillBox.isDirect
                        ? Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, 0.24)
                        : "transparent"
                      border.width: pillBox.isDirect ? 1 : 0
                      border.color: Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, 0.65)

                      Text {
                        id: directLbl
                        anchors.centerIn: parent
                        textFormat: Text.PlainText
                        text: "Direct"
                        color: pillBox.isDirect ? root.foreground : root.dim
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.caption
                        font.bold: pillBox.isDirect
                      }

                      MouseArea {
                        anchors.fill: parent
                        enabled: pillBox.isDirect || pillBox.canEnableDirect
                        cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                        onClicked: function(mouse) {
                          mouse.accepted = true
                          if (entryDelegate.itemData) root.toggleRowItem(entryDelegate.itemData, -1)
                        }
                      }
                    }

                    Rectangle {
                      width: vpnLbl.implicitWidth + Style.space(12)
                      height: Style.space(22)
                      radius: pillBox.radius > 0 ? Math.max(2, pillBox.radius - 2) : 0
                      color: !pillBox.isDirect
                        ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
                        : "transparent"
                      border.width: !pillBox.isDirect ? 1 : 0
                      border.color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.6)

                      Text {
                        id: vpnLbl
                        anchors.centerIn: parent
                        textFormat: Text.PlainText
                        text: "Via NymVPN"
                        color: !pillBox.isDirect ? root.foreground : root.dim
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.caption
                        font.bold: !pillBox.isDirect
                      }

                      MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: function(mouse) {
                          mouse.accepted = true
                          if (entryDelegate.itemData) root.toggleRowItem(entryDelegate.itemData, 1)
                        }
                      }
                    }
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
