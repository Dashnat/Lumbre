import QtQuick
import QtQuick.Controls.Basic
import "../theme"

// The accent colour, one dot each. The chosen one says so with a tick and a ring,
// not with colour alone.
Row {
    id: root
    property string value
    signal picked(string value)
    spacing: 8

    Repeater {
        model: Object.keys(Theme.accents)
        delegate: AbstractButton {
            id: dot
            required property string modelData
            readonly property var tone: Theme.accents[modelData]
            readonly property bool chosen: root.value === modelData
            width: 34
            height: 34
            focusPolicy: Qt.TabFocus
            hoverEnabled: true
            Accessible.name: "Color " + tone.name
            Accessible.checked: chosen
            Keys.onReturnPressed: clicked()
            onClicked: root.picked(modelData)
            background: Rectangle {
                radius: width / 2
                color: "transparent"
                border.width: dot.chosen || dot.visualFocus ? 2 : 0
                border.color: Theme.text
            }
            contentItem: Item {
                Rectangle {
                    anchors.centerIn: parent
                    width: 24
                    height: 24
                    radius: 12
                    color: dot.tone.fill
                    scale: dot.down ? 0.9 : dot.hovered ? 1.1 : 1
                    Behavior on scale { NumberAnimation { duration: Theme.fast } }
                    Icon { anchors.centerIn: parent; visible: dot.chosen; name: "check"; size: 15; color: dot.tone.ink }
                }
            }
            Tip { text: dot.tone.name; visible: dot.hovered }
        }
    }
}
