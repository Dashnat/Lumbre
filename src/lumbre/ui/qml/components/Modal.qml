import QtQuick
import QtQuick.Controls.Basic
import "../theme"

Popup {
    id: modal
    property string title
    default property alias content: body.data
    modal: true
    focus: true
    parent: Overlay.overlay // the declaring item has no size of its own
    anchors.centerIn: parent
    scale: Theme.uiScale
    property int preferredWidth: 440
    width: Math.min(preferredWidth, (parent ? parent.width : 480) / Theme.uiScale - 40)
    padding: 22
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    background: Rectangle { color: Theme.surface; radius: Theme.radiusPanel; border.color: Theme.line }
    Overlay.modal: Rectangle { color: "#99000000" }
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.fast }
        NumberAnimation { property: "scale"; from: Theme.uiScale * 0.96; to: Theme.uiScale
                          duration: Theme.animated ? 160 : 0; easing.type: Easing.OutCubic }
    }
    contentItem: Column {
        spacing: 16
        Item {
            width: modal.availableWidth
            height: Math.max(heading.height, shut.visible ? 28 : 0)
            Heading { id: heading; text: modal.title; width: parent.width - (shut.visible ? 40 : 0); wrapMode: Text.Wrap
                      anchors.verticalCenter: parent.verticalCenter }
            IconButton { // the same as Esc: close without doing anything
                id: shut
                visible: modal.closePolicy !== Popup.NoAutoClose
                anchors { right: parent.right; rightMargin: -8; verticalCenter: parent.verticalCenter }
                implicitWidth: 32; implicitHeight: 32; iconSize: 18
                iconName: "x"
                tip: "Cerrar"
                focusPolicy: Qt.NoFocus
                onClicked: modal.close()
            }
        }
        Column { id: body; width: modal.availableWidth; spacing: 14 }
    }
}
