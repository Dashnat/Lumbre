import QtQuick

// "Back" returns to where you were on a page, not to its top. `places` belongs to the
// window, so it outlives the pages. `view` is the Flickable to look after.
Item {
    id: keep
    property var places
    property Item view
    readonly property string key: app.page + "|" + app.argument
    visible: false

    function arrive() {
        if (!places) return
        if (app.returning && places[key] > 0) later.restart()
        else if (!app.returning) delete places[key]
    }
    function restore() {
        const saved = places ? places[key] : 0
        if (!view || !(saved > 0)) return
        delete places[key]
        view.forceLayout !== undefined && view.forceLayout()
        view.contentY = view.originY + Math.max(0, Math.min(saved, view.contentHeight - view.height))
    }

    Timer { id: later; interval: 40; onTriggered: keep.restore() } // once the page is laid out
    Connections {
        target: app
        function onLeaving() {
            if (keep.places && keep.view && app.page !== "player" && app.page !== "viewer")
                keep.places[keep.key] = keep.view.contentY - keep.view.originY
        }
        function onPageChanged() { keep.arrive() }
    }
    Component.onCompleted: arrive()
}
