import QtQuick
import QtQuick.Dialogs
import "../theme"

// Every question the app asks goes through here.
Item {
    id: root
    readonly property bool busy: confirmBox.visible || promptBox.visible || propertiesBox.visible

    property var _confirmed
    property var _answered
    property var _picked

    function confirm(title, body, action, callback) {
        confirmBox.title = title
        confirmText.text = body
        confirmButton.text = action
        _confirmed = callback
        confirmBox.open()
        cancelButton.forceActiveFocus()
    }
    function prompt(title, initial, action, callback) {
        promptBox.title = title
        promptButton.text = action
        field.text = initial
        _answered = callback
        promptBox.open()
        field.forceActiveFocus()
        const dot = initial.lastIndexOf(".")
        field.select(0, dot > 0 ? dot : initial.length)
    }
    function pickFolder(callback) { _picked = callback; folderDialog.open() }
    function pickFiles(callback) { _picked = callback; openDialog.open() }
    function pickMusic(callback) { _picked = callback; musicDialog.open() }
    function pickImage(callback) { _picked = callback; imageDialog.open() }
    function exportList(id) {
        pickSave(["Lista de Lumbre (*.lumbre)", "M3U para otros reproductores (*.m3u8)"],
                 library.suggestedListName(id), url => library.exportPlaylist(id, url))
    }
    function properties(path) {
        propertiesBox.rows = library.describeFile(path)
        propertiesBox.open()
    }
    function pickSubtitle(callback) { _picked = callback; subtitleDialog.open() }
    function pickPlaylist(callback) { _picked = callback; playlistDialog.open() }
    function pickSave(filters, suggestion, callback) {
        _picked = callback
        saveDialog.nameFilters = filters
        saveDialog.selectedFile = suggestion
        saveDialog.open()
    }

    Modal {
        id: confirmBox
        AppText { id: confirmText; width: parent.width; wrapMode: Text.Wrap; color: Theme.muted; lineHeight: 1.3 }
        Row {
            anchors.right: parent.right
            spacing: 10
            AppButton { id: cancelButton; text: "Cancelar"; onClicked: confirmBox.close() }
            AppButton { id: confirmButton; variant: "danger"
                        onClicked: { confirmBox.close(); root._confirmed() } }
        }
    }
    Modal {
        id: promptBox
        function accept() { close(); root._answered(field.text) }
        AppField { id: field; width: parent.width; onAccepted: promptBox.accept() }
        Row {
            anchors.right: parent.right
            spacing: 10
            AppButton { text: "Cancelar"; onClicked: promptBox.close() }
            AppButton { id: promptButton; variant: "primary"; onClicked: promptBox.accept() }
        }
    }
    FolderDialog { id: folderDialog; onAccepted: root._picked(String(selectedFolder)) }
    FileDialog { id: openDialog; fileMode: FileDialog.OpenFiles; nameFilters: app.nameFilters
                 onAccepted: root._picked(selectedFiles.map(String)) }
    FileDialog { id: subtitleDialog; nameFilters: ["Subtítulos (*.srt *.ass *.ssa *.vtt)"]
                 onAccepted: root._picked(String(selectedFile)) }
    Modal {
        id: propertiesBox
        property var rows: []
        title: "Propiedades"
        Flickable {
            width: parent.width
            height: Math.min(details.height, 380)
            contentHeight: details.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Column {
                id: details
                width: parent.width
                spacing: 10
                Repeater {
                    model: propertiesBox.rows
                    delegate: Column {
                        required property var modelData
                        width: details.width
                        AppText { text: modelData.label; color: Theme.muted; font.pixelSize: Theme.small }
                        AppText { width: parent.width; text: modelData.value; wrapMode: Text.WrapAnywhere }
                    }
                }
            }
        }
        AppButton { anchors.right: parent.right; text: "Cerrar"; variant: "primary"; onClicked: propertiesBox.close() }
    }
    FileDialog { id: musicDialog; fileMode: FileDialog.OpenFiles; nameFilters: app.musicFilters
                 onAccepted: root._picked(selectedFiles.map(String)) }
    FileDialog { id: imageDialog; nameFilters: ["Imágenes y vídeos (*.jpg *.jpeg *.png *.webp *.bmp *.gif *.heic *.mp4 *.mkv *.mov *.webm)", "Todos los archivos (*)"]
                 onAccepted: root._picked(String(selectedFile)) }
    FileDialog { id: playlistDialog; nameFilters: ["Listas de Lumbre o M3U (*.lumbre *.m3u *.m3u8)"]
                 onAccepted: root._picked(String(selectedFile)) }
    FileDialog { id: saveDialog; fileMode: FileDialog.SaveFile
                 onAccepted: root._picked(String(selectedFile)) }
}
