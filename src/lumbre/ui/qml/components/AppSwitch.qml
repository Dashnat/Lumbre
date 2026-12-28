import QtQuick
import QtQuick.Controls.Basic
import "../theme"

Switch {
    id: control
    focusPolicy: Qt.TabFocus
    spacing: 12
    padding: 4
    indicator: Rectangle {
        x: control.leftPadding
        anchors.verticalCenter: parent.verticalCenter
        width: 38
        height: 22
        radius: 11
        color: control.checked ? Theme.accentFill : Theme.raised
        border.color: control.visualFocus ? Theme.ember : Theme.line
        border.width: control.visualFocus ? 2 : 1
        Rectangle { // the knob stretches while pressed
            x: control.checked ? 35 - width : 3
            y: 3
            width: control.down ? 20 : 16
            height: 16
            radius: 8
            color: control.checked ? Theme.accentInk : Theme.muted
            Behavior on x { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutCubic } }
            Behavior on width { NumberAnimation { duration: Theme.fast } }
        }
    }
    contentItem: AppText {
        leftPadding: control.indicator.width + control.spacing
        text: control.text
        verticalAlignment: Text.AlignVCenter
        wrapMode: Text.Wrap
    }
}
