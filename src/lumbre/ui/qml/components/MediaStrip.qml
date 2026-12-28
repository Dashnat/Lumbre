import QtQuick
import "../theme"

// Titled horizontal row used on the home page.
Column {
    id: root
    property string title
    property var mediaModel
    property var menu
    property string moreSection
    property int skip: 0
    property int tile: 168
    property bool wanted: true // switched off in Settings
    width: parent ? parent.width : 600
    visible: wanted && mediaModel.count > skip
    spacing: 8

    Item {
        width: parent.width
        height: 34
        Heading { text: root.title; anchors.verticalCenter: parent.verticalCenter }
        Row {
            anchors.right: parent.right
            spacing: 4
            AppButton { visible: root.moreSection !== ""; text: "Ver todo"
                        onClicked: app.navigate(root.moreSection) }
            IconButton { iconName: "chevron-left"; tip: "Desplazar a la izquierda"
                         enabled: !list.atXBeginning
                         onClicked: list.contentX = Math.max(0, list.contentX - list.width * 0.8) }
            IconButton { iconName: "chevron-right"; tip: "Desplazar a la derecha"
                         enabled: !list.atXEnd
                         onClicked: list.contentX = Math.min(list.contentWidth - list.width, list.contentX + list.width * 0.8) }
        }
    }
    ListView {
        id: list
        EdgeFade { parent: list; anchors { left: parent.left; top: parent.top; bottom: parent.bottom } z: 2; shown: !list.atXBeginning }
        EdgeFade { parent: list; anchors { right: parent.right; top: parent.top; bottom: parent.bottom } z: 2; atRight: true; shown: !list.atXEnd }
        width: parent.width
        height: root.tile + 80
        orientation: ListView.Horizontal
        clip: true
        spacing: 0
        boundsBehavior: Flickable.StopAtBounds
        model: root.mediaModel
        Behavior on contentX { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
        delegate: Item {
            id: cell
            required property int index
            required property string kind
            required property string thumb
            required property string durationText
            required property string title
            required property string subtitle
            required property string color
            required property string badge
            required property real progress
            required property bool favorite
            readonly property bool shown: index >= root.skip
            visible: shown
            width: shown ? root.tile + 8 : 0
            height: list.height
            MediaCard {
                width: root.tile
                height: parent.height
                kind: cell.kind
                title: cell.title
                subtitle: cell.kind === "video" ? cell.durationText : cell.subtitle
                badge: cell.badge
                thumb: cell.thumb
                durationText: cell.kind === "video" ? "" : cell.durationText
                tint: cell.color
                progress: cell.progress
                favorite: cell.favorite
                selectable: false
                onOpened: app.openFrom(root.mediaModel, cell.index)
                onToggled: app.openFrom(root.mediaModel, cell.index)
                onMenuRequested: if (root.menu) root.menu.openFor(root.mediaModel, cell.index)
            }
        }
    }
}
