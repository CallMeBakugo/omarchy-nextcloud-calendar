import QtQuick
import Quickshell
import qs.Commons as Commons
import qs.Commons
import qs.Ui

Column {
  id: agenda
  required property var feed
  required property var strings
  required property date selectedDate
  required property string selectedKey
  required property color foreground
  required property string family
  readonly property var rows: feed.days[selectedKey] || []
  readonly property var locale: Qt.locale(Commons.I18n.formatLocale)
  spacing: Style.space(4)

  Item {
    width: parent.width
    height: Math.max(dayLabel.implicitHeight, actions.height)
    Text {
      id: dayLabel
      anchors.left: parent.left
      anchors.right: actions.left
      anchors.verticalCenter: parent.verticalCenter
      font.family: agenda.family
      font.pixelSize: Style.font.body
      font.bold: true
      color: agenda.foreground
      textFormat: Text.PlainText
      elide: Text.ElideRight
      text: agenda.selectedDate.toLocaleDateString(agenda.locale, Locale.LongFormat)
    }
    Row {
      id: actions
      anchors.right: parent.right
      spacing: Style.space(4)
      PanelActionButton {
        iconText: "󰑓"
        foreground: agenda.foreground
        tooltipText: agenda.strings.t("refresh")
        enabled: agenda.feed.status !== "pairing" && agenda.feed.status !== "loading"
        onClicked: agenda.feed.refresh()
      }
      PanelActionButton {
        iconText: "󰏌"
        foreground: agenda.foreground
        tooltipText: agenda.strings.t("openWeb")
        enabled: agenda.feed.serverUrl !== "" && agenda.feed.status !== "invalidServer"
        onClicked: agenda.feed.openWeb()
      }
    }
  }

  Text {
    width: parent.width
    visible: agenda.feed.status !== "ok" || agenda.rows.length === 0
    textFormat: Text.PlainText
    wrapMode: Text.Wrap
    font.family: agenda.family
    font.pixelSize: Style.font.caption
    color: agenda.foreground
    text: agenda.strings.t(agenda.feed.status === "ok" ? "empty" : agenda.feed.status)
  }

  Text {
    visible: ["unpaired", "auth", "expired"].includes(agenda.feed.status)
    textFormat: Text.PlainText
    font.family: agenda.family
    font.pixelSize: Style.font.body
    font.underline: true
    color: Commons.Color.accent
    text: agenda.strings.t("connect")
    MouseArea {
      anchors.fill: parent
      cursorShape: Qt.PointingHandCursor
      onClicked: agenda.feed.connectAccount()
    }
  }

  Repeater {
    model: agenda.rows
    delegate: Row {
      id: eventRow
      required property var modelData
      width: agenda.width
      spacing: Style.space(12)
      Text {
        width: Style.space(82)
        textFormat: Text.PlainText
        text: eventRow.modelData.start === null ? agenda.strings.t("allDay")
            : eventRow.modelData.continued ? agenda.strings.t("ongoing")
            : new Date(eventRow.modelData.start).toLocaleTimeString(agenda.locale, Locale.ShortFormat)
        font.family: agenda.family
        font.pixelSize: Style.font.caption
        color: agenda.foreground
      }
      Column {
        width: Math.max(1, parent.width - Style.space(94))
        Text {
          width: parent.width
          textFormat: Text.PlainText
          text: eventRow.modelData.title || agenda.strings.t("untitled")
          wrapMode: Text.Wrap
          font.family: agenda.family
          font.pixelSize: Style.font.body
          color: agenda.foreground
        }
        Text {
          width: parent.width
          textFormat: Text.PlainText
          text: eventRow.modelData.calendar
          elide: Text.ElideRight
          font.family: agenda.family
          font.pixelSize: Style.font.caption
          color: Qt.darker(agenda.foreground, 1.35)
        }
      }
    }
  }
}
