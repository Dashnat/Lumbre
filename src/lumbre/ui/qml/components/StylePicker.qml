import QtQuick
import QtQuick.Controls.Basic
import "../theme"

// Every complete style as a small drawing of the app, painted with its own colours
// and corners, so you see it before you choose it.
Flow {
    id: root
    property string value
    signal picked(string value)
    spacing: 12

    Repeater {
        model: Object.keys(Theme.styles)
        delegate: AbstractButton {
            id: choice
            required property string modelData
            readonly property var look: Theme.styles[modelData]
            readonly property var tones: Theme.dark ? look.dark : look.light
            readonly property bool chosen: root.value === modelData
            width: 200
            height: 176
            focusPolicy: Qt.TabFocus
            hoverEnabled: true
            Accessible.name: "Estilo " + look.name
            Accessible.checked: chosen
            Keys.onReturnPressed: clicked()
            onClicked: root.picked(modelData)
            background: Rectangle {
                radius: Theme.radiusPanel
                color: choice.hovered ? Theme.hover : "transparent"
                border.width: choice.chosen || choice.visualFocus ? 2 : 1
                border.color: choice.chosen || choice.visualFocus ? Theme.accent : Theme.line
            }
            contentItem: Item {
                Rectangle { // the little window
                    x: 4; y: 4
                    width: parent.width - 8
                    height: 104
                    radius: choice.look.radius[0]
                    color: choice.tones.bg
                    border.color: choice.tones.line
                    Rectangle { x: 1; y: 1; width: 40; height: parent.height - 2; color: choice.tones.side
                                radius: choice.look.radius[0] }
                    Repeater {
                        model: 3
                        delegate: Rectangle {
                            required property int index
                            x: 8; y: 14 + index * 13; width: 26; height: 7
                            radius: Math.min(3.5, choice.look.radius[1] / 2)
                            color: index === 0 ? Theme.accentFill : choice.tones.raised
                        }
                    }
                    Repeater {
                        model: 3
                        delegate: Rectangle {
                            required property int index
                            x: 50 + index * 43; y: 14; width: 37; height: 40
                            radius: Math.min(12, choice.look.radius[0])
                            color: choice.tones.raised
                        }
                    }
                    Rectangle {
                        x: 50; y: 68; width: parent.width - 60; height: 26
                        radius: Math.min(13, choice.look.radius[2])
                        color: choice.tones.surface
                        border.color: choice.tones.line
                        Rectangle { x: parent.width - 22; anchors.verticalCenter: parent.verticalCenter
                                    width: 16; height: 16; radius: Math.min(8, choice.look.radius[1])
                                    color: Theme.accentFill }
                        Rectangle { x: 10; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 46
                                    height: 3; radius: 2; color: choice.tones.line
                                    Rectangle { width: parent.width * 0.4; height: 3; radius: 2; color: Theme.accentFill } }
                    }
                }
                Row {
                    x: 8
                    y: 115
                    spacing: 6
                    Icon { visible: choice.chosen; name: "check"; size: 15; color: Theme.accent
                           anchors.verticalCenter: parent.verticalCenter }
                    AppText { text: choice.look.name; font.weight: Font.DemiBold }
                }
                AppText { x: 8; y: 136; width: parent.width - 16; text: choice.look.hint; color: Theme.muted
                          font.pixelSize: Theme.small; wrapMode: Text.Wrap; maximumLineCount: 2 }
            }
        }
    }
}
