import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons as Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "kasey.codex-weekly"
  property var record: null
  property double now: Date.now()

  // updatedAt advances even when the collector reuses an expired allowance.
  readonly property double fetchedAt: record && typeof record.limitsFetchedAt === "number"
    && record.limitsFetchedAt > 0 && record.limitsFetchedAt <= now + 60000 ? record.limitsFetchedAt : 0
  readonly property bool stale: !record || record.limitsStale === true || !fetchedAt || now - fetchedAt > 1800000
  readonly property var weekly: {
    if (stale || !Array.isArray(record.limits)) return null
    for (var limit of record.limits) {
      // Named windows belong to individual models. A cleared reset can be a
      // placeholder zero from the last window, even if the file is new.
      if (!limit || limit.title || !/weekly|7-day/i.test(limit.label)) continue
      if (typeof limit.percent === "number" && limit.percent >= 0 && limit.percent <= 1
          && Date.parse(limit.resetsAt) > now) return limit
    }
    return null
  }
  readonly property string usage: weekly ? Commons.I18n.formatNumber(Math.round(weekly.percent * 100)) + "% used"
    : stale && fetchedAt > 0 ? "stale" : "unavailable"
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  FileView {
    id: usageFile
    path: (Quickshell.env("XDG_STATE_HOME") || Quickshell.env("HOME") + "/.local/state") + "/omarchy/agents/usage/codex.json"
    watchChanges: true
    printErrors: false
    onFileChanged: reload()
    onLoaded: {
      try { root.record = JSON.parse(text()) }
      catch (e) { root.record = null }
    }
    onLoadFailed: root.record = null
  }

  // The user timer refreshes the data independently of shell rendering.
  SystemClock {
    precision: SystemClock.Minutes
    onDateChanged: root.now = date.getTime()
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "Codex week: " + root.usage
    active: root.weekly !== null && root.weekly.percent >= 0.9
    tooltipText: "Codex weekly allowance"
      + (root.weekly ? "\nResets " + new Date(root.weekly.resetsAt).toLocaleString(Qt.locale(Commons.I18n.formatLocale))
         : root.record && root.record.usageStatusText === "Waiting for auth" ? "\nSign in to Codex to see usage"
         : "\nWaiting for current weekly usage")
      + (root.fetchedAt > 0 ? "\nLast reading " + new Date(root.fetchedAt).toLocaleString(Qt.locale(Commons.I18n.formatLocale)) : "")
      + "\nClick to open agent usage"
    onPressed: Quickshell.execDetached(["omarchy-shell", "omarchy.agents", "toggle"])
  }
}
