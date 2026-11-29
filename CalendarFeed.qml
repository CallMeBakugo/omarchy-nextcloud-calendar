import QtQuick
import Quickshell
import Quickshell.Io

Item {
  id: feed
  required property string serverUrl
  required property bool panelOpen
  required property string firstDay
  required property string endDay
  property var days: ({})
  property string status: "loading"
  readonly property string python: "/usr/bin/python3"
  readonly property string helper: decodeURIComponent(String(Qt.resolvedUrl("nextcloud.py")).replace(/^file:\/\//, ""))
  property bool queued: false

  function refresh() {
    if (panelOpen && !pairing.running) debounce.restart()
  }

  onServerUrlChanged: {
    days = ({})
    status = serverUrl ? "loading" : "unconfigured"
    refresh()
  }

  function openWeb() {
    Quickshell.execDetached([python, "-B", helper, "open", serverUrl])
  }

  onPanelOpenChanged: refresh()
  onFirstDayChanged: {
    days = ({})
    status = "loading"
    refresh()
  }

  Timer {
    id: debounce
    interval: 120
    onTriggered: {
      if (!feed.panelOpen || pairing.running) return
      if (reader.running) {
        feed.queued = true
        return
      }
      reader.server = feed.serverUrl
      reader.first = feed.firstDay
      reader.command = [feed.python, "-B", feed.helper, "read", reader.server, reader.first, feed.endDay]
      feed.status = "loading"
      reader.running = true
    }
  }

  Process {
    id: reader
    property string first
    property string server
    stdout: StdioCollector { id: result; waitForEnd: true }
    onExited: function(code) {
      if (server === feed.serverUrl && first === feed.firstDay && !pairing.running) {
        try {
          const data = JSON.parse(result.text)
          feed.days = data.days || ({})
          feed.status = data.status
        } catch (err) {
          feed.days = ({})
          feed.status = "serverError"
        }
      }
      if (feed.queued || first !== feed.firstDay || server !== feed.serverUrl) {
        feed.queued = false
        feed.refresh()
      }
    }
  }

  function connectAccount() {
    if (pairing.running) return
    status = "pairing"
    pairing.server = serverUrl
    pairing.running = true
  }

  Process {
    id: pairing
    property string server
    command: [feed.python, "-B", feed.helper, "pair", server]
    stdout: StdioCollector { id: loginResult; waitForEnd: true }
    onExited: function(code) {
      if (server !== feed.serverUrl) { feed.refresh(); return }
      try { feed.status = JSON.parse(loginResult.text).status }
      catch (err) { feed.status = "serverError" }
      if (feed.status === "ok") feed.refresh()
    }
  }
}
