import QtQuick
import QtQuick.Controls.Basic
import "../theme"

// How a collection is shown, and how big its tiles are.
Row {
    id: root
    property string mode: "large"
    signal picked(string mode)
    spacing: 8
    readonly property var modes: [
        {value: "large", label: "Iconos grandes", icon: "layout-grid"},
        {value: "small", label: "Iconos pequeños", icon: "grid-3x3"},
        {value: "image", label: "Solo imagen", icon: "image"},
        {value: "text", label: "Solo texto", icon: "layout-list"}]
    readonly property var chosen: modes.find(m => m.value === mode) || modes[0]

    AppButton {
        text: root.chosen.label
        iconName: root.chosen.icon
        Accessible.name: "Vista: " + root.chosen.label
        onClicked: views.popup()
        AppMenu {
            id: views
            Repeater {
                model: root.modes
                delegate: AppMenuItem {
                    required property var modelData
                    text: modelData.label
                    iconName: modelData.icon
                    checkable: true
                    checked: root.mode === modelData.value
                    onTriggered: root.picked(modelData.value)
                }
            }
        }
    }
    AppSlider {
        visible: root.mode !== "text"
        width: 120
        anchors.verticalCenter: parent.verticalCenter
        readonly property string key: "tile_" + (root.mode === "text" ? "large" : root.mode)
        from: root.mode === "small" ? 96 : 120
        to: root.mode === "small" ? 190 : 380
        stepSize: 2
        value: prefs.values[key]
        Accessible.name: "Tamaño de las miniaturas"
        onMoved: prefs.set(key, Math.round(value))
    }
}
