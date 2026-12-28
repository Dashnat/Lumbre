import QtQuick
import "../../theme"

// A record or a CD that turns while the song plays. It is drawn once and only rotated.
Item {
    id: disc
    property string source
    property bool vinyl: true     // grooves and a paper label; otherwise the art is the whole disc
    property bool turning: false
    property bool paused: false
    height: width

    Item {
        id: face
        anchors.fill: parent
        layer.enabled: true
        layer.smooth: true
        NumberAnimation on rotation {
            running: disc.turning && Theme.animated
            paused: running && disc.paused
            from: 0; to: 360; duration: disc.vinyl ? 3600 : 2600; loops: Animation.Infinite
        }
        Rectangle { visible: disc.vinyl; anchors.fill: parent; radius: width / 2; color: "#101012"; antialiasing: true }
        Repeater {
            model: disc.vinyl ? 9 : 0
            delegate: Rectangle {
                required property int index
                anchors.centerIn: parent
                width: face.width * (0.96 - index * 0.062)
                height: width; radius: width / 2
                color: "transparent"
                border.color: index % 3 === 0 ? "#2e2e33" : "#1f1f23"
                antialiasing: true
            }
        }
        Cover { // the label, or the printed side of the CD
            anchors.centerIn: parent
            width: face.width * (disc.vinyl ? 0.42 : 1)
            height: width; radius: width / 2
            source: disc.source
        }
        Rectangle { // the middle
            anchors.centerIn: parent
            width: face.width * (disc.vinyl ? 0.035 : 0.19); height: width; radius: width / 2
            color: disc.vinyl ? "#d8d8dc" : "#1b1c21"
            border.width: disc.vinyl ? 0 : width * 0.17
            border.color: "#b0ffffff"
            antialiasing: true
        }
    }
    // the light stays put while the disc turns under it
    Rectangle {
        anchors.fill: parent; radius: width / 2; antialiasing: true
        color: "transparent"
        border.color: "#38ffffff"
    }
}
