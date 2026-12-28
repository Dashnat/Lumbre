import QtQuick
import "../theme"

// The progress bar. Its playhead glows like an ember: Lumbre's signature.
Item {
    id: bar
    property real position: 0
    property real duration: 0
    property string previewSource: ""
    readonly property bool scrubbing: mouse.pressed
    property real scrubTo: 0
    property real hoverTime: 0
    readonly property real shown: scrubbing ? scrubTo : position
    readonly property real fraction: duration > 0 ? Math.max(0, Math.min(1, shown / duration)) : 0

    implicitHeight: 24
    enabled: duration > 0
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider
    Accessible.name: "Posición de reproducción " + player.formatTime(position) + " de " + player.formatTime(duration)

    function timeAt(x) { return Math.max(0, Math.min(1, x / width)) * duration }

    Rectangle {
        id: track
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width
        height: mouse.containsMouse || bar.scrubbing || bar.activeFocus ? 6 : 4
        radius: height / 2
        color: "#40ffffff"
        Behavior on height { NumberAnimation { duration: Theme.fast } }
        Rectangle { // hovered span
            visible: mouse.containsMouse
            width: parent.width * (bar.duration > 0 ? bar.hoverTime / bar.duration : 0)
            height: parent.height; radius: parent.radius; color: "#30ffffff"
        }
        Rectangle { width: parent.width * bar.fraction; height: parent.height; radius: parent.radius; color: Theme.ember }
    }
    Item {
        x: bar.fraction * bar.width
        anchors.verticalCenter: parent.verticalCenter
        Rectangle { anchors.centerIn: parent; width: 34; height: 34; radius: 17; color: Qt.alpha(Theme.ember, 0.13) }
        Rectangle { anchors.centerIn: parent; width: 22; height: 22; radius: 11; color: Qt.alpha(Theme.ember, 0.28) }
        Rectangle { anchors.centerIn: parent; width: 13; height: 13; radius: 7; color: Qt.lighter(Theme.ember, 1.45)
                    border.width: bar.activeFocus ? 3 : 0; border.color: "white" }
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        anchors.topMargin: -6
        anchors.bottomMargin: -6
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        preventStealing: true
        onPositionChanged: m => {
            bar.hoverTime = bar.timeAt(m.x)
            if (pressed) bar.scrubTo = bar.hoverTime
            if (!throttle.running) throttle.start()
        }
        onPressed: m => { bar.scrubTo = bar.timeAt(m.x); bar.hoverTime = bar.scrubTo }
        onReleased: player.seek(bar.scrubTo)
    }
    Timer {
        id: throttle
        interval: 110
        onTriggered: {
            if (mouse.pressed) player.seek(bar.scrubTo)
            if (mouse.containsMouse || mouse.pressed) player.requestPreview(bar.hoverTime)
        }
    }

    Rectangle { // preview bubble
        visible: (mouse.containsMouse || mouse.pressed) && bar.duration > 0
        width: bar.previewSource ? 272 : stamp.implicitWidth + 20
        height: bar.previewSource ? 182 : 28
        x: Math.max(0, Math.min(bar.width - width, (bar.duration > 0 ? bar.hoverTime / bar.duration : 0) * bar.width - width / 2))
        y: -height - 10
        radius: Theme.radiusMedia
        color: Theme.glass
        border.color: "#33ffffff"
        Image {
            anchors { fill: parent; margins: 4; bottomMargin: 24 }
            visible: bar.previewSource !== ""
            source: bar.previewSource
            cache: false
            fillMode: Image.PreserveAspectFit
        }
        AppText {
            id: stamp
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 5 }
            text: player.formatTime(bar.hoverTime)
            color: Theme.stageText
            font.pixelSize: Theme.small
            font.features: ({"tnum": 1})
        }
    }
}
