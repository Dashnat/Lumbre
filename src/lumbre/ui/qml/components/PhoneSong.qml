import QtQuick
import QtQuick.Effects
import "../theme"

// The screen of a song the way a phone shows it: the cover soft behind everything, big
// in the middle, and the controls under the thumb. Every control of the classic bar is
// here too; the menus belong to the player page.
Item {
    id: phone
    readonly property var s: player.state
    property string panel: ""        // the side panel that is open
    property bool showRemaining: true
    signal speedRequested()
    signal repeatRequested()
    signal optionsRequested()
    signal panelRequested(string tab)
    signal miniRequested()
    signal fullscreenRequested()
    readonly property bool volumeWanted: volumeHover.hovered
    readonly property alias coverArt: coverBox
    readonly property real side: Math.max(120, Math.min(420, width - 96, height - 384))
    clip: true

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: "#241a2c" }
            GradientStop { position: 1; color: "#0d1220" }
        }
    }
    // a tiny copy of the cover, blurred: cheap, and drawn only when the song changes
    Image { id: wash; anchors.fill: parent; source: phone.visible ? phone.s.cover : ""; sourceSize.width: 64
            fillMode: Image.PreserveAspectCrop; asynchronous: true; visible: false }
    MultiEffect { anchors.fill: parent; source: wash; visible: wash.status === Image.Ready
                  autoPaddingEnabled: false; blurEnabled: true; blur: 1; blurMax: 48 }
    Rectangle { anchors.fill: parent; color: "#8c000000" }

    component Big: IconButton {
        overMedia: true
        implicitWidth: 52
        implicitHeight: 52
        iconSize: 26
        anchors.verticalCenter: parent.verticalCenter
    }

    Column {
        anchors.centerIn: parent
        anchors.verticalCenterOffset: 22
        width: Math.min(560, parent.width - 40)
        spacing: 12

        Item { // the cover draws back while the song is paused
            id: coverBox
            anchors.horizontalCenter: parent.horizontalCenter
            width: phone.side
            height: width
            scale: phone.s.paused ? 0.92 : 1
            Behavior on scale { NumberAnimation { duration: Theme.animated ? 320 : 0; easing.type: Easing.OutCubic } }
            Rectangle {
                anchors.fill: parent
                radius: 22
                gradient: Gradient {
                    GradientStop { position: 0; color: "#e8434c" }
                    GradientStop { position: 1; color: "#f7a928" }
                }
                Icon { anchors.centerIn: parent; name: "music"; size: parent.width * 0.3; color: "white"
                       visible: art.status !== Image.Ready }
            }
            Item {
                id: shape
                anchors.fill: parent
                visible: false
                layer.enabled: true
                Rectangle { anchors.fill: parent; radius: 22 }
            }
            Image { id: art; anchors.fill: parent; visible: false; source: phone.visible ? phone.s.cover : ""
                    fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 840; layer.enabled: true }
            MultiEffect { anchors.fill: parent; source: art; maskEnabled: true; maskSource: shape
                          visible: art.status === Image.Ready }
        }

        Column {
            width: parent.width
            spacing: 2
            Heading { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: phone.s.title
                      color: Theme.stageText; font.pixelSize: 24; elide: Text.ElideRight }
            AppText { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: phone.s.artist || " "
                      color: Theme.stageMuted }
        }

        Column {
            width: parent.width
            Timeline { width: parent.width; position: phone.s.position; duration: phone.s.duration }
            Item {
                width: parent.width
                height: 18
                AppText { text: player.formatTime(phone.s.position); color: Theme.stageMuted
                          font.pixelSize: Theme.small; font.features: ({"tnum": 1}) }
                AppText {
                    anchors.right: parent.right
                    text: phone.showRemaining ? "-" + player.formatTime(phone.s.duration - phone.s.position)
                                              : player.formatTime(phone.s.duration)
                    color: Theme.stageMuted
                    font.pixelSize: Theme.small
                    font.features: ({"tnum": 1})
                    TapHandler { onTapped: phone.showRemaining = !phone.showRemaining }
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                }
            }
        }

        Row { // the big controls
            anchors.horizontalCenter: parent.horizontalCenter
            height: 72
            spacing: phone.width > 420 ? 18 : 6
            Big { iconName: "shuffle"; iconSize: 22; active: phone.s.shuffle; tip: "Aleatorio"; onClicked: player.toggleShuffle() }
            Big { iconName: "skip-back"; tip: "Anterior (" + prefs.values.shortcuts.previous + ")"; onClicked: player.previous() }
            IconButton {
                id: play
                anchors.verticalCenter: parent.verticalCenter
                implicitWidth: 68
                implicitHeight: 68
                tip: phone.s.paused ? "Reproducir" : "Pausar"
                onClicked: player.playPause()
                background: Rectangle {
                    radius: 34
                    color: play.hovered ? Theme.accentHover : Theme.accentFill
                    border.width: play.visualFocus ? 3 : 0
                    border.color: "white"
                }
                contentItem: Item {
                    Icon { anchors.centerIn: parent; anchors.horizontalCenterOffset: phone.s.paused ? 2 : 0
                           name: phone.s.paused ? "play" : "pause"; size: 30; color: Theme.accentInk }
                }
            }
            Big { iconName: "skip-forward"; tip: "Siguiente (" + prefs.values.shortcuts.next + ")"
                  enabled: phone.s.hasNext; onClicked: player.next() }
            Big { iconName: phone.s.repeat === "one" ? "repeat-1" : "repeat"; iconSize: 22; active: phone.s.repeat !== "off"
                  tip: phone.s.repeat === "off" ? "Repetir: no" : phone.s.repeat === "all" ? "Repetir la lista" : "Repetir este archivo"
                  onClicked: phone.repeatRequested() }
        }

        Flow { // everything else, small
            id: rest
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(parent.width, implicitRow)
            spacing: 2
            readonly property real implicitRow: {
                let total = -spacing
                for (const item of children)
                    if (item.visible) total += item.width + spacing
                return total
            }
            AppButton { iconName: "rewind"; text: prefs.values.seek_step + " s"; variant: "quiet"; overMedia: true
                        Accessible.name: "Retroceder " + prefs.values.seek_step + " segundos"
                        onClicked: player.seekBy(-prefs.values.seek_step) }
            AppButton { iconName: "fast-forward"; text: prefs.values.seek_step + " s"; variant: "quiet"; overMedia: true
                        Accessible.name: "Avanzar " + prefs.values.seek_step + " segundos"
                        onClicked: player.seekBy(prefs.values.seek_step) }
            AppButton { text: phone.s.speed + "x"; variant: "quiet"; overMedia: true
                        Accessible.name: "Velocidad de reproducción"; onClicked: phone.speedRequested() }
            IconButton { iconName: "audio-lines"; overMedia: true; tip: "Audio"; active: phone.panel === "audio"
                         onClicked: phone.panelRequested("audio") }
            IconButton { iconName: "list"; overMedia: true; tip: "Cola de reproducción"; active: phone.panel === "queue"
                         onClicked: phone.panelRequested("queue") }
            IconButton { iconName: "settings"; overMedia: true; tip: "Al terminar y saltos"; onClicked: phone.optionsRequested() }
            IconButton { iconName: "square"; iconSize: 16; overMedia: true; tip: "Detener"; onClicked: player.stop() }
            IconButton { iconName: "picture-in-picture-2"; overMedia: true; tip: "Minirreproductor"; onClicked: phone.miniRequested() }
            IconButton { iconName: "maximize"; overMedia: true; tip: "Pantalla completa (" + prefs.values.shortcuts.fullscreen + ")"
                         onClicked: phone.fullscreenRequested() }
        }

        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            height: 32
            spacing: 6
            IconButton {
                anchors.verticalCenter: parent.verticalCenter
                iconName: phone.s.muted || phone.s.volume === 0 ? "volume-x" : phone.s.volume < 50 ? "volume-1" : "volume-2"
                tip: phone.s.muted ? "Activar sonido" : "Silenciar"
                overMedia: true
                onClicked: player.toggleMute()
            }
            AppSlider {
                anchors.verticalCenter: parent.verticalCenter
                width: Math.min(200, phone.width - 180)
                overMedia: true
                from: 0; to: 130
                value: phone.s.muted ? 0 : phone.s.volume
                Accessible.name: "Volumen"
                onMoved: player.setVolume(value)
                HoverHandler { id: volumeHover }
            }
            ValueField {
                anchors.verticalCenter: parent.verticalCenter
                width: 40
                value: phone.s.volume; from: 0; to: 130
                Accessible.name: "Volumen, de 0 a 130"
                onPicked: x => player.setVolume(x)
            }
        }
    }
}
