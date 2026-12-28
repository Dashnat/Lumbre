import QtQuick
import QtQuick.Controls.Basic
import "../components"
import "../theme"

// All the lists as tiles; one of them opened, with its files.
Item {
    id: page
    property var dialogs
    property var menu
    property int current: 0
    onCurrentChanged: items.keptY = 0
    // Kept while the player is on top, so the list is as you left it afterwards.
    function follow() { if (app.page === "playlists") current = app.argument !== "" ? parseInt(app.argument) : 0 }
    Component.onCompleted: follow()
    Connections { target: app; function onPageChanged() { page.follow() } }
    readonly property var list: library.playlists.find(p => p.id === current)
    readonly property string mode: prefs.values.view_lists

    function newList() {
        dialogs.prompt("Lista nueva", "Mi lista", "Crear", name => {
            const id = library.createPlaylist(name, [])
            if (id) app.navigate("playlists", String(id))
        })
    }
    function importList() { dialogs.pickPlaylist(url => library.importPlaylist(url)) }

    // ----- every list ------------------------------------------------------------
    Item {
        anchors { fill: parent; leftMargin: 22; rightMargin: 14 }
        visible: !page.list

        Flow {
            id: bar
            x: 6
            width: parent.width - 12
            spacing: 10
            Heading { text: "Listas"; font.pixelSize: Theme.title; height: 40; verticalAlignment: Text.AlignVCenter; rightPadding: 8 }
            AppText { visible: library.playlists.length > 0; height: 40; verticalAlignment: Text.AlignVCenter; color: Theme.muted
                      text: library.playlists.length + (library.playlists.length === 1 ? " lista" : " listas"); rightPadding: 8 }
            AppButton { text: "Nueva lista"; iconName: "plus"; variant: "primary"; onClicked: page.newList() }
            AppButton { text: "Importar"; iconName: "upload"; onClicked: page.importList() }
            ViewPicker { mode: page.mode; onPicked: m => prefs.set("view_lists", m) }
        }
        MediaGrid {
            anchors { left: parent.left; right: parent.right; top: bar.bottom; bottom: parent.bottom; topMargin: 14 }
            mediaModel: library.listsModel
            menu: page.menu
            mode: page.mode
            selectable: false
        }
        EmptyState {
            visible: library.playlists.length === 0
            anchors.centerIn: parent
            iconName: "list-music"
            title: "Crea tu primera lista"
            body: "Una lista puede llevar vídeos, canciones y fotos. Añádelos con el botón “⋯” de cualquier miniatura."
        }
    }

    // ----- one list --------------------------------------------------------------
    Item {
        anchors { fill: parent; leftMargin: 28; rightMargin: 20 }
        visible: !!page.list

        AppButton { id: toLists; text: "Volver a Listas"; iconName: "arrow-left"
                    onClicked: app.navigate("playlists", "") }

        Item {
            id: head
            property string picture // the same as its tile
            readonly property real coverSide: page.width > 720 ? 150 : 104
            anchors { top: toLists.bottom; topMargin: 12 }
            width: parent.width
            height: Math.max(cover.height, info.height) + 36

            Repeater {
                model: library.listsModel
                delegate: Item {
                    required property string path
                    required property string thumb
                    Binding { target: head; property: "picture"; value: thumb; when: path === "playlist:" + page.current
                              restoreMode: Binding.RestoreNone }
                }
            }
            Backdrop { anchors.fill: parent; source: head.picture }
            Rectangle {
                id: cover
                x: 18; y: 18
                width: head.coverSide
                height: width
                radius: Theme.radiusControl
                color: Theme.raised
                clip: true
                Icon { anchors.centerIn: parent; name: "list-music"; size: 44; color: page.list ? page.list.color : Theme.muted }
                Image { anchors.fill: parent; source: head.picture; fillMode: Image.PreserveAspectCrop }
            }
            Column {
                id: info
                anchors { left: cover.right; leftMargin: 22; right: parent.right; rightMargin: 18
                          verticalCenter: parent.verticalCenter }
                spacing: 8
                Row {
                    spacing: 8
                    Rectangle { width: 12; height: 12; radius: 6; color: page.list ? page.list.color : "transparent"
                                anchors.verticalCenter: parent.verticalCenter }
                    AppText { text: "Lista de reproducción"; color: Theme.accent; font.weight: Font.DemiBold }
                }
                Heading { width: parent.width; text: page.list ? page.list.name : ""; font.pixelSize: Theme.title }
                AppText { text: (page.list ? page.list.count + (page.list.count === 1 ? " archivo" : " archivos") : "")
                                + (library.itemsDuration ? "  ·  Duración total: " + library.itemsDuration : "")
                          color: Theme.muted }
                Flow {
                    width: parent.width
                    spacing: 8
                    AppButton { text: "Reproducir"; iconName: "play"; variant: "primary"
                                enabled: library.itemsModel.count > 0; onClicked: app.playPlaylist(page.current, false) }
                    AppButton { text: "Aleatorio"; iconName: "shuffle"
                                enabled: library.itemsModel.count > 1; onClicked: app.playPlaylist(page.current, true) }
                    AppButton { text: "Cambiar nombre"; iconName: "pencil"
                                onClicked: page.dialogs.prompt("Cambiar nombre de la lista", page.list.name, "Cambiar",
                                                               name => library.renamePlaylist(page.current, name)) }
                    AppButton { text: "Portada"; iconName: "image-plus"
                                onClicked: page.dialogs.pickImage(url => library.setCover("playlist", String(page.current), url)) }
                    AppButton { text: "Exportar"; iconName: "download"; onClicked: page.dialogs.exportList(page.current) }
                    AppButton { text: "Eliminar lista"; iconName: "trash-2"; variant: "danger"
                                onClicked: page.dialogs.confirm("¿Eliminar la lista “" + page.list.name + "”?",
                                    "Los archivos no se borran.", "Eliminar lista", () => {
                                        library.deletePlaylist(page.current)
                                        app.navigate("playlists", "")
                                    }) }
                }
            }
        }

        Connections { // moving or removing an entry must not jump back to the top
            target: library
            function onPlaylistItemsChanged() {
                if (items.keptY > 0) Qt.callLater(items.restore)
            }
        }
        ListView {
            id: items
            property real keptY: 0
            property int dragFrom: -1 // the row in the hand, and where it would land
            property int dragTo: -1
            readonly property int step: 62
            // a removed row slides out and the rest close the gap; "Deshacer" brings it back
            remove: Transition {
                NumberAnimation { property: "opacity"; to: 0; duration: Theme.slow }
                NumberAnimation { property: "x"; to: 80; duration: Theme.slow; easing.type: Easing.InCubic }
            }
            add: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.slow } }
            displaced: Transition {
                NumberAnimation { property: "opacity"; to: 1; duration: Theme.fast }
                NumberAnimation { properties: "x,y"; duration: Theme.slow; easing.type: Easing.OutCubic }
            }
            onContentYChanged: if (moving || bar2.pressed || contentY > 0) keptY = contentY
            function restore() { forceLayout(); contentY = Math.max(0, Math.min(keptY, contentHeight - height)) }
            anchors { left: parent.left; right: parent.right; top: head.bottom; bottom: parent.bottom; topMargin: 16 }
            clip: true
            spacing: 4
            model: library.itemsModel
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: AppScrollBar { id: bar2 }
            delegate: MediaRow {
                id: entry
                width: items.width - 8
                framed: true
                leading: 26
                trailing: 164
                // while a row is dragged it follows the hand and the others make room
                readonly property real shift: {
                    const from = items.dragFrom, to = items.dragTo
                    if (drag.active) return drag.travelled
                    if (from < 0) return 0
                    if (index > from && index <= to) return -items.step
                    if (index < from && index >= to) return items.step
                    return 0
                }
                transform: Translate {
                    y: entry.shift
                    Behavior on y { enabled: items.dragFrom >= 0 && !drag.active
                                    NumberAnimation { duration: Theme.fast; easing.type: Easing.OutCubic } }
                }
                z: drag.active ? 2 : 0
                scale: drag.active ? 1.02 : 1
                Behavior on scale { NumberAnimation { duration: Theme.fast } }
                onOpened: if (!missing) app.openPlaylist(page.current, index)
                onMenuRequested: page.menu.openFor(library.itemsModel, index, page.current)
                Icon { x: 8; anchors.verticalCenter: parent.verticalCenter; name: "grip-vertical"; size: 16; color: Theme.muted
                       DragHandler {
                           id: drag
                           target: null
                           property real travelled: 0
                           function landing() {
                               return Math.max(0, Math.min(items.count - 1, entry.index + Math.round(travelled / items.step)))
                           }
                           // the drag is measured on the window: undo the interface size
                           onTranslationChanged: if (active) { travelled = translation.y / Theme.uiScale; items.dragTo = landing() }
                           onActiveChanged: {
                               if (active) { items.dragFrom = entry.index; items.dragTo = entry.index; return }
                               const from = entry.index, to = landing()
                               travelled = 0
                               items.dragFrom = -1
                               library.moveInPlaylist(page.current, from, to)
                           }
                       } }
                Row {
                    anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
                    IconButton { iconName: "chevron-up"; tip: "Subir"; enabled: entry.index > 0
                                 onClicked: library.moveInPlaylist(page.current, entry.index, entry.index - 1) }
                    IconButton { iconName: "chevron-down"; tip: "Bajar"; enabled: entry.index < items.count - 1
                                 onClicked: library.moveInPlaylist(page.current, entry.index, entry.index + 1) }
                    IconButton { iconName: "x"; tip: "Quitar de la lista"
                                 onClicked: library.removeFromPlaylist(page.current, entry.index) }
                    IconButton { iconName: "ellipsis"; tip: "Más opciones"; onClicked: entry.menuRequested() }
                }
            }
        }
        AppText {
            visible: !!page.list && library.itemsModel.count === 0
            anchors.centerIn: items
            text: "Lista vacía. Añade archivos con el botón “⋯” de cualquier miniatura."
            color: Theme.muted
        }
    }
}
