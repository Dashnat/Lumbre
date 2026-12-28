import QtQuick
import QtQuick.Effects
import "../../theme"
import ".."

// The phone look in small, for the Themes page: soft cover behind, big cover, big keys.
Item {
    id: sketch
    property var s
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: "#241a2c" }
            GradientStop { position: 1; color: "#0d1220" }
        }
    }
    Image { id: wash; anchors.fill: parent; source: sketch.s.cover; sourceSize.width: 64
            fillMode: Image.PreserveAspectCrop; asynchronous: true; visible: false }
    MultiEffect { anchors.fill: parent; source: wash; visible: wash.status === Image.Ready
                  autoPaddingEnabled: false; blurEnabled: true; blur: 1; blurMax: 48 }
    Rectangle { anchors.fill: parent; color: "#8c000000" }

    Cover { x: (parent.width - width) / 2; y: 76; width: 354; height: 354; radius: 22; source: sketch.s.cover }
    Text { x: 20; y: 454; width: parent.width - 40; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
           text: sketch.s.title; color: Theme.stageText; font.pixelSize: 24; font.bold: true; font.family: "Figtree" }
    Text { y: 488; width: parent.width; horizontalAlignment: Text.AlignHCenter; text: sketch.s.artist || " "
           color: Theme.stageMuted; font.pixelSize: 14; font.family: "Figtree" }
    Rectangle { x: 48; y: 526; width: parent.width - 96; height: 5; radius: 3; color: "#40ffffff"
                Rectangle { width: parent.width * 0.3; height: 5; radius: 3; color: Theme.ember } }
    Row {
        y: 556; height: 70
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: 34
        Icon { name: "shuffle"; size: 22; color: Theme.stageText; anchors.verticalCenter: parent.verticalCenter }
        Icon { name: "skip-back"; size: 28; color: Theme.stageText; anchors.verticalCenter: parent.verticalCenter }
        Rectangle { width: 68; height: 68; radius: 34; color: Theme.accentFill
                    Icon { anchors.centerIn: parent; name: "pause"; size: 30; color: Theme.accentInk } }
        Icon { name: "skip-forward"; size: 28; color: Theme.stageText; anchors.verticalCenter: parent.verticalCenter }
        Icon { name: "repeat"; size: 22; color: Theme.stageText; anchors.verticalCenter: parent.verticalCenter }
    }
    Row {
        y: 646
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: 24
        Repeater {
            model: ["rewind", "fast-forward", "audio-lines", "list", "settings", "square", "maximize"]
            delegate: Icon { required property string modelData; name: modelData; size: 19; color: Theme.stageText }
        }
    }
    Rectangle { x: 130; y: 694; width: 190; height: 4; radius: 2; color: "#40ffffff"
                Rectangle { width: parent.width * 0.6; height: 4; radius: 2; color: Theme.ember } }
}