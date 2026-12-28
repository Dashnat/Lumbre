import QtQuick
import QtQuick.Controls.Basic
import "../theme"

// "Add to a list". Lists that already hold the file are lit in their colour and
// cannot take it twice.
Modal {
    id: picker
    property var targets: []
    property var lists: []
    property var dialogs
    title: "Añadir a una lista"

    function openFor(paths) {
        targets = paths
        lists = library.listsFor(paths)
        open()
    }

    AppText {
        width: parent.width
        color: Theme.muted
        wrapMode: Text.Wrap
        text: picker.targets.length === 1 ? String(picker.targets[0]).split(/[\\/]/).pop()
                                          : picker.targets.length + " archivos"
    }
    ListView {
        width: parent.width
        height: Math.min(contentHeight, 300)
        clip: true
        spacing: 6
        model: picker.lists
        visible: count > 0
        ScrollBar.vertical: AppScrollBar {}
        delegate: AbstractButton {
            id: entry
            required property var modelData
            width: ListView.view.width
            height: 46
            hoverEnabled: true
            focusPolicy: Qt.TabFocus
            Accessible.name: modelData.name + (modelData.all ? ", ya está en esta lista" : "")
            onClicked: {
                library.addToPlaylist(modelData.id, picker.targets)
                if (!modelData.all) picker.close()
            }
            background: Rectangle {
                radius: Theme.radiusControl
                color: entry.modelData.some ? Qt.alpha(entry.modelData.color, 0.22)
                       : entry.hovered ? Theme.hover : Theme.raised
                border.width: entry.modelData.some || entry.visualFocus ? 2 : 0
                border.color: entry.modelData.color
            }
            contentItem: Item {
                Rectangle { x: 14; anchors.verticalCenter: parent.verticalCenter; width: 12; height: 12; radius: 6
                            color: entry.modelData.color }
                AppText { x: 36; anchors.verticalCenter: parent.verticalCenter; text: entry.modelData.name
                          font.weight: Font.Medium; width: parent.width - 36 - state.width - 24 }
                AppText {
                    id: state
                    anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
                    text: entry.modelData.all ? "✓ Ya está en esta lista"
                          : entry.modelData.some ? "Faltan algunos" : entry.modelData.count + ""
                    color: entry.modelData.some ? Theme.text : Theme.muted
                    font.pixelSize: Theme.small
                    font.weight: entry.modelData.some ? Font.DemiBold : Font.Normal
                }
            }
        }
    }
    AppText { visible: picker.lists.length === 0; text: "Todavía no tienes listas."; color: Theme.muted }
    Row {
        anchors.right: parent.right
        spacing: 10
        AppButton { text: "Lista nueva…"; iconName: "plus"
                    onClicked: { const chosen = picker.targets; picker.close()
                                 picker.dialogs.prompt("Lista nueva", "Mi lista", "Crear",
                                                       name => library.createPlaylist(name, chosen)) } }
        AppButton { text: "Cerrar"; variant: "primary"; onClicked: picker.close() }
    }
}
