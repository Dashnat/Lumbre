import QtQuick
import "../../theme"

// The sweep of colour that carries one theme into the next: the change is made while
// the window is covered. With animations off it just changes.
Item {
    id: wipe
    property color ink: Theme.accent
    property var change: null
    visible: false

    function run(colour, apply) {
        sweep.stop()
        if (change) { change(); change = null } // one was on its way
        if (!Theme.animated) { apply(); return }
        ink = colour
        change = apply
        band.x = -band.width
        visible = true
        sweep.start()
    }

    Item {
        id: band
        width: wipe.width + 2 * edge
        height: wipe.height
        readonly property real edge: wipe.height * 0.3
        Rectangle { // slanted: a tall rectangle turned a little
            x: band.edge / 2
            y: -wipe.height * 0.2
            width: wipe.width + band.edge
            height: wipe.height * 1.4
            rotation: 12
            antialiasing: true
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#00000000" }
                GradientStop { position: 0.08; color: wipe.ink }
                GradientStop { position: 0.3; color: Qt.darker(wipe.ink, 1.7) }
                GradientStop { position: 0.7; color: Qt.darker(wipe.ink, 1.7) }
                GradientStop { position: 0.92; color: wipe.ink }
                GradientStop { position: 1; color: "#00000000" }
            }
        }
    }
    MouseArea { anchors.fill: parent; enabled: wipe.visible }

    SequentialAnimation {
        id: sweep
        NumberAnimation { target: band; property: "x"; from: -band.width - band.edge; to: -band.edge; duration: 280; easing.type: Easing.InCubic }
        ScriptAction { script: { if (wipe.change) wipe.change(); wipe.change = null } }
        PauseAnimation { duration: 60 }
        NumberAnimation { target: band; property: "x"; to: wipe.width + band.edge; duration: 340; easing.type: Easing.OutCubic }
        ScriptAction { script: wipe.visible = false }
    }
}
