import QtQuick
import QtQuick.Controls.Basic
import "../../theme"
import ".."
import "Themes.js" as Themes

// The screen of a song in one of the looks. It is designed on a 440 x 710 sheet that is
// scaled to the window, so a look stays itself at any size. Every control is in all of
// them; the menus belong to the player page. With `live` off it is a still preview.
Item {
    id: skin
    property string look: "vinyl"
    property var s: player.state
    property bool live: true
    property string panel: ""
    property real topRoom: 64      // left for the buttons at the top of the player
    signal speedRequested()
    signal repeatRequested()
    signal optionsRequested()
    signal panelRequested(string tab)
    signal miniRequested()
    signal fullscreenRequested()

    readonly property var pal: Themes.palette(look)
    readonly property bool volumeWanted: volumeArea.containsMouse || volumeArea.pressed || volumeText.activeFocus
    readonly property Item coverArt: scenery.coverArt
    readonly property color ink: pal.ink
    readonly property color dim: pal.dim
    enabled: live
    clip: true

    ThemeBack { anchors.fill: parent; look: skin.look; pal: skin.pal; cover: skin.visible ? skin.s.cover : "" }

    Item {
        id: sheet
        width: 440
        height: 710
        scale: Math.max(0.1, Math.min((skin.width - 16) / width, (skin.height - skin.topRoom - 8) / height))
        x: (skin.width - width) / 2
        y: skin.topRoom + (skin.height - skin.topRoom - height) / 2

        Rectangle { // the pocket player is a thing you hold
            visible: skin.look === "pocket"
            anchors.fill: parent
            radius: 46
            gradient: Gradient {
                GradientStop { position: 0; color: skin.pal.bg1 }
                GradientStop { position: 1; color: skin.pal.bg2 }
            }
            border.color: "#6a6fa0"
        }

        ThemeArt { id: scenery; look: skin.look; s: skin.s; pal: skin.pal; live: skin.live }

        // ----- title ----------------------------------------------------------------
        Item {
            x: 24; y: 398; width: 392; height: 62
            readonly property bool centred: skin.look !== "moon" && skin.look !== "cover"
            Rectangle { // the paper label of the record
                visible: skin.look === "vinyl"
                anchors { fill: parent; leftMargin: 24; rightMargin: 24 }
                radius: 6; color: "#f4ead2"; border.color: "#c9b48a"
            }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                x: parent.centred ? 56 : 0
                width: parent.centred ? parent.width - 112 : parent.width - 56
                Text {
                    width: parent.width
                    horizontalAlignment: parent.parent.centred ? Text.AlignHCenter : Text.AlignLeft
                    text: skin.s.title; elide: Text.ElideRight
                    color: skin.look === "vinyl" ? "#2a1a08" : skin.ink
                    font.pixelSize: 24; font.bold: true
                    font.family: skin.look === "paper" || skin.look === "vinyl" ? "Georgia"
                               : skin.look === "moon" || skin.look === "pocket" ? "Consolas" : "Figtree"
                }
                Text {
                    width: parent.width
                    horizontalAlignment: parent.parent.centred ? Text.AlignHCenter : Text.AlignLeft
                    text: skin.s.artist || " "; elide: Text.ElideRight
                    color: skin.look === "vinyl" ? "#5a4326" : skin.dim
                    font.pixelSize: 14
                    font.family: skin.look === "moon" || skin.look === "pocket" ? "Consolas" : "Figtree"
                }
            }
            Key { // favourite
                anchors { right: parent.right; rightMargin: skin.look === "vinyl" ? 30 : 4; verticalCenter: parent.verticalCenter }
                size: 40; plain: true
                iconName: skin.s.favorite ? "heart-filled" : "heart"
                tip: skin.s.favorite ? "Quitar de favoritos" : "Favorito"
                tone: skin.look === "vinyl" ? "#a3341f" : skin.s.favorite ? skin.pal.accent : skin.ink
                onClicked: player.toggleFavorite()
            }
        }

        // ----- where the song is --------------------------------------------------------
        Item {
            id: progress
            x: 30; y: 468; width: 380; height: 44
            readonly property real fraction: seek.pressed ? seek.at : scenery.fraction
            Item {
                width: parent.width; height: 24
                Rectangle {
                    visible: skin.pal.bar === "line"
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width; height: 6; radius: 3
                    color: skin.pal.light ? "#33000000" : "#40ffffff"
                    Rectangle { width: parent.width * progress.fraction; height: 6; radius: 3; color: skin.pal.accent }
                    Rectangle { x: parent.width * progress.fraction - 8; y: -5; width: 16; height: 16; radius: 8
                                color: skin.pal.accent; border.width: 2; border.color: skin.pal.light ? "white" : "#40000000" }
                }
                Row {
                    visible: skin.pal.bar === "blocks"
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 3
                    Repeater {
                        model: 32
                        delegate: Rectangle {
                            required property int index
                            width: (380 - 31 * 3) / 32; height: 16; radius: 2
                            color: index < progress.fraction * 32 ? skin.pal.accent : "#33ffffff"
                        }
                    }
                }
                Row {
                    visible: skin.pal.bar === "moons"
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: (380 - 12 * 20) / 11
                    Repeater {
                        model: 12
                        delegate: Rectangle {
                            id: phase
                            required property int index
                            readonly property real full: Math.max(0, Math.min(1, progress.fraction * 12 - index))
                            width: 20; height: 20; radius: 10
                            color: "transparent"; border.width: 2; border.color: skin.ink
                            Rectangle { anchors.centerIn: parent; width: 20 * Math.sqrt(phase.full); height: width
                                        radius: width / 2; color: skin.ink }
                        }
                    }
                }
                MouseArea {
                    id: seek
                    property real at: 0
                    anchors { fill: parent; topMargin: -4; bottomMargin: -4 }
                    enabled: skin.s.duration > 0
                    cursorShape: Qt.PointingHandCursor
                    preventStealing: true
                    Accessible.role: Accessible.Slider
                    Accessible.name: "Posición de reproducción"
                    function move(x) { at = Math.max(0, Math.min(1, x / width)) }
                    onPressed: m => move(m.x)
                    onPositionChanged: m => move(m.x)
                    onReleased: player.seek(at * skin.s.duration)
                }
            }
            Text { y: 26; text: player.formatTime(seek.pressed ? seek.at * skin.s.duration : skin.s.position)
                   color: skin.dim; font.pixelSize: 13; font.features: ({"tnum": 1}) }
            Text { y: 26; anchors.right: parent.right; text: "-" + player.formatTime(skin.s.duration - skin.s.position)
                   color: skin.dim; font.pixelSize: 13; font.features: ({"tnum": 1}) }
        }

        // ----- the big keys -----------------------------------------------------------
        Rectangle { // the deck of metal keys, or the capsule of gel
            visible: skin.pal.keys === "metal" || skin.look === "bubble"
            x: 34; y: 526; width: 372; height: 82; radius: 41
            color: skin.look === "bubble" ? "#66ffffff" : "#b9bcc2"
            border.color: skin.look === "bubble" ? "#ffffff" : "#e6e8ec"
        }
        Row {
            y: 528; height: 78
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 18
            Key { size: 44; iconName: "shuffle"; on: skin.s.shuffle; tip: "Aleatorio"; plain: skin.pal.keys !== "chunky"
                  onClicked: player.toggleShuffle() }
            Key { size: 54; iconName: "skip-back"; tip: "Anterior"; onClicked: player.previous() }
            Key { size: 74; main: true; iconName: skin.s.paused ? "play" : "pause"
                  tip: skin.s.paused ? "Reproducir" : "Pausar"; onClicked: player.playPause() }
            Key { size: 54; iconName: "skip-forward"; tip: "Siguiente"; enabled: !skin.live || skin.s.hasNext
                  onClicked: player.next() }
            Key { size: 44; iconName: skin.s.repeat === "one" ? "repeat-1" : "repeat"; on: skin.s.repeat !== "off"
                  plain: skin.pal.keys !== "chunky"
                  tip: skin.s.repeat === "off" ? "Repetir: no" : skin.s.repeat === "all" ? "Repetir la lista" : "Repetir este archivo"
                  onClicked: skin.repeatRequested() }
        }

        // ----- everything else --------------------------------------------------------
        Row {
            y: 618
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 3
            Key { size: 40; plain: true; iconName: "rewind"; tip: "Retroceder " + prefs.values.seek_step + " segundos"
                  onClicked: player.seekBy(-prefs.values.seek_step) }
            Key { size: 40; plain: true; iconName: "fast-forward"; tip: "Avanzar " + prefs.values.seek_step + " segundos"
                  onClicked: player.seekBy(prefs.values.seek_step) }
            Key { size: 40; plain: true; label: skin.s.speed + "x"; tip: "Velocidad de reproducción"; onClicked: skin.speedRequested() }
            Key { size: 40; plain: true; iconName: "audio-lines"; on: skin.panel === "audio"; tip: "Audio"
                  onClicked: skin.panelRequested("audio") }
            Key { size: 40; plain: true; iconName: "list"; on: skin.panel === "queue"; tip: "Cola de reproducción"
                  onClicked: skin.panelRequested("queue") }
            Key { size: 40; plain: true; iconName: "settings"; tip: "Al terminar y saltos"; onClicked: skin.optionsRequested() }
            Key { size: 40; plain: true; iconName: "square"; tip: "Detener"; onClicked: player.stop() }
            Key { size: 40; plain: true; iconName: "picture-in-picture-2"; tip: "Minirreproductor"; onClicked: skin.miniRequested() }
            Key { size: 40; plain: true; iconName: "maximize"; tip: "Pantalla completa"; onClicked: skin.fullscreenRequested() }
        }

        // ----- volume -----------------------------------------------------------------
        Item {
            x: 80; y: 666; width: 280; height: 36
            Key {
                size: 36; plain: true
                iconName: skin.s.muted || skin.s.volume === 0 ? "volume-x" : skin.s.volume < 50 ? "volume-1" : "volume-2"
                tip: skin.s.muted ? "Activar sonido" : "Silenciar"
                onClicked: player.toggleMute()
            }
            Item {
                x: 46; width: 180; height: 36
                readonly property real level: skin.s.muted ? 0 : skin.s.volume / 130
                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width; height: 5; radius: 3
                    color: skin.pal.light ? "#33000000" : "#40ffffff"
                    Rectangle { width: parent.width * parent.parent.level; height: 5; radius: 3; color: skin.pal.accent }
                    Rectangle { x: parent.width * parent.parent.level - 6; y: -4; width: 13; height: 13; radius: 7; color: skin.pal.accent }
                }
                MouseArea {
                    id: volumeArea
                    anchors.fill: parent
                    hoverEnabled: true
                    preventStealing: true
                    Accessible.role: Accessible.Slider
                    Accessible.name: "Volumen"
                    function set(x) { player.setVolume(Math.round(Math.max(0, Math.min(1, x / width)) * 130)) }
                    onPressed: m => set(m.x)
                    onPositionChanged: m => { if (pressed) set(m.x) }
                }
            }
            TextInput {
                id: volumeText
                x: 238; width: 36; anchors.verticalCenter: parent.verticalCenter
                horizontalAlignment: TextInput.AlignRight
                text: skin.s.volume
                color: skin.ink; font.pixelSize: 14; selectByMouse: true
                validator: IntValidator { bottom: 0; top: 130 }
                Accessible.name: "Volumen, de 0 a 130"
                onAccepted: { player.setVolume(Number(text)); focus = false }
                onActiveFocusChanged: if (!activeFocus) text = Qt.binding(() => skin.s.volume)
            }
        }
    }

    // A key in the manner of the look: flat, gel, a chunky plastic block or metal.
    component Key: AbstractButton {
        id: key
        property string iconName
        property string label
        property string tip
        property real size: 40
        property bool main: false
        property bool on: false
        property bool plain: false
        property color tone: on ? skin.pal.accent : skin.ink
        readonly property string manner: plain ? "flat" : skin.pal.keys
        width: size
        height: size
        anchors.verticalCenter: parent ? parent.verticalCenter : undefined
        hoverEnabled: skin.live
        focusPolicy: Qt.TabFocus
        opacity: enabled || !skin.live ? 1 : 0.4
        scale: down ? 0.9 : 1
        Behavior on scale { NumberAnimation { duration: Theme.fast } }
        Accessible.role: Accessible.Button
        Accessible.name: tip
        Keys.onReturnPressed: clicked()
        background: Item {
            Rectangle { // what a chunky key stands on
                visible: key.manner === "chunky"
                width: parent.width; height: parent.height; y: key.down ? 1 : 5
                radius: 16; color: "#171929"
            }
            Rectangle {
                width: parent.width; height: parent.height
                y: key.manner === "chunky" && key.down ? 2 : 0
                radius: key.manner === "chunky" ? 16 : width / 2
                color: key.main ? (key.manner === "chunky" ? "#676c9c" : skin.pal.accent)
                     : key.manner === "chunky" ? (key.hovered ? "#5c6190" : "#50547f")
                     : key.manner === "gel" ? (key.hovered ? "#ffffff" : "#b8ffffff")
                     : key.manner === "metal" ? (key.hovered ? "#ffffff" : "#e3e5e9")
                     : key.hovered ? (skin.pal.light ? "#1a000000" : "#26ffffff") : "transparent"
                border.width: key.visualFocus ? 3 : key.manner === "gel" || key.manner === "metal" ? 1 : 0
                border.color: key.visualFocus ? skin.pal.accent : key.manner === "metal" ? "#8a8d95" : "#ffffff"
                Rectangle { // the shine on gel
                    visible: key.manner === "gel"
                    x: parent.width * 0.18; y: 3; width: parent.width * 0.64; height: parent.height * 0.34
                    radius: height / 2; color: "#70ffffff"
                }
            }
        }
        contentItem: Item {
            Icon {
                anchors.centerIn: parent
                anchors.horizontalCenterOffset: key.iconName === "play" ? 2 : 0
                anchors.verticalCenterOffset: key.manner === "chunky" && key.down ? 2 : 0
                visible: key.label === ""
                name: key.iconName
                size: Math.round(key.size * (key.plain ? 0.5 : 0.42))
                color: key.main ? (key.manner === "chunky" ? "#ffffff" : skin.pal.onAccent)
                     : key.manner === "metal" ? (key.on ? "#9a5b00" : "#2b2c31")
                     : key.manner === "gel" ? (key.on ? skin.pal.accent : "#2b3050")
                     : key.tone
            }
            Text { anchors.centerIn: parent; visible: key.label !== ""; text: key.label; color: key.tone
                   font.pixelSize: 14; font.bold: true }
        }
        Tip { text: key.tip; visible: skin.live && key.hovered && key.tip !== "" }
    }
}
