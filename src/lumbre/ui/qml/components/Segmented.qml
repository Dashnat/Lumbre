import QtQuick
import "../theme"

// A small set of exclusive choices. options: [{label, value}]
Rectangle {
    id: root
    property var options: []
    property var value
    property bool overMedia: false
    signal picked(var value)
    implicitWidth: row.implicitWidth + 8
    implicitHeight: 36
    radius: Theme.radiusControl
    color: overMedia ? "#1affffff" : Theme.raised
    property Item chosen // the button of the value: the mark slides to it

    Rectangle {
        visible: !!root.chosen && root.chosen.on // a value none of them has: no mark
        x: root.chosen ? row.x + root.chosen.x : 0
        y: row.y
        width: root.chosen ? root.chosen.width : 0
        height: 28
        radius: Theme.radiusControl
        color: Theme.accentFill
        Behavior on x { enabled: Theme.fading; NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
        Behavior on width { enabled: Theme.fading; NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
    }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 2
        Repeater {
            model: root.options
            delegate: AppButton {
                id: option
                required property var modelData
                readonly property bool on: root.value === modelData.value
                onOnChanged: if (on) root.chosen = option
                Component.onCompleted: if (on) root.chosen = option
                bare: true
                text: modelData.label
                implicitHeight: 28
                overMedia: root.overMedia
                variant: on ? "primary" : "quiet"
                Accessible.checked: on
                onClicked: root.picked(modelData.value)
            }
        }
    }
}
