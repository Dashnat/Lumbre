import QtQuick
import "../theme"

// What is shown and in which order: a switch and two arrows per entry.
// entries: [{id, label}], already in the chosen order. hidden: ids switched off.
Column {
    id: root
    property var entries: []
    property var hidden: []
    property bool sortable: true
    signal reordered(var ids)
    signal toggled(var hiddenIds)
    width: parent ? parent.width : 600
    spacing: 2

    function move(from, to) {
        const ids = entries.map(e => e.id)
        ids.splice(to, 0, ids.splice(from, 1)[0])
        reordered(ids)
    }
    function show(id, on) {
        const rest = Array.from(hidden).filter(x => x !== id)
        toggled(on ? rest : rest.concat([id]))
    }

    Repeater {
        model: root.entries
        delegate: Item {
            id: line
            required property var modelData
            required property int index
            width: root.width
            height: 40
            AppSwitch {
                anchors.verticalCenter: parent.verticalCenter
                text: line.modelData.label
                checked: Array.from(root.hidden).indexOf(line.modelData.id) < 0
                onToggled: root.show(line.modelData.id, checked)
            }
            Row {
                visible: root.sortable
                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                IconButton { iconName: "chevron-up"; tip: "Subir " + line.modelData.label; enabled: line.index > 0
                             onClicked: root.move(line.index, line.index - 1) }
                IconButton { iconName: "chevron-down"; tip: "Bajar " + line.modelData.label
                             enabled: line.index < root.entries.length - 1
                             onClicked: root.move(line.index, line.index + 1) }
            }
        }
    }
}
