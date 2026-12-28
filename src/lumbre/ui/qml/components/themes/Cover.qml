import QtQuick
import QtQuick.Effects
import "../../theme"
import ".."

// The cover of the song with rounded corners, or a warm placeholder with a note.
Item {
    id: cover
    property string source
    property real radius: 18
    readonly property bool ready: art.status === Image.Ready

    Rectangle {
        anchors.fill: parent
        radius: cover.radius
        visible: !cover.ready
        gradient: Gradient {
            GradientStop { position: 0; color: "#e8434c" }
            GradientStop { position: 1; color: "#f7a928" }
        }
        Icon { anchors.centerIn: parent; name: "music"; size: parent.width * 0.3; color: "white" }
    }
    Item {
        id: shape
        anchors.fill: parent
        visible: false
        layer.enabled: true
        layer.smooth: true
        Rectangle { anchors.fill: parent; radius: cover.radius; antialiasing: true }
    }
    Image { id: art; anchors.fill: parent; visible: false; source: cover.source; asynchronous: true
            fillMode: Image.PreserveAspectCrop; sourceSize.width: 720; layer.enabled: true }
    MultiEffect { anchors.fill: parent; source: art; visible: cover.ready; maskEnabled: true; maskSource: shape
                  maskThresholdMin: 0.5; maskSpreadAtMin: 1 }
}
