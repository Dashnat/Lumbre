import QtQuick
import QtQuick.Controls.Basic
import "../theme"

// The flame and the name. They light up when the window opens and again under the
// pointer; still the rest of the time. Pressing them goes home.
AbstractButton {
    id: brand
    property bool named: true
    padding: 0
    implicitWidth: row.implicitWidth
    implicitHeight: 40
    hoverEnabled: true
    focusPolicy: Qt.TabFocus
    Accessible.name: "Lumbre: ir a Inicio"
    onHoveredChanged: if (hovered) light()
    Component.onCompleted: light()
    function light() {
        if (!Theme.animated || lighting.running) return
        lighting.restart()
    }

    // one value runs from 0 to 1; the flame and each letter take their turn in it
    property real run: 1
    NumberAnimation { id: lighting; target: brand; property: "run"; from: 0; to: 1; duration: 900 }
    function turn(start, length) { return Math.max(0, Math.min(1, (run - start) / length)) }
    function hop(t) { return Math.sin(t * Math.PI) }

    HoverHandler { cursorShape: Qt.PointingHandCursor }
    background: Rectangle {
        radius: Theme.radiusControl
        color: "transparent"
        border.width: brand.visualFocus ? 2 : 0
        border.color: Theme.accent
    }
    contentItem: Row {
        id: row
        spacing: 10
        Item {
            width: 38; height: 38
            anchors.verticalCenter: parent.verticalCenter
            // the warmth around the flame: flat circles, no shader
            Repeater {
                model: 3
                delegate: Rectangle {
                    required property int index
                    anchors.centerIn: parent
                    width: 38 + index * 7 + brand.hop(brand.turn(0, 0.7)) * (index + 1) * 5
                    height: width
                    radius: width / 2
                    color: Theme.accentFill
                    opacity: (brand.hovered ? 0.11 : 0.07) - index * 0.018
                }
            }
            Image {
                anchors.centerIn: parent
                width: 34; height: 34
                source: "../../assets/lumbre.png"
                sourceSize: Qt.size(96, 96)
                smooth: true
                mipmap: true
                transformOrigin: Item.Bottom
                scale: 1 + brand.hop(brand.turn(0, 0.45)) * 0.16
                rotation: Math.sin(brand.turn(0, 0.6) * Math.PI * 4) * 7 * (1 - brand.turn(0, 0.6))
            }
        }
        Row {
            visible: brand.named
            anchors.verticalCenter: parent.verticalCenter
            Repeater {
                model: "Lumbre".split("")
                delegate: Heading {
                    required property int index
                    required property string modelData
                    // the name warms up letter by letter, from the text colour to the accent
                    readonly property real warm: index / 5
                    text: modelData
                    font.pixelSize: 26
                    font.weight: Font.ExtraBold
                    color: Qt.rgba(Theme.text.r + (Theme.accent.r - Theme.text.r) * warm,
                                   Theme.text.g + (Theme.accent.g - Theme.text.g) * warm,
                                   Theme.text.b + (Theme.accent.b - Theme.text.b) * warm, 1)
                    transform: Translate { y: -7 * brand.hop(brand.turn(0.15 + index * 0.09, 0.3)) }
                }
            }
        }
    }
}
