import QtQuick
import "../../theme"

// The whole app in small, wearing a theme: side bar, its scene, some tiles and the bar.
Rectangle {
    id: sketch
    property var look
    property bool live: false
    readonly property var tones: look.theme === "light" ? Theme.styles[look.style].light : Theme.styles[look.style].dark
    readonly property var tint: Theme.accents[look.accent]
    readonly property color accent: look.theme === "light" ? tint.onLight : tint.fill
    radius: 10
    color: tones.bg
    clip: true

    Scene {
        x: parent.width * 0.2
        width: parent.width - x; height: parent.height
        kind: sketch.look.id
        visible: kind !== "none"
        live: sketch.live
        t: 2
    }
    Rectangle { // the side bar
        width: parent.width * 0.2; height: parent.height
        color: sketch.tones.side
        Image { x: 9; y: 8; width: 13; height: 13; source: "../../../assets/lumbre.png"; sourceSize: Qt.size(64, 64) }
        Column {
            x: 9; y: 32; spacing: 9
            Repeater {
                model: 5
                delegate: Rectangle { required property int index
                                      width: sketch.width * 0.2 - 20; height: 4; radius: 2
                                      color: index === 0 ? sketch.accent : sketch.tones.line }
            }
        }
    }
    Row { // tiles
        x: parent.width * 0.2 + 12
        y: parent.height * 0.5
        spacing: 7
        Repeater {
            model: 4
            delegate: Rectangle {
                width: (sketch.width * 0.8 - 45) / 4; height: width * 0.72; radius: 5
                color: sketch.tones.surface; border.color: sketch.tones.line
            }
        }
    }
    Rectangle { // the bar at the bottom
        x: parent.width * 0.2 + 8; y: parent.height - height - 7
        width: parent.width * 0.8 - 16; height: 26; radius: 8
        color: sketch.tones.raised
        Rectangle { x: 8; y: 7; width: 12; height: 12; radius: 3; color: sketch.tones.line }
        Rectangle { x: 28; y: 11; width: parent.width - 70; height: 3; radius: 2; color: sketch.tones.line
                    Rectangle { width: parent.width * 0.4; height: 3; radius: 2; color: sketch.accent } }
        Rectangle { x: parent.width - 30; y: 4; width: 18; height: 18; radius: 9; color: sketch.tint.fill }
    }
}