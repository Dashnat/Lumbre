import QtQuick
import QtQuick.Controls.Basic
import "../theme"

TextField {
    id: control
    property string iconName
    implicitHeight: 38
    implicitWidth: 240
    color: Theme.text
    placeholderTextColor: Theme.muted
    selectionColor: Theme.accentFill
    selectedTextColor: Theme.accentInk
    font.family: Theme.ui
    font.pixelSize: Theme.body
    leftPadding: iconName ? 36 : 12
    verticalAlignment: TextInput.AlignVCenter
    background: Rectangle {
        radius: Theme.radiusControl
        color: Theme.raised
        border.width: control.activeFocus ? 2 : 0
        border.color: Theme.accent
        Icon {
            visible: control.iconName !== ""
            x: 11
            anchors.verticalCenter: parent.verticalCenter
            name: control.iconName
            size: 16
            color: Theme.muted
        }
    }
}
