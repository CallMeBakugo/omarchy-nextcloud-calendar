import QtQuick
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

  component ServerProcess: Process {
    property string server
    property bool stale: false

    function startFor(url) {
      if (running) return
      server = url
      stale = false
      stdinEnabled = true
      running = true
    }

    onStarted: {
      write(server)
      stdinEnabled = false
    }
  }

  function openWeb() {
    browser.startFor(serverUrl)
  }

  ServerProcess {
    id: browser
    command: [feed.python, "-B", feed.helper, "open"]
  }

  onPanelOpenChanged: {
    if (panelOpen) {
      refresh()
    } else {
      days = ({})
      reader.stale = true
      pairing.stale = true
      queued = false
      debounce.stop()
    }
  }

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
      reader.first = feed.firstDay
      reader.command = [feed.python, "-B", feed.helper, "read", reader.first, feed.endDay]
      feed.status = "loading"
      reader.startFor(feed.serverUrl)
    }
  }

  ServerProcess {
    id: reader
    property string first
    stdout: StdioCollector { id: result; waitForEnd: true }
    onExited: function(code) {
      if (!stale && server === feed.serverUrl && first === feed.firstDay && !pairing.running) {
        try {
          const data = JSON.parse(result.text)
          feed.days = data.status === "ok" && data.days ? data.days : ({})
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
    pairing.startFor(serverUrl)
  }

  ServerProcess {
    id: pairing
    command: [feed.python, "-B", feed.helper, "pair"]
    stdout: StdioCollector { id: loginResult; waitForEnd: true }
    onExited: function(code) {
      if (stale || server !== feed.serverUrl) { feed.refresh(); return }
      try { feed.status = JSON.parse(loginResult.text).status }
      catch (err) { feed.status = "serverError" }
      if (feed.status === "ok") feed.refresh()
    }
  }
}
