import QtQuick
import "../theme"

// The picture of what you open, travelling: it grows from its tile to the whole window,
// and on the way out it shrinks back to where it is kept.
Item {
    id: flight
    property bool opening: false   // what was on screen stays there until the picture arrives
    property var goal: null        // () => rect, asked a frame later, when pages are laid out
    visible: false

    function rise(from, source, to) { start(from, source, to, true) }
    function fall(from, source, to) { start(from, source, to, false) }
    // the largest rectangle of the picture's shape that fits the window
    function fitted() {
        const shape = shot.implicitHeight > 0 ? shot.implicitWidth / shot.implicitHeight : 16 / 9
        const w = width / height > shape ? height * shape : width
        const h = w / shape
        return Qt.rect((width - w) / 2, (height - h) / 2, w, h)
    }

    function start(from, source, to, rising) {
        move.stop(); land.stop()
        shot.source = source
        const at = typeof from === "function" ? from() : from
        card.x = at.x; card.y = at.y; card.width = at.width; card.height = at.height
        shade.opacity = rising ? 0 : 1
        opacity = 1
        opening = rising
        goal = to
        visible = true
        begin.restart()
    }

    Timer {
        id: begin
        interval: 16
        onTriggered: {
            const to = flight.goal()
            toX.to = to.x; toY.to = to.y; toWidth.to = to.width; toHeight.to = to.height
            toShade.to = flight.opening ? 1 : 0
            move.restart()
        }
    }

    Rectangle { id: shade; anchors.fill: parent; color: "#000000" }
    Rectangle {
        id: card
        color: "#000000"
        clip: true
        Image { id: shot; anchors.fill: parent; cache: false; fillMode: Image.PreserveAspectCrop }
    }
    MouseArea { anchors.fill: parent; enabled: flight.opening } // nothing to press until it lands

    ParallelAnimation {
        id: move
        readonly property int time: 360
        NumberAnimation { id: toX; target: card; property: "x"; duration: move.time; easing.type: Easing.OutCubic }
        NumberAnimation { id: toY; target: card; property: "y"; duration: move.time; easing.type: Easing.OutCubic }
        NumberAnimation { id: toWidth; target: card; property: "width"; duration: move.time; easing.type: Easing.OutCubic }
        NumberAnimation { id: toHeight; target: card; property: "height"; duration: move.time; easing.type: Easing.OutCubic }
        NumberAnimation { id: toShade; target: shade; property: "opacity"; duration: move.time; easing.type: Easing.OutCubic }
        onFinished: land.restart()
    }
    SequentialAnimation {
        id: land
        PauseAnimation { duration: flight.opening ? 80 : 0 }
        ScriptAction { script: flight.opening = false }
        NumberAnimation { target: flight; property: "opacity"; to: 0; duration: 180 }
        ScriptAction { script: { flight.visible = false; shot.source = "" } }
    }
}
