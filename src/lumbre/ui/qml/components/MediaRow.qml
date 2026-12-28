import QtQuick
import "../theme"

// One line of a list: used by the text view, the play queue and playlists.
Rectangle {
    id: row
    required property int index
    required property string kind
    required property string thumb
    required property string title
    required property string subtitle
    required property string durationText
    required property string details
    required property bool selected
    required property bool missing
    property bool showPicture: true
    property bool selectable: false
    property bool selecting: false
    property bool current: false
    property bool playing: false
    property bool overMedia: false
    property bool framed: false      // each line on its own sheet
    property int leading: 0          // room for a drag handle
    property int trailing: 40        // room for buttons on the right
    signal opened()
    signal toggled(bool range)
    signal menuRequested()
    function open() {
        Origin.aim(showPicture ? picture : row, thumb)
        opened()
    }

    readonly property color ink: overMedia ? Theme.stageText : Theme.text
    readonly property color dim: overMedia ? Theme.stageMuted : Theme.muted

    height: showPicture ? 58 : 40
    radius: Theme.radiusControl
    color: playing || selected ? Theme.accentSoft : hover.hovered ? (overMedia ? "#1affffff" : Theme.hover)
                                                                 : framed ? Theme.surface : "transparent"
    border.width: current ? 2 : framed ? 1 : 0
    border.color: current ? Theme.ember : Theme.line
    Accessible.role: Accessible.ListItem
    Accessible.name: title

    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: mouse => {
            if (mouse.button === Qt.RightButton) row.menuRequested()
            else if (row.selectable && mouse.modifiers & Qt.ShiftModifier) row.toggled(true)
            else if (row.selectable && (mouse.modifiers & Qt.ControlModifier || row.selecting)) row.toggled(false)
            else row.open()
        }
        onPressAndHold: row.menuRequested()
    }

    Rectangle {
        id: check
        visible: row.selectable && (hover.hovered || row.selecting)
        x: row.leading + 8
        anchors.verticalCenter: parent.verticalCenter
        width: 20; height: 20; radius: 6
        color: row.selected ? Theme.accentFill : "transparent"
        border.color: row.dim
        border.width: row.selected ? 0 : 1
        Icon { anchors.centerIn: parent; name: "check"; size: 13; color: Theme.accentInk; visible: row.selected }
        MouseArea { anchors.fill: parent; anchors.margins: -5; onClicked: row.toggled(false) }
    }
    Rectangle {
        id: picture
        visible: row.showPicture
        x: row.leading + (row.selectable ? 36 : 8)
        anchors.verticalCenter: parent.verticalCenter
        width: visible ? 76 : 0
        height: 44
        radius: 6
        color: row.overMedia ? "#1affffff" : Theme.raised
        clip: true
        Image { anchors.fill: parent; source: row.showPicture ? row.thumb : ""; fillMode: Image.PreserveAspectCrop
                asynchronous: true; sourceSize.width: 160 }
        Icon { anchors.centerIn: parent; visible: !row.thumb; size: 18; color: row.dim
               name: ({audio: "music", image: "image", folder: "folder", playlist: "list-music"})[row.kind] || "film" }
    }
    Icon {
        id: glyph
        visible: !row.showPicture
        x: row.leading + (row.selectable ? 36 : 10)
        anchors.verticalCenter: parent.verticalCenter
        size: 17
        color: row.playing ? Theme.accent : row.dim
        name: ({audio: "music", image: "image", folder: "folder", playlist: "list-music"})[row.kind] || "film"
    }
    Column {
        x: row.showPicture ? picture.x + picture.width + 12 : glyph.x + 30
        width: parent.width - x - length.width - row.trailing - 16
        anchors.verticalCenter: parent.verticalCenter
        spacing: 1
        AppText { width: parent.width; text: row.title; color: row.playing ? Theme.accent : row.ink
                  font.weight: row.playing ? Font.DemiBold : Font.Normal; elide: Text.ElideMiddle }
        AppText { visible: row.showPicture; width: parent.width; color: row.missing ? Theme.danger : row.dim
                  font.pixelSize: Theme.small; text: row.missing ? "Archivo no encontrado" : row.subtitle }
    }
    AppText {
        id: length
        anchors { right: parent.right; rightMargin: row.trailing + 6; verticalCenter: parent.verticalCenter }
        text: row.durationText || (row.showPicture ? "" : row.details)
        color: row.dim
        font.pixelSize: Theme.small
        font.features: ({"tnum": 1})
    }
    IconButton {
        visible: row.trailing === 40
        anchors { right: parent.right; rightMargin: 2; verticalCenter: parent.verticalCenter }
        iconName: "ellipsis"
        tip: "Más opciones"
        overMedia: row.overMedia
        onClicked: row.menuRequested()
    }
}
