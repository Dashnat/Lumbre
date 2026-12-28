import QtQuick
import QtQuick.Effects
import "../../theme"
import ".."

// What fills the window behind each look.
Item {
    id: back
    property string look
    property var pal
    property string cover
    clip: true

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: back.look === "pocket" ? "#1b1d2b" : back.pal.bg1 }
            GradientStop { position: 1; color: back.look === "pocket" ? "#0c0d14" : back.pal.bg2 }
        }
    }

    // a tiny copy of the cover, blurred: cheap, and drawn only when the song changes
    readonly property bool washed: look === "cover" || look === "phone"
    Image { id: wash; anchors.fill: parent; source: back.washed ? back.cover : ""; sourceSize.width: 64
            fillMode: Image.PreserveAspectCrop; asynchronous: true; visible: false }
    MultiEffect { anchors.fill: parent; source: wash; visible: back.washed && wash.status === Image.Ready
                  autoPaddingEnabled: false; blurEnabled: true; blur: 1; blurMax: 48 }
    Rectangle { anchors.fill: parent; visible: back.washed; color: "#99000000" }

    Repeater { // planks
        model: back.look === "vinyl" ? 14 : 0
        delegate: Rectangle {
            required property int index
            y: (index + 1) * back.height / 14
            width: back.width; height: 2
            color: "#1b0d04"; opacity: 0.6
        }
    }
    Repeater { // scattered hearts
        model: back.look === "candy" ? 36 : 0
        delegate: Icon {
            required property int index
            x: (index * 197 + 31) % Math.max(1, back.width)
            y: (index * 113 + 17) % Math.max(1, back.height)
            size: 12 + index % 4 * 6
            name: "heart-filled"; color: "#ffffff"; opacity: 0.5
            rotation: (index % 5 - 2) * 12
        }
    }
    Repeater { // stars
        model: back.look === "moon" ? 60 : 0
        delegate: Rectangle {
            required property int index
            x: (index * 211 + 47) % Math.max(1, back.width)
            y: (index * 149 + 23) % Math.max(1, back.height)
            width: index % 7 === 0 ? 3 : 1.5; height: width; radius: width / 2
            color: "#ffffff"; opacity: 0.28 + index % 3 * 0.12
        }
    }
}
