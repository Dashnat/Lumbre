import QtQuick
import QtQuick.Controls.Basic
import "../theme"

Menu {
    id: menu
    padding: 6
    implicitWidth: 240
    scale: Theme.uiScale
    transformOrigin: Popup.TopLeft
    // it grows out of the point that opened it, fast at first and settling at the end
    enter: Transition {
        NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.fast }
        NumberAnimation { property: "scale"; from: Theme.uiScale * 0.92; to: Theme.uiScale
                          duration: Theme.animated ? 160 : 0; easing.type: Easing.OutCubic }
    }
    delegate: AppMenuItem {}
    background: Rectangle {
        implicitWidth: 240
        color: Theme.surface
        radius: Math.min(14, Theme.radiusControl + 2)
        border.color: Theme.line
    }
}
