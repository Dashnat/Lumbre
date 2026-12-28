import QtQuick
import QtQuick.Controls.Basic
import "../theme"

Slider {
    id: control
    property bool overMedia: false
    property bool centered: false // fill from the middle, for -x..+x ranges
    implicitHeight: orientation === Qt.Horizontal ? 24 : 120
    implicitWidth: orientation === Qt.Horizontal ? 160 : 24
    focusPolicy: Qt.TabFocus
    live: true

    background: Item {
        readonly property bool horizontal: control.orientation === Qt.Horizontal
        x: control.leftPadding
        y: control.topPadding
        width: control.availableWidth
        height: control.availableHeight
        Rectangle {
            anchors.centerIn: parent
            width: parent.horizontal ? parent.width : 4
            height: parent.horizontal ? 4 : parent.height
            radius: 2
            color: control.overMedia ? "#40ffffff" : Theme.line
        }
        Rectangle {
            readonly property real origin: control.centered ? 0.5 : 0
            readonly property real at: control.visualPosition
            visible: parent.horizontal
            x: Math.min(origin, at) * parent.width
            width: Math.abs(at - origin) * parent.width
            anchors.verticalCenter: parent.verticalCenter
            height: 4
            radius: 2
            color: control.overMedia ? Theme.ember : Theme.accent
        }
        Rectangle {
            visible: !parent.horizontal
            y: Math.min(0.5, control.visualPosition) * parent.height
            height: Math.abs(control.visualPosition - 0.5) * parent.height
            anchors.horizontalCenter: parent.horizontalCenter
            width: 4
            radius: 2
            color: control.overMedia ? Theme.ember : Theme.accent
        }
    }
    handle: Rectangle {
        readonly property bool horizontal: control.orientation === Qt.Horizontal
        x: control.leftPadding + (horizontal ? control.visualPosition * (control.availableWidth - width)
                                             : (control.availableWidth - width) / 2)
        y: control.topPadding + (horizontal ? (control.availableHeight - height) / 2
                                            : control.visualPosition * (control.availableHeight - height))
        width: 14
        height: 14
        radius: 7
        color: control.overMedia || Theme.dark ? "#ffffff" : Theme.accent
        border.width: control.visualFocus ? 3 : 0
        border.color: Theme.ember
    }
}
