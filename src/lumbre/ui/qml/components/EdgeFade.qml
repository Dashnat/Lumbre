import QtQuick
import "../theme"

// A soft edge over a row that scrolls sideways: it says there is more that way.
Rectangle {
    id: fade
    property bool atRight: false
    property bool shown: false
    width: 36
    opacity: shown ? 1 : 0
    visible: opacity > 0
    Behavior on opacity { NumberAnimation { duration: Theme.slow } }
    gradient: Gradient {
        orientation: Gradient.Horizontal
        GradientStop { position: 0; color: Qt.alpha(Theme.bg, fade.atRight ? 0 : 1) }
        GradientStop { position: 1; color: Qt.alpha(Theme.bg, fade.atRight ? 1 : 0) }
    }
}
