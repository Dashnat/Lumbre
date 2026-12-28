import QtQuick
import QtQuick.Controls.Basic
import "../theme"

// model: [{label, value}]. Set `value`; react to `picked`.
ComboBox {
    id: control
    property var value
    signal picked(var value)

    textRole: "label"
    implicitHeight: 36
    implicitWidth: 180
    focusPolicy: Qt.TabFocus
    currentIndex: {
        const list = control.model || []
        for (let i = 0; i < list.length; i++)
            if (list[i].value === control.value) return i
        return 0
    }
    onActivated: index => control.picked(control.model[index].value)

    background: Rectangle {
        radius: Theme.radiusControl
        color: control.hovered ? Theme.line : Theme.raised
        border.width: control.visualFocus ? 2 : 0
        border.color: Theme.ember
    }
    contentItem: AppText {
        leftPadding: 12
        rightPadding: 28
        text: control.displayText
        verticalAlignment: Text.AlignVCenter
    }
    indicator: Icon {
        x: control.width - width - 10
        anchors.verticalCenter: parent.verticalCenter
        name: "chevron-down"
        size: 15
        color: Theme.muted
    }
    delegate: ItemDelegate {
        id: option
        required property var modelData
        required property int index
        width: control.popup.width - 12
        height: 34
        highlighted: control.highlightedIndex === index
        contentItem: AppText {
            text: option.modelData.label
            verticalAlignment: Text.AlignVCenter
            color: control.currentIndex === option.index ? Theme.accent : Theme.text
        }
        background: Rectangle { radius: 7; color: option.highlighted ? Theme.hover : "transparent" }
    }
    popup: Popup {
        scale: Theme.uiScale
        transformOrigin: Popup.TopLeft
        y: control.height + 4
        width: Math.max(control.width, 180)
        height: Math.min(contentItem.implicitHeight + 12, 340)
        padding: 6
        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: control.popup.visible ? control.delegateModel : null
            currentIndex: control.highlightedIndex
            ScrollBar.vertical: ScrollBar {}
        }
        background: Rectangle { color: Theme.surface; radius: 12; border.color: Theme.line }
    }
}
