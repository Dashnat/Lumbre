import QtQuick
import QtQuick.Effects
import "../theme"

// One tile: a video, a song, a picture, a folder or a list. Under the pointer it shows
// what can be done with it: select, play and more.
Item {
    id: card
    property string name          // the file or folder name on disk
    property string title
    property string subtitle
    property string kind
    property string thumb
    property string durationText
    property string note
    property string mode: "large" // large | small | image
    property string tint          // the colour of a list
    property real progress: 0
    property bool favorite: false
    property bool selected: false
    property bool selecting: false
    property bool current: false
    property bool missing: false
    property bool selectable: true
    readonly property bool group: kind === "folder" || kind === "playlist"
    readonly property bool photo: kind === "image"
    readonly property bool hovered: hover.hovered
    property string badge
    readonly property int textHeight: mode === "large" ? 80 : mode === "small" ? 36 : 0
    readonly property int lift: group ? 9 : 0 // room for the folder tab or the stacked sheets
    readonly property int pad: mode === "image" ? 0 : mode === "small" ? 5 : 8
    signal opened()
    signal toggled(bool range)
    signal menuRequested()
    // opened by the hand: remember the picture it was opened from, so that it can grow
    function open() {
        if (!group) Origin.aim(frame, thumb)
        opened()
    }

    property bool settled: false
    Component.onCompleted: settled = true
    onFavoriteChanged: if (favorite && settled) beat.restart()

    Accessible.role: Accessible.ListItem
    Accessible.name: title + (favorite ? ", favorito" : "") + (selected ? ", seleccionado" : "")

    Rectangle { // a folder has its tab
        visible: card.kind === "folder"
        width: card.width * 0.44
        height: card.lift + 18
        radius: Math.min(12, Theme.radiusControl)
        color: card.pad > 0 ? Theme.surface : Theme.raised
        border.color: Theme.line
    }
    Repeater { // a list is a pile of sheets
        model: card.kind === "playlist" ? 2 : 0
        delegate: Rectangle {
            required property int index
            x: 20 - index * 10
            y: index * 4
            width: card.width - x * 2
            height: 22
            radius: Math.min(12, Theme.radiusControl)
            color: index ? Theme.line : Theme.raised
        }
    }
    Rectangle { // folders, lists and songs sit on their own sheet
        visible: card.pad > 0 && (card.group || card.kind === "audio")
        anchors { fill: parent; topMargin: card.lift }
        radius: Theme.radiusPanel
        color: Theme.surface
        border.color: Theme.line
    }
    Rectangle { // joins the tab to the folder
        visible: card.kind === "folder" && card.pad > 0
        x: 1; y: card.lift; width: card.width * 0.44 - 8; height: 1
        color: Theme.surface
    }
    Rectangle { // the tile lights up under the pointer
        anchors { fill: parent; topMargin: card.lift }
        radius: Theme.radiusPanel
        color: card.selected ? Theme.accentSoft : card.hovered && card.pad > 0 ? Theme.hover : "transparent"
    }

    Item {
        id: frame
        x: card.pad
        y: card.pad + card.lift
        width: parent.width - card.pad * 2
        height: parent.height - card.pad * 2 - card.textHeight - card.lift

        Rectangle {
            id: art
            anchors.fill: parent
            visible: false
            layer.enabled: true
            color: Theme.raised
            gradient: card.kind === "audio" && picture.status !== Image.Ready ? ember : null
            Gradient {
                id: ember
                GradientStop { position: 0; color: "#e8434c" }
                GradientStop { position: 1; color: "#f7a928" }
            }
            Icon {
                anchors.centerIn: parent
                name: ({video: "film", audio: "music", image: "image", folder: "folder",
                        playlist: "list-music"})[card.kind] || "film"
                size: Math.max(20, Math.round(frame.width * 0.24))
                color: card.kind === "audio" ? "#ffffff" : Theme.muted
                visible: picture.status !== Image.Ready
            }
            Image {
                id: picture
                anchors.fill: parent
                source: card.thumb
                asynchronous: true
                fillMode: Image.PreserveAspectCrop
                sourceSize.width: 480
                // thumbnails appear gently instead of popping in
                opacity: status !== Image.Ready ? 0 : card.missing ? 0.35 : 1
                Behavior on opacity { NumberAnimation { duration: Theme.slow } }
                scale: card.hovered ? 1.03 : 1
                Behavior on scale { NumberAnimation { duration: Theme.slow } }
            }
        }
        Item {
            id: mask
            anchors.fill: parent
            visible: false
            layer.enabled: true
            Rectangle { anchors.fill: parent; radius: Theme.radiusControl }
        }
        MultiEffect { anchors.fill: parent; source: art; maskEnabled: true; maskSource: mask }

        Rectangle { // focus and selection outline
            anchors.fill: parent
            radius: Theme.radiusControl
            color: "transparent"
            border.width: card.selected || card.current ? 3 : 0
            border.color: Theme.ember
        }
        Rectangle { // folders and lists say what they are
            visible: card.group
            anchors { left: parent.left; bottom: parent.bottom; margins: 7 }
            width: badge.implicitWidth + 16
            height: 24
            radius: 12
            color: "#d9111722"
            Row {
                id: badge
                anchors.centerIn: parent
                spacing: 5
                Icon { name: card.kind === "folder" ? "folder" : "list-music"; size: 13
                       color: card.tint || Theme.ember; anchors.verticalCenter: parent.verticalCenter }
                AppText { visible: card.mode === "image" || frame.width > 150
                          text: card.mode === "image" ? card.title : card.subtitle; color: "white"
                          font.pixelSize: Theme.small; elide: Text.ElideMiddle
                          width: Math.min(implicitWidth, frame.width - 60) }
            }
        }
        Rectangle {
            visible: card.durationText !== "" && !card.hovered
            anchors { right: parent.right; bottom: parent.bottom; margins: 7 }
            width: time.implicitWidth + 12
            height: 20
            radius: 5
            color: "#cc000000"
            AppText { id: time; anchors.centerIn: parent; text: card.durationText; color: "white"
                      font.pixelSize: Theme.small; font.features: ({"tnum": 1}) }
        }
        Icon {
            id: heart
            visible: card.favorite
            anchors { right: parent.right; top: parent.top; margins: 8 }
            name: "heart-filled"
            size: 17
            color: Theme.ember
        }
        SequentialAnimation { // the heart jumps when you mark it
            id: beat
            NumberAnimation { target: heart; property: "scale"; from: 0.4; to: 1.45; duration: Theme.animated ? 160 : 0; easing.type: Easing.OutCubic }
            NumberAnimation { target: heart; property: "scale"; to: 1; duration: Theme.animated ? 180 : 0; easing.type: Easing.InOutQuad }
        }
        Item { // how far you got: the ember line
            visible: card.progress > 0 && !card.hovered
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 6 }
            anchors.rightMargin: card.durationText ? time.implicitWidth + 26 : 6
            height: 4
            Rectangle { anchors.fill: parent; radius: 2; color: "#90000000" }
            Rectangle { width: parent.width * card.progress; height: parent.height; radius: 2; color: Theme.ember }
        }
    }

    Column {
        visible: card.textHeight > 0
        anchors { top: frame.bottom; topMargin: 7; left: frame.left; right: frame.right }
        spacing: 2
        AppText { width: parent.width; text: card.title; font.weight: Font.Medium; elide: Text.ElideRight
                  font.pixelSize: card.mode === "small" ? Theme.small : Theme.body
                  maximumLineCount: 1 }
        AppText { visible: card.mode === "large"; width: parent.width; color: card.missing ? Theme.danger : Theme.muted
                  font.pixelSize: Theme.small
                  text: card.missing ? "Archivo no encontrado" : card.note || card.subtitle }
        Rectangle { // the format, at a glance
            visible: card.mode === "large" && card.badge !== ""
            width: format.implicitWidth + 12
            height: 18
            radius: 5
            color: Theme.raised
            AppText { id: format; anchors.centerIn: parent; text: card.badge; color: Theme.muted; font.pixelSize: 11 }
        }
    }

    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: mouse => {
            if (mouse.button === Qt.RightButton) card.menuRequested()
            else if (mouse.modifiers & Qt.ShiftModifier) card.toggled(true)
            else if (mouse.modifiers & Qt.ControlModifier || (card.selecting && !card.group)) card.toggled(false)
            else card.open()
        }
        onPressAndHold: card.menuRequested()
    }

    Rectangle { // selection checkbox
        visible: card.selectable && !card.group && (card.hovered || card.selecting)
        x: card.pad + 7; y: card.pad + 7; width: 22; height: 22; radius: 6
        color: card.selected ? Theme.accentFill : "#99000000"
        border.color: "white"
        border.width: card.selected ? 0 : 1
        Icon { anchors.centerIn: parent; name: "check"; size: 14; color: Theme.accentInk; visible: card.selected }
        MouseArea { anchors.fill: parent; anchors.margins: -5
                    onClicked: mouse => card.toggled(mouse.modifiers & Qt.ShiftModifier) }
    }
    component Round: Rectangle {
        property string icon
        property string tip
        signal pressed()
        width: Math.min(40, Math.max(26, frame.width * 0.24)); height: width; radius: width / 2
        color: area.containsMouse ? Theme.accentFill : "#d9111722"
        scale: area.pressed ? 0.9 : 1
        Behavior on scale { NumberAnimation { duration: Theme.fast } }
        border.color: "#55ffffff"
        Accessible.role: Accessible.Button
        Accessible.name: tip
        Icon { anchors.centerIn: parent; name: parent.icon; size: Math.round(parent.width * 0.45)
               anchors.horizontalCenterOffset: parent.icon === "play" ? 1.5 : 0
               color: area.containsMouse ? Theme.accentInk : "white" }
        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: parent.pressed() }
    }
    Round {
        visible: card.hovered && !card.selecting && !card.missing
        x: frame.x + 7
        y: frame.y + frame.height - height - (card.group ? 36 : 7)
        icon: card.kind === "folder" ? "folder-open" : card.photo ? "expand" : "play"
        tip: "Abrir " + card.title
        onPressed: card.open()
    }
    Round {
        visible: card.hovered && !card.selecting
        x: frame.x + frame.width - width - 7
        y: frame.y + frame.height - height - 7
        icon: "ellipsis"
        tip: "Más opciones de " + card.title
        onPressed: card.menuRequested()
    }
}
