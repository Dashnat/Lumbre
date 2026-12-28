import QtQuick
import QtQuick.Controls.Basic
import "../theme"

MenuItem {
    id: item
    property string iconName
    property bool destructive: false
    implicitHeight: visible ? 34 : 0
    padding: 8
    readonly property color ink: destructive ? Theme.danger : Theme.text
    arrow: Icon {
        x: item.width - width - 8
        anchors.verticalCenter: parent.verticalCenter
        visible: item.subMenu !== null
        name: "chevron-right"
        size: 15
        color: Theme.muted
    }
    indicator: Icon {
        x: item.width - width - 10
        anchors.verticalCenter: parent.verticalCenter
        visible: item.checked
        name: "check"
        size: 16
        color: Theme.accent
    }
    contentItem: Row {
        spacing: 10
        opacity: item.enabled ? 1 : 0.4
        Icon { name: item.iconName; visible: item.iconName !== ""; size: 16; color: item.ink
               anchors.verticalCenter: parent.verticalCenter }
        AppText { text: item.text; color: item.ink; anchors.verticalCenter: parent.verticalCenter
                width: Math.min(implicitWidth, item.width - 70) }
    }
    background: Rectangle { radius: 7; color: item.highlighted ? Theme.hover : "transparent" }
}
