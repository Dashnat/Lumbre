import QtQuick
import QtQuick.Effects
import "../theme"

// A card whose background is its own picture, out of focus.
Item {
    id: root
    property string source
    property int radius: Theme.radiusPanel

    Rectangle { anchors.fill: parent; radius: root.radius; color: Theme.surface }
    Image { id: small; anchors.fill: parent; visible: false; source: root.source; sourceSize.width: 96
            fillMode: Image.PreserveAspectCrop; asynchronous: true; layer.enabled: true }
    Item {
        id: mask
        anchors.fill: parent
        visible: false
        layer.enabled: true
        Rectangle { anchors.fill: parent; radius: root.radius }
    }
    MultiEffect {
        anchors.fill: parent
        source: small
        visible: small.status === Image.Ready
        blurEnabled: true
        blur: 1
        blurMax: 48
        autoPaddingEnabled: false
        maskEnabled: true
        maskSource: mask
        opacity: Theme.dark ? 0.38 : 0.22
    }
    Rectangle { anchors.fill: parent; radius: root.radius; color: "transparent"; border.color: Theme.line }
}
