import QtQuick
import "../../theme"
import ".."

// The classic song screen in small, for the Themes page: cover in the middle, bar below.
Rectangle {
    id: sketch
    property var s
    gradient: Gradient {
        GradientStop { position: 0; color: "#241a2c" }
        GradientStop { position: 1; color: "#0d1220" }
    }
    Cover { x: (parent.width - width) / 2; y: 120; width: 300; height: 300; radius: 24; source: sketch.s.cover }
    Text { y: 448; width: parent.width - 40; x: 20; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
           text: sketch.s.title; color: Theme.stageText; font.pixelSize: 26; font.bold: true; font.family: "Figtree" }
    Text { y: 486; width: parent.width; horizontalAlignment: Text.AlignHCenter; text: sketch.s.artist || " "
           color: Theme.stageMuted; font.pixelSize: 16; font.family: "Figtree" }
    Rectangle { x: 24; y: parent.height - 104; width: parent.width - 48; height: 5; radius: 3; color: "#40ffffff"
                Rectangle { width: parent.width * 0.3; height: 5; radius: 3; color: Theme.ember } }
    Row {
        x: 24; y: parent.height - 78
        spacing: 26
        Repeater {
            model: ["skip-back", "pause", "skip-forward", "volume-2", "audio-lines", "list", "settings", "maximize"]
            delegate: Icon { required property string modelData; name: modelData; size: 28; color: Theme.stageText }
        }
    }
}