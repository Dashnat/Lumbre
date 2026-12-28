import QtQuick
import QtQuick.Controls.Basic
import "../theme"

// The number next to a slider: click it and type the exact value you want.
TextField {
    id: field
    property real value: 0
    property real from: -100
    property real to: 100
    property int decimals: 0
    property string suffix
    property bool overMedia: true
    signal picked(real value)

    function written() { return value.toFixed(decimals) + suffix }
    function refresh() { if (!activeFocus) text = written() }
    onValueChanged: refresh()
    onDecimalsChanged: refresh()
    onSuffixChanged: refresh()
    Component.onCompleted: refresh()

    implicitWidth: 64
    implicitHeight: 26
    padding: 2
    horizontalAlignment: TextInput.AlignHCenter
    verticalAlignment: TextInput.AlignVCenter
    color: overMedia ? Theme.stageText : Theme.text
    selectionColor: Theme.accentFill
    selectedTextColor: Theme.accentInk
    font.family: Theme.ui
    font.pixelSize: Theme.small
    font.features: ({"tnum": 1})
    selectByMouse: true
    onActiveFocusChanged: {
        if (activeFocus) { text = value.toFixed(decimals); selectAll() }
        else text = written()
    }
    onAccepted: { commit(); focus = false }
    onEditingFinished: commit()
    function commit() {
        const typed = parseFloat(text.replace(",", "."))
        if (!isNaN(typed)) {
            const wanted = Math.max(from, Math.min(to, typed))
            if (wanted.toFixed(decimals) !== value.toFixed(decimals)) picked(wanted)
        }
    }
    Keys.onEscapePressed: { text = value.toFixed(decimals); focus = false }
    background: Rectangle {
        radius: 7
        color: field.overMedia ? (field.activeFocus ? "#33ffffff" : "#14ffffff") : Theme.raised
        border.width: field.activeFocus ? 2 : 0
        border.color: Theme.ember
    }
}
