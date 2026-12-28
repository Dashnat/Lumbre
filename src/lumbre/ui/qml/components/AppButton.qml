import QtQuick
import QtQuick.Controls.Basic
import "../theme"

AbstractButton {
    id: control
    property string iconName
    property string variant: "secondary" // primary | secondary | outline | quiet | danger
    property bool overMedia: false
    property bool bare: false // something else draws the background of a primary

    implicitHeight: 38
    implicitWidth: row.implicitWidth + (text ? 30 : 16)
    focusPolicy: Qt.TabFocus
    hoverEnabled: true
    opacity: enabled ? 1 : 0.4
    scale: down ? 0.96 : 1 // it gives a little under the finger
    Behavior on scale { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutCubic } }
    Accessible.role: Accessible.Button
    Accessible.name: text
    Keys.onReturnPressed: clicked()

    readonly property color ink: variant === "primary" ? Theme.accentInk
        : variant === "danger" ? Theme.danger : overMedia ? Theme.stageText : Theme.text

    background: Rectangle {
        radius: Theme.radiusControl
        color: control.variant === "primary"
               ? (control.bare ? "transparent" : control.down ? Theme.accentPress : control.hovered ? Theme.accentHover : Theme.accentFill)
               : control.variant === "outline" ? (control.hovered ? Theme.accentSoft : Theme.surface)
               : control.down ? (control.overMedia ? "#40ffffff" : Theme.pressed)
               : control.hovered ? (control.overMedia ? "#30ffffff" : Theme.line)
               : control.variant === "quiet" ? "transparent"
               : control.overMedia ? "#1affffff" : Theme.raised
        border.width: control.visualFocus ? 2
                      : control.variant === "outline" || (control.variant === "secondary" && !control.overMedia) ? 1 : 0
        border.color: control.visualFocus ? (control.variant === "primary" ? Theme.text : Theme.ember)
                      : control.variant === "outline" ? Theme.accent : Theme.line
    }
    contentItem: Item {
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 8
            Icon {
                visible: control.iconName !== ""
                name: control.iconName
                color: control.ink
                size: 17
                anchors.verticalCenter: parent.verticalCenter
            }
            AppText {
                visible: text !== ""
                text: control.text
                color: control.ink
                font.weight: Font.DemiBold
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }
}
