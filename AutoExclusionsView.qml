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
  property var excludedContinents: []
  property var excludedCountries: []
  property color foreground: Commons.Color.foreground
  property color accent: Commons.Color.accent
  property color urgent: Commons.Color.urgent
  property color warningColor: Commons.Color.warning
  property color dim: Qt.darker(foreground, 1.55)
  property string fontFamily: Style.font.family

  signal backRequested()
  signal exclusionsChanged(var continents, var countries)
  signal rerollRequested()
  signal focusCatcherRequested()

  readonly property bool editorActive: searchField.activeFocus
  readonly property int desiredHeight: Style.space(660)

  property bool infoOpen: false
  property string activeTab: "continents"
  property string searchQuery: ""
  property string continentFilter: ""
  property int cursorIndex: -1

  readonly property var availableCountries: {
    var byCode = {}
    var merged = []
    function ingest(list) {
      if (!Array.isArray(list)) return
      for (var i = 0; i < list.length; i++) {
        var row = list[i]
        if (!row || !row.code) continue
        var code = String(row.code).toUpperCase()
        if (!byCode[code]) {
          var copy = {
            code: code,
            name: String(row.name || code),
            count: Number(row.count || 0),
            highCount: Number(row.highCount || 0)
          }
          byCode[code] = copy
          merged.push(copy)
        } else {
          byCode[code].count = Math.max(byCode[code].count, Number(row.count || 0))
          byCode[code].highCount = Math.max(byCode[code].highCount, Number(row.highCount || 0))
        }
      }
    }
    if (nym) {
      ingest(nym.exitCountries)
      ingest(nym.entryCountries)
    }
    return merged
  }

  readonly property var catalog: Model.buildExclusionCatalog(
    availableCountries,
    excludedContinents,
    excludedCountries
  )

  readonly property var visibleItems: Model.filterExclusionCatalog(
    catalog,
    activeTab,
    searchQuery,
    activeTab === "countries" ? continentFilter : ""
  )

  readonly property var eligibility: Model.countEligibility(
    availableCountries,
    excludedContinents,
    excludedCountries
  )

  readonly property bool hasExclusions:
    (excludedContinents && excludedContinents.length > 0) ||
    (excludedCountries && excludedCountries.length > 0)

  readonly property bool anyAutoCustomActive: nym ? (nym.entryAutoCustom || nym.exitAutoCustom) : false
  readonly property string conflictReason: nym ? nym.customAutoConflictReason() : ""
  readonly property string userCountryCode: nym ? String(nym.userCountry || "") : ""
  readonly property bool userCountryExcluded: {
    if (userCountryCode === "") return false
    var set = Model.effectiveExcludedSet(excludedContinents, excludedCountries, availableCountries)
    return !!set[userCountryCode]
  }

  readonly property int excludedTabCount: {
    var rows = catalog && Array.isArray(catalog.countries) ? catalog.countries : []
    var n = 0
    for (var i = 0; i < rows.length; i++) {
      if (rows[i] && rows[i].excluded) n++
    }
    return n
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
    var wantExcluded = dir === undefined ? !item.excluded : (dir < 0)
    if (item.kind === "continent") {
      if (dir === undefined) {
        var toggledCont = Model.toggleContinentExclusion(
          excludedContinents,
          excludedCountries,
          item.id,
          availableCountries
        )
        root.exclusionsChanged(toggledCont.continents, toggledCont.countries)
        return
      }
      if (wantExcluded && item.excluded) return
      if (!wantExcluded && !item.excluded && !item.partial) return
      var nextCont = Model.setContinentExclusion(
        excludedContinents,
        excludedCountries,
        item.id,
        wantExcluded,
        availableCountries
      )
      root.exclusionsChanged(nextCont.continents, nextCont.countries)
      return
    }
    if (wantExcluded === item.excluded) return
    var nextCountry = Model.toggleCountryExclusion(
      excludedContinents,
      excludedCountries,
      item.code,
      availableCountries
    )
    root.exclusionsChanged(nextCountry.continents, nextCountry.countries)
  }

  function toggleCurrentRow(dir) {
    if (cursorIndex < 0 || cursorIndex >= visibleItems.length) return
    toggleRowItem(visibleItems[cursorIndex], dir)
  }

  function togglePreset(presetId) {
    var next = Model.togglePresetExclusion(
      excludedContinents,
      excludedCountries,
      presetId,
      availableCountries
    )
    root.exclusionsChanged(next.continents, next.countries)
  }

  function toggleUserCountry() {
    if (userCountryCode === "") return
    var next = Model.toggleCountryExclusion(
      excludedContinents,
      excludedCountries,
      userCountryCode,
      availableCountries
    )
    root.exclusionsChanged(next.continents, next.countries)
  }

  function clearAll() {
    continentFilter = ""
    root.exclusionsChanged([], [])
  }

  function browseContinent(continentId) {
    continentFilter = continentId
    activeTab = "countries"
    cursorIndex = -1
    listFlick.contentY = 0
  }

  function presetTooltipText(preset, pState) {
    var line = preset.shortDesc
    if (pState.availableCodes && pState.availableCodes.length > 0) {
      var shown = pState.availableCodes.slice(0, 12).join(", ")
      if (pState.availableCodes.length > 12) shown += " +" + (pState.availableCodes.length - 12)
      line += "\nActive NymVPN countries (" + pState.availableExcludedCount + "/" + pState.availableTotalCount + " excluded): " + shown
    } else {
      line += "\nCovers " + pState.totalCount + " countries (" + pState.excludedCount + " excluded)"
    }
    return line
  }

  onVisibleItemsChanged: {
    if (cursorIndex >= visibleItems.length) cursorIndex = visibleItems.length - 1
  }

  ColumnLayout {
    anchors.fill: parent
    spacing: Style.space(8)

    SubPageHeader {
      Layout.fillWidth: true
      title: "Auto exclusions"
      rightIcon: "󰋼"
      rightTooltip: "How Auto exclusions work"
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

      Behavior on Layout.preferredHeight { NumberAnimation { duration: Style.duration(160); easing.type: Easing.OutCubic } }
      Behavior on opacity { NumberAnimation { duration: Style.duration(140); easing.type: Easing.OutCubic } }

      BorderSurface {
        id: infoCard
        width: parent.width
        implicitHeight: infoCol.implicitHeight + Style.space(18)
        radius: Style.cornerRadius
        color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.06)
        borderSpec: Border.controlSpec("normal", root.foreground, root.accent)

        ColumnLayout {
          id: infoCol
          anchors.left: parent.left
          anchors.right: parent.right
          anchors.top: parent.top
          anchors.margins: Style.space(9)
          spacing: Style.space(5)

          Text {
            Layout.fillWidth: true
            textFormat: Text.PlainText
            text: "Auto · Custom exclusions"
            color: root.foreground
            font.family: root.fontFamily
            font.pixelSize: Style.font.subtitle
            font.bold: true
          }

          Text {
            Layout.fillWidth: true
            textFormat: Text.PlainText
            text: "When Entry or Exit is set to Auto · Custom exclusions, the plugin picks a random High-performance country outside your exclusion list (keeping Entry and Exit different with zero external IP/GeoIP probes)."
            color: root.dim
            font.family: root.fontFamily
            font.pixelSize: Style.font.caption
            wrapMode: Text.WordWrap
            lineHeight: 1.25
          }

          Text {
            Layout.fillWidth: true
            textFormat: Text.PlainText
            text: "This controls VPN gateway selection—separate from Settings → Geo-exclusion, which bypasses destination traffic."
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

    // Eligibility summary & quick actions
    BorderSurface {
      readonly property bool zeroEligible: root.eligibility.total > 0 && root.eligibility.eligible === 0
      readonly property bool singleHopWarn: root.eligibility.eligible === 1 && nym && nym.entryAutoCustom && nym.exitAutoCustom
      Layout.fillWidth: true
      implicitHeight: summaryCol.implicitHeight + Style.space(14)
      radius: Style.cornerRadius
      color: zeroEligible
        ? Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, 0.14)
        : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.05)
      borderSpec: Border.controlSpec("normal", root.foreground, zeroEligible ? root.urgent : root.accent)

      ColumnLayout {
        id: summaryCol
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.leftMargin: Style.space(10)
        anchors.rightMargin: Style.space(10)
        spacing: Style.space(6)

        RowLayout {
          Layout.fillWidth: true
          spacing: Style.space(6)

          ColumnLayout {
            Layout.fillWidth: true
            spacing: Style.space(2)

            Text {
              Layout.fillWidth: true
              textFormat: Text.PlainText
              text: root.eligibility.total === 0
                ? "Loading gateway countries…"
                : (root.eligibility.eligible === 0
                  ? "0 eligible countries — relax exclusions"
                  : (root.eligibility.eligible + " of " + root.eligibility.total + " countries eligible"))
              color: (root.eligibility.total > 0 && root.eligibility.eligible === 0) ? root.urgent : root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.bodySmall
              font.bold: true
              elide: Text.ElideRight
            }

            Text {
              Layout.fillWidth: true
              textFormat: Text.PlainText
              text: {
                if (root.eligibility.total === 0) return "Shared by Entry & Exit when set to Auto (Custom)"
                if (root.eligibility.eligible === 1 && nym && nym.entryAutoCustom && nym.exitAutoCustom) {
                  return "Only 1 country left — Entry & Exit will share it"
                }
                var modeLbl = (nym && !nym.twoHop) ? "Mixnet" : "Fast"
                return root.eligibility.highEligible + " High-score · " + root.eligibility.excluded + " excluded (" + modeLbl + ")"
              }
              color: (root.eligibility.eligible === 1 && nym && nym.entryAutoCustom && nym.exitAutoCustom) ? root.urgent : root.dim
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              elide: Text.ElideRight
            }
          }

          Button {
            visible: root.anyAutoCustomActive && root.eligibility.eligible > 0
            text: "Re-roll"
            iconText: "󰑐"
            fontFamily: root.fontFamily
            fontSize: Style.font.caption
            foreground: root.foreground
            bordered: true
            onClicked: root.rerollRequested()
          }

          Button {
            visible: root.hasExclusions
            text: "Clear"
            fontFamily: root.fontFamily
            fontSize: Style.font.caption
            foreground: root.dim
            bordered: true
            onClicked: root.clearAll()
          }
        }
      }
    }

    // Non-disruptive connected conflict banner
    BorderSurface {
      visible: root.conflictReason !== ""
      Layout.fillWidth: true
      implicitHeight: conflictRow.implicitHeight + Style.space(12)
      radius: Style.cornerRadius
      color: Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, 0.14)
      borderSpec: Border.controlSpec("normal", root.foreground, root.urgent)

      RowLayout {
        id: conflictRow
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        anchors.leftMargin: Style.space(10)
        anchors.rightMargin: Style.space(10)
        spacing: Style.space(8)

        Text {
          Layout.fillWidth: true
          textFormat: Text.PlainText
          text: root.conflictReason
          color: root.foreground
          font.family: root.fontFamily
          font.pixelSize: Style.font.caption
          font.bold: true
          wrapMode: Text.WordWrap
        }

        Button {
          text: "Apply & Re-roll"
          enabled: root.eligibility.eligible > 0
          fontFamily: root.fontFamily
          fontSize: Style.font.caption
          foreground: root.urgent
          bordered: true
          onClicked: root.rerollRequested()
        }
      }
    }

    // Quick-exclude risk preset buttons
    ColumnLayout {
      Layout.fillWidth: true
      spacing: Style.space(6)

      PanelSectionHeader {
        text: "QUICK EXCLUDE PRESETS"
        foreground: root.foreground
        fontFamily: root.fontFamily
      }

      Flow {
        Layout.fillWidth: true
        spacing: Style.space(6)

        // Dynamic quick-exclude button for the user's own country
        Rectangle {
          id: userCountryChip
          visible: root.userCountryCode !== ""
          readonly property bool isExcluded: root.userCountryExcluded

          width: userChipRow.implicitWidth + Style.space(16)
          height: Style.space(26)
          radius: Style.cornerRadius > 0 ? Math.min(height / 2, Style.space(7)) : 0
          color: isExcluded
            ? Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, userChipMouse.containsMouse ? 0.30 : 0.22)
            : Qt.rgba(root.warningColor.r, root.warningColor.g, root.warningColor.b, userChipMouse.containsMouse ? 0.22 : 0.13)
          border.width: 1
          border.color: isExcluded
            ? Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, 0.72)
            : Qt.rgba(root.warningColor.r, root.warningColor.g, root.warningColor.b, userChipMouse.containsMouse ? 0.8 : 0.55)

          Behavior on color { ColorAnimation { duration: Style.duration(120) } }

          Row {
            id: userChipRow
            anchors.centerIn: parent
            spacing: Style.space(5)

            Text {
              anchors.verticalCenter: parent.verticalCenter
              textFormat: Text.PlainText
              text: userCountryChip.isExcluded ? "󰅙" : "󰀪"
              color: userCountryChip.isExcluded ? root.urgent : root.warningColor
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
            }

            Text {
              anchors.verticalCenter: parent.verticalCenter
              textFormat: Text.PlainText
              text: "Your Country (" + root.userCountryCode + ")"
              color: root.foreground
              font.family: root.fontFamily
              font.pixelSize: Style.font.caption
              font.bold: true
            }
          }

          MouseArea {
            id: userChipMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.toggleUserCountry()
          }

          PanelToolTip {
            visible: userChipMouse.containsMouse
            text: userCountryChip.isExcluded
              ? ("Your country (" + root.userCountryCode + ") is excluded from Auto · Custom. Click to allow.")
              : ("Exclude your country (" + root.userCountryCode + ") from Auto · Custom selection.")
            fontFamily: root.fontFamily
          }
        }

        Repeater {
          model: Model.EXCLUSION_PRESETS

          Rectangle {
            id: presetChip
            required property var modelData
            readonly property var pState: Model.presetExclusionState(
              modelData.id,
              root.excludedContinents,
              root.excludedCountries,
              root.availableCountries
            )
            readonly property bool isAll: pState.state === "all"
            readonly property bool isPartial: pState.state === "partial"

            width: chipRow.implicitWidth + Style.space(16)
            height: Style.space(26)
            radius: Style.cornerRadius > 0 ? Math.min(height / 2, Style.space(7)) : 0
            color: isAll
              ? Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, presetMouse.containsMouse ? 0.30 : 0.22)
              : (isPartial
                ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, presetMouse.containsMouse ? 0.22 : 0.14)
                : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, presetMouse.containsMouse ? 0.13 : 0.06))
            border.width: 1
            border.color: isAll
              ? Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, 0.72)
              : (isPartial
                ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.6)
                : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, presetMouse.containsMouse ? 0.35 : 0.18))

            Behavior on color { ColorAnimation { duration: Style.duration(120) } }

            Row {
              id: chipRow
              anchors.centerIn: parent
              spacing: Style.space(5)

              Text {
                visible: presetChip.isAll
                anchors.verticalCenter: parent.verticalCenter
                textFormat: Text.PlainText
                text: "󰅙"
                color: root.urgent
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
              }

              Text {
                anchors.verticalCenter: parent.verticalCenter
                textFormat: Text.PlainText
                text: presetChip.modelData.label
                color: (presetChip.isAll || presetChip.isPartial) ? root.foreground : root.dim
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
                font.bold: presetChip.isAll || presetChip.isPartial
              }

              Text {
                visible: presetChip.isPartial
                anchors.verticalCenter: parent.verticalCenter
                textFormat: Text.PlainText
                text: presetChip.pState.excludedCount + "/" + presetChip.pState.totalCount
                color: root.accent
                font.family: root.fontFamily
                font.pixelSize: Style.font.caption
              }
            }

            MouseArea {
              id: presetMouse
              anchors.fill: parent
              hoverEnabled: true
              cursorShape: Qt.PointingHandCursor
              onClicked: root.togglePreset(presetChip.modelData.id)
            }

            PanelToolTip {
              visible: presetMouse.containsMouse
              text: root.presetTooltipText(presetChip.modelData, presetChip.pState)
              fontFamily: root.fontFamily
            }
          }
        }
      }
    }

    // Search + in-page tabs
    ColumnLayout {
      Layout.fillWidth: true
      spacing: Style.space(6)

      TextField {
        id: searchField
        Layout.fillWidth: true
        placeholderText: "Search countries, ISO codes, or continents ( / )"
        font.family: root.fontFamily
        font.pixelSize: Style.font.bodySmall
        foreground: root.foreground
        onTextChanged: root.searchQuery = text
        Keys.onEscapePressed: root.clearSearch()
      }

      ButtonGroup {
        Layout.fillWidth: true
        foreground: root.foreground
        fontFamily: root.fontFamily
        focusable: false
        value: root.activeTab
        options: [
          { value: "continents", label: "Continents", tooltip: "Exclude or allow whole continents" },
          { value: "countries", label: "Countries", tooltip: "Browse and toggle individual countries" },
          { value: "excluded", label: "Excluded (" + root.excludedTabCount + ")", tooltip: "Inspect all currently excluded countries" }
        ]
        onChanged: function(val) {
          root.activeTab = val
          if (val !== "countries") root.continentFilter = ""
          root.cursorIndex = -1
          listFlick.contentY = 0
        }
      }

      // Active continent filter badge (when drilling into a continent from Continents tab)
      RowLayout {
        visible: root.activeTab === "countries" && root.continentFilter !== ""
        Layout.fillWidth: true
        spacing: Style.space(6)

        Text {
          Layout.fillWidth: true
          textFormat: Text.PlainText
          text: "Filtered by " + Model.continentLabel(root.continentFilter)
          color: root.accent
          font.family: root.fontFamily
          font.pixelSize: Style.font.caption
          font.bold: true
          elide: Text.ElideRight
        }

        Button {
          text: "Show all"
          fontFamily: root.fontFamily
          fontSize: Style.font.caption
          foreground: root.dim
          bordered: true
          onClicked: root.continentFilter = ""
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
      ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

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
            ? "No matching countries or continents"
            : (root.activeTab === "excluded"
              ? "No countries excluded yet"
              : "No countries available")
          color: root.dim
          font.family: root.fontFamily
          font.pixelSize: Style.font.bodySmall
          wrapMode: Text.WordWrap
        }

        Repeater {
          id: rowRepeater
          model: root.visibleItems.length

          BorderSurface {
            id: entryDelegate
            readonly property var itemData: (index >= 0 && index < root.visibleItems.length) ? root.visibleItems[index] : null
            readonly property bool isHot: itemData !== null && (root.cursorIndex === index || itemMouse.containsMouse)
            readonly property bool isContinent: itemData !== null && itemData.kind === "continent"

            visible: itemData !== null
            width: listColumn.width
            implicitHeight: rowLayout.implicitHeight + Style.space(12)
            radius: Style.cornerRadius
            color: Style.controlFill(false, isHot, root.foreground, root.accent)
            borderSpec: Border.controlSpec(isHot ? "hover-cursor" : "normal", root.foreground, root.accent)

            MouseArea {
              id: itemMouse
              anchors.fill: parent
              hoverEnabled: true
              cursorShape: Qt.PointingHandCursor
              onEntered: root.cursorIndex = index
              onClicked: if (entryDelegate.itemData) root.toggleRowItem(entryDelegate.itemData)
            }

            RowLayout {
              id: rowLayout
              anchors.left: parent.left
              anchors.right: parent.right
              anchors.verticalCenter: parent.verticalCenter
              anchors.leftMargin: Style.space(8)
              anchors.rightMargin: Style.space(8)
              spacing: Style.space(8)

              // Leading ISO badge or continent globe icon
              Rectangle {
                width: Style.space(28)
                height: Style.space(24)
                Layout.alignment: Qt.AlignVCenter
                radius: Style.cornerRadius > 0 ? Style.space(5) : 0
                color: (entryDelegate.itemData && entryDelegate.itemData.excluded)
                  ? Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, 0.2)
                  : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.08)

                Text {
                  anchors.centerIn: parent
                  textFormat: Text.PlainText
                  text: entryDelegate.itemData
                    ? (entryDelegate.isContinent ? "󰖟" : entryDelegate.itemData.code)
                    : ""
                  color: (entryDelegate.itemData && entryDelegate.itemData.excluded) ? root.urgent : root.foreground
                  font.family: root.fontFamily
                  font.pixelSize: entryDelegate.isContinent ? Style.font.body : Style.font.caption
                  font.bold: !entryDelegate.isContinent
                }
              }

              ColumnLayout {
                Layout.fillWidth: true
                spacing: Style.space(1)

                Text {
                  Layout.fillWidth: true
                  textFormat: Text.PlainText
                  text: entryDelegate.itemData
                    ? (entryDelegate.isContinent ? entryDelegate.itemData.label : entryDelegate.itemData.name)
                    : ""
                  color: root.foreground
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.bodySmall
                  font.bold: entryDelegate.itemData ? (entryDelegate.itemData.excluded || entryDelegate.itemData.partial === true) : false
                  elide: Text.ElideRight
                }

                Text {
                  Layout.fillWidth: true
                  textFormat: Text.PlainText
                  text: {
                    var d = entryDelegate.itemData
                    if (!d) return ""
                    if (entryDelegate.isContinent) {
                      if (d.availableCount === 0) return d.excluded ? "Excluded · 0 active gateways" : "0 active gateways"
                      return d.excludedAvailableCount + " / " + d.availableCount + " excluded · " + d.gatewayCount + " gw"
                    }
                    var isHome = nym && nym.userCountry !== "" && d.code === nym.userCountry
                    var homeTag = isHome ? " · Your country" : ""
                    if (!d.available) return d.continentLabel + homeTag + " · No active gateways"
                    var gw = d.count + " gw" + (d.highCount > 0 ? (" · " + d.highCount + " High") : "")
                    return d.continentLabel + " · " + gw + homeTag
                  }
                  color: {
                    var d = entryDelegate.itemData
                    if (!d) return root.dim
                    if (d.excluded) return root.urgent
                    if (!entryDelegate.isContinent && nym && nym.userCountry !== "" && d.code === nym.userCountry) return root.warningColor
                    if (d.partial === true) return root.accent
                    return root.dim
                  }
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.caption
                  elide: Text.ElideRight
                }
              }

              // Browse countries in this continent button (Continents tab only)
              PanelActionButton {
                visible: entryDelegate.isContinent && entryDelegate.itemData && entryDelegate.itemData.availableCount > 0
                Layout.alignment: Qt.AlignVCenter
                iconText: "󰅂"
                tooltipText: entryDelegate.itemData ? ("Browse " + entryDelegate.itemData.label + " countries") : ""
                foreground: root.dim
                hoverColor: root.accent
                fontFamily: root.fontFamily
                onClicked: if (entryDelegate.itemData) root.browseContinent(entryDelegate.itemData.id)
              }

              // 2-state [ Excluded | Allowed ] segmented pill
              Rectangle {
                id: pillBox
                readonly property bool isExcluded: entryDelegate.itemData ? entryDelegate.itemData.excluded === true : false
                readonly property bool isPartial: entryDelegate.itemData ? entryDelegate.itemData.partial === true : false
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
                    width: exLbl.implicitWidth + Style.space(10)
                    height: Style.space(22)
                    radius: pillBox.radius > 0 ? Math.max(2, pillBox.radius - 2) : 0
                    color: pillBox.isExcluded
                      ? Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, 0.24)
                      : (pillBox.isPartial ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.14) : "transparent")
                    border.width: (pillBox.isExcluded || pillBox.isPartial) ? 1 : 0
                    border.color: pillBox.isExcluded
                      ? Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, 0.65)
                      : Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.55)

                    Text {
                      id: exLbl
                      anchors.centerIn: parent
                      textFormat: Text.PlainText
                      text: pillBox.isPartial ? "Partial" : "Exclude"
                      color: (pillBox.isExcluded || pillBox.isPartial) ? root.foreground : root.dim
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                      font.bold: pillBox.isExcluded || pillBox.isPartial
                    }

                    MouseArea {
                      anchors.fill: parent
                      cursorShape: Qt.PointingHandCursor
                      onClicked: function(mouse) {
                        mouse.accepted = true
                        if (entryDelegate.itemData) root.toggleRowItem(entryDelegate.itemData, -1)
                      }
                    }
                  }

                  Rectangle {
                    width: allowLbl.implicitWidth + Style.space(10)
                    height: Style.space(22)
                    radius: pillBox.radius > 0 ? Math.max(2, pillBox.radius - 2) : 0
                    color: (!pillBox.isExcluded && !pillBox.isPartial)
                      ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.22)
                      : "transparent"
                    border.width: (!pillBox.isExcluded && !pillBox.isPartial) ? 1 : 0
                    border.color: Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.6)

                    Text {
                      id: allowLbl
                      anchors.centerIn: parent
                      textFormat: Text.PlainText
                      text: "Allow"
                      color: (!pillBox.isExcluded && !pillBox.isPartial) ? root.foreground : root.dim
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                      font.bold: !pillBox.isExcluded && !pillBox.isPartial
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
