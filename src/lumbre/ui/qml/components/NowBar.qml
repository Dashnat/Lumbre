import QtQuick
import QtQuick.Controls.Basic
import "../theme"

// What is playing, kept at hand while you browse: a card floating over the page.
// Clicking the picture or the title goes back to it.
Rectangle {
    id: bar
    readonly property var s: player.state
    readonly property bool audio: s.kind === "audio"
    readonly property string picture: audio ? s.cover : s.still
    readonly property alias thumb: art
    signal expand()

    color: Theme.surface
    height: 84
    radius: Theme.radiusPanel
    border.color: Theme.line

    Item {
        id: what
        x: 12
        anchors.verticalCenter: parent.verticalCenter
        width: art.width + 12 + names.width
        height: 60
        Rectangle {
            id: art
            width: bar.audio ? 60 : 96
            height: 60
            radius: Math.min(12, Theme.radiusPanel - 4) // inner corner: the outer one less the gap
            color: "#000000"
            clip: true
            Image { id: shot; anchors.fill: parent; source: bar.picture; cache: false; asynchronous: false
                    fillMode: bar.audio ? Image.PreserveAspectCrop : Image.PreserveAspectFit }
            Icon { anchors.centerIn: parent; visible: shot.status !== Image.Ready; size: 22; color: Theme.stageMuted
                   name: bar.audio ? "music" : "film" }
            Rectangle {
                anchors.fill: parent; radius: parent.radius
                color: "#80000000"; visible: open.containsMouse
                Icon { anchors.centerIn: parent; name: "maximize"; size: 20; color: "white" }
            }
        }
        Column {
            id: names
            anchors { left: art.right; leftMargin: 12; verticalCenter: parent.verticalCenter }
            width: Math.max(96, Math.min(210, bar.width * 0.19))
            spacing: 1
            AppText { width: parent.width; text: bar.s.title; font.weight: Font.DemiBold }
            AppText { width: parent.width; color: Theme.muted; font.pixelSize: Theme.small
                      text: bar.audio ? bar.s.artist : bar.s.paused ? "En pausa · clic para volver" : "Reproduciendo · clic para volver" }
            AppText { width: parent.width; color: Theme.muted; font.pixelSize: Theme.small; font.features: ({"tnum": 1})
                      text: player.formatTime(bar.s.position) + " / " + player.formatTime(bar.s.duration) }
        }
        MouseArea {
            id: open
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: "Volver a " + bar.s.title
            onClicked: bar.expand()
        }
    }

    Slider {
        id: seek
        anchors { left: what.right; right: buttons.left; verticalCenter: parent.verticalCenter; leftMargin: 18; rightMargin: 14 }
        height: 28
        from: 0
        to: Math.max(bar.s.duration, 0.1)
        focusPolicy: Qt.NoFocus
        Accessible.name: "Posición"
        Binding on value { value: bar.s.position; when: !seek.pressed; restoreMode: Binding.RestoreNone }
        onMoved: player.seek(value)
        background: Rectangle {
            x: seek.leftPadding; y: seek.height / 2 - 2
            width: seek.availableWidth; height: 4; radius: 2
            color: Theme.line
            Rectangle { width: seek.visualPosition * parent.width; height: 4; radius: 2; color: Theme.ember }
        }
        handle: Rectangle {
            x: seek.leftPadding + seek.visualPosition * (seek.availableWidth - width)
            y: seek.height / 2 - height / 2
            width: 13; height: 13; radius: 7
            color: Theme.ember
            Rectangle { anchors.centerIn: parent; width: 25; height: 25; radius: 13; color: Qt.alpha(Theme.ember, 0.2) }
        }
    }

    Row {
        id: buttons
        anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
        spacing: 4
        IconButton { visible: bar.width > 700; iconName: "shuffle"; tip: "Aleatorio"; active: bar.s.shuffle
                     onClicked: player.toggleShuffle(); anchors.verticalCenter: parent.verticalCenter }
        IconButton { iconName: "skip-back"; tip: "Anterior"; onClicked: player.previous()
                     anchors.verticalCenter: parent.verticalCenter }
        AbstractButton { // the round play button
            id: playButton
            width: 46; height: 46
            hoverEnabled: true
            focusPolicy: Qt.TabFocus
            Accessible.name: bar.s.paused ? "Reproducir" : "Pausar"
            onClicked: player.playPause()
            scale: down ? 0.92 : 1
            Behavior on scale { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutCubic } }
            background: Rectangle {
                radius: 23
                color: playButton.hovered ? Theme.accentHover : Theme.accentFill
                border.width: playButton.visualFocus ? 3 : 0
                border.color: Theme.text
            }
            contentItem: Item { Icon { anchors.centerIn: parent; size: 22; color: Theme.accentInk
                                       anchors.horizontalCenterOffset: bar.s.paused ? 1.5 : 0
                                       name: bar.s.paused ? "play" : "pause" } }
        }
        IconButton { iconName: "skip-forward"; tip: "Siguiente"; enabled: bar.s.hasNext; onClicked: player.next()
                     anchors.verticalCenter: parent.verticalCenter }
        IconButton { visible: bar.width > 700; iconName: bar.s.repeat === "one" ? "repeat-1" : "repeat"
                     active: bar.s.repeat !== "off"; tip: "Repetir"; onClicked: repeats.popup()
                     anchors.verticalCenter: parent.verticalCenter
                     RepeatMenu { id: repeats } }
        IconButton { visible: bar.width > 820; iconName: bar.s.muted ? "volume-x" : "volume-2"
                     tip: bar.s.muted ? "Activar sonido" : "Silenciar"; onClicked: player.toggleMute()
                     anchors.verticalCenter: parent.verticalCenter }
        AppSlider {
            id: loudness
            visible: bar.width > 940
            width: 90
            anchors.verticalCenter: parent.verticalCenter
            from: 0; to: 130
            focusPolicy: Qt.NoFocus
            Accessible.name: "Volumen"
            Binding on value { value: bar.s.volume; when: !loudness.pressed; restoreMode: Binding.RestoreNone }
            onMoved: player.setVolume(value)
        }
        IconButton { iconName: "x"; tip: "Cerrar"; onClicked: player.close()
                     anchors.verticalCenter: parent.verticalCenter }
    }
}
