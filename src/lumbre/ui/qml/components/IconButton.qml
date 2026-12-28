import QtQuick
import QtQuick.Controls.Basic
import "../theme"

AbstractButton {
    id: control
    property string iconName
    property string tip
    property bool active: false
    property bool overMedia: false
    property int iconSize: 20

    implicitWidth: 38
    implicitHeight: 38
    focusPolicy: Qt.TabFocus
    hoverEnabled: true
    opacity: enabled ? 1 : 0.35
    scale: down ? 0.92 : 1
    Behavior on scale { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutCubic } }
    Accessible.role: Accessible.Button
    Accessible.name: tip
    Keys.onReturnPressed: clicked()

    background: Rectangle {
        radius: Theme.radiusControl
        color: control.down ? (control.overMedia ? "#40ffffff" : Theme.pressed)
             : control.hovered ? (control.overMedia ? "#26ffffff" : Theme.hover)
             : control.active ? Theme.accentSoft : "transparent"
        border.width: control.visualFocus ? 2 : 0
        border.color: Theme.ember
    }
    contentItem: Item {
        Icon {
            anchors.centerIn: parent
            // a triangle centred by its box looks shifted to the left
            anchors.horizontalCenterOffset: control.iconName === "play" ? 1.5 : 0
            name: control.iconName
            size: control.iconSize
            color: control.active ? (control.overMedia ? Theme.ember : Theme.accent)
                 : control.overMedia ? Theme.stageText : Theme.text
        }
    }
    Tip { text: control.tip; visible: control.hovered && control.tip !== "" }
}
