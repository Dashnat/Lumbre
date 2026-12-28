import QtQuick
import QtQuick.Controls.Basic
import "../theme"

// Every collection of the app, in the shape the user chose: large icons, small icons,
// pictures only, or text only.
Item {
    id: root
    property var mediaModel
    property string mode: "large" // large | small | image | text
    property var menu             // MediaMenu
    property bool selectable: true
    readonly property int tile: mode === "small" ? prefs.values.tile_small
                              : mode === "image" ? prefs.values.tile_image : prefs.values.tile_large
    // Tiles grow and shrink smoothly instead of jumping to the new size.
    property real shownTile: tile
    Behavior on shownTile { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
    property bool settling: false
    onShownTileChanged: settle()
    onModeChanged: settle()
    property bool ready: false // tiles must not fly in when the page appears
    Component.onCompleted: Qt.callLater(() => ready = true)
    function settle() { if (ready) { settling = true; calm.restart() } }
    Timer { id: calm; interval: 420; onTriggered: root.settling = false }
    readonly property var view: mode === "text" ? rows : grid
    property alias contentY: grid.contentY

    activeFocusOnTab: false

    function activate(index) { app.openFrom(mediaModel, index) }
    function openMenu(index) { if (menu) menu.openFor(mediaModel, index) }

    GridView {
        id: grid
        anchors.fill: parent
        visible: root.mode !== "text"
        model: root.mode !== "text" ? root.mediaModel : null
        clip: true
        readonly property int gap: root.mode === "image" ? 8 : 6
        cellWidth: Math.floor(Math.min(root.shownTile, Math.max(80, width - 12)) + gap)
        cellHeight: cellWidth - gap + (root.mode === "large" ? 80 : root.mode === "small" ? 36 : 0) + gap
        cacheBuffer: Math.max(0, cellHeight * 3)
        boundsBehavior: Flickable.StopAtBounds
        activeFocusOnTab: true
        keyNavigationEnabled: true
        currentIndex: 0
        ScrollBar.vertical: AppScrollBar {}

        Keys.onReturnPressed: root.activate(currentIndex)
        Keys.onSpacePressed: root.mediaModel.toggle(currentIndex)
        Keys.onMenuPressed: root.openMenu(currentIndex)

        delegate: Item {
            id: cell
            required property int index
            required property string kind
            required property string thumb
            required property string durationText
            required property string name
            required property string title
            required property string subtitle
            required property string note
            required property string color
            required property string badge
            required property real progress
            required property bool favorite
            required property bool selected
            required property bool missing
            width: grid.cellWidth
            height: grid.cellHeight

            // a tile that changes place glides there
            property real lastX: -1
            property real lastY: -1
            function glide() {
                if (root.settling && lastX >= 0 && (Math.abs(x - lastX) > 1 || Math.abs(y - lastY) > 1)) {
                    mover.stop()
                    card.x += lastX - x
                    card.y += lastY - y
                    mover.start()
                }
                lastX = x
                lastY = y
            }
            onXChanged: glide()
            onYChanged: glide()
            Component.onCompleted: { lastX = x; lastY = y }
            ParallelAnimation {
                id: mover
                NumberAnimation { target: card; property: "x"; to: 0; duration: 240; easing.type: Easing.OutCubic }
                NumberAnimation { target: card; property: "y"; to: 0; duration: 240; easing.type: Easing.OutCubic }
            }

            MediaCard {
                id: card
                width: cell.width - grid.gap
                height: cell.height - grid.gap
                mode: root.mode === "text" ? "large" : root.mode
                kind: cell.kind
                name: cell.name
                title: cell.title
                subtitle: cell.subtitle
                badge: cell.badge
                thumb: cell.thumb
                durationText: cell.durationText
                note: cell.note
                tint: cell.color
                progress: cell.progress
                favorite: cell.favorite
                selected: cell.selected
                missing: cell.missing
                selectable: root.selectable
                selecting: root.mediaModel.selectedCount > 0
                current: grid.activeFocus && grid.currentIndex === cell.index
                onOpened: root.activate(cell.index)
                onToggled: range => {
                    if (!root.selectable) root.activate(cell.index)
                    else if (range) root.mediaModel.selectRange(cell.index)
                    else root.mediaModel.toggle(cell.index)
                }
                onMenuRequested: root.openMenu(cell.index)
            }
        }
    }

    ListView { // text only
        id: rows
        anchors.fill: parent
        visible: root.mode === "text"
        model: root.mode === "text" ? root.mediaModel : null
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        activeFocusOnTab: true
        keyNavigationEnabled: true
        ScrollBar.vertical: AppScrollBar {}
        Keys.onReturnPressed: root.activate(currentIndex)
        Keys.onSpacePressed: root.mediaModel.toggle(currentIndex)
        Keys.onMenuPressed: root.openMenu(currentIndex)
        delegate: MediaRow {
            width: rows.width - 10
            selectable: root.selectable
            selecting: root.mediaModel.selectedCount > 0
            current: rows.activeFocus && ListView.isCurrentItem
            showPicture: false
            onOpened: root.activate(index)
            onToggled: range => range ? root.mediaModel.selectRange(index) : root.mediaModel.toggle(index)
            onMenuRequested: root.openMenu(index)
        }
    }
}
