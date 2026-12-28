import QtQuick
import QtQuick.Controls.Basic
import "../theme"

ScrollBar {
    id: bar
    padding: 3
    visible: size < 1
    contentItem: Rectangle {
        implicitWidth: 6
        implicitHeight: 6
        radius: 3
        color: Theme.muted
        opacity: bar.pressed ? 0.8 : bar.active || bar.hovered ? 0.5 : 0.2
    }
}
