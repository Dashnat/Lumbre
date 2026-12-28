import QtQuick
import QtQuick.Controls.Basic
import "../theme"

// Repeat nothing, this file, or the whole queue: each one said in words.
AppMenu {
    id: menu
    implicitWidth: 250
    Repeater {
        model: [{v: "off", t: "No repetir", i: "x"},
                {v: "one", t: "Repetir este archivo", i: "repeat-1"},
                {v: "all", t: "Repetir la lista completa", i: "repeat"}]
        delegate: AppMenuItem {
            required property var modelData
            text: modelData.t
            iconName: modelData.i
            checkable: true
            checked: player.state.repeat === modelData.v
            onTriggered: player.setRepeat(modelData.v)
        }
    }
}
