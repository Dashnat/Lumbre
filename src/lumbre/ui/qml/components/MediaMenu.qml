import QtQuick
import QtQuick.Controls.Basic
import "../theme"

// Actions on a tile. On files it applies to the selection when the item belongs to it.
AppMenu {
    id: actions
    implicitWidth: 310
    property var dialogs
    property var listPicker
    property var targets: []
    property var sourceModel
    property int sourceIndex: -1
    property string kind: "video"
    property var info: ({})
    property bool imported: false
    property bool customCover: false
    property bool embeddable: false
    property int listId: 0 // set while looking at one playlist
    readonly property bool single: targets.length === 1
    readonly property bool file: kind !== "folder" && kind !== "playlist"
    readonly property bool playable: kind === "video" || kind === "audio"
    readonly property string path: targets.length ? targets[0] : ""

    function openFor(model, index, playlist) {
        const item = model.get(index)
        if (!item.path) return
        sourceModel = model
        sourceIndex = index
        listId = playlist || 0
        prepare(item.kind, item.kind === "folder" || item.kind === "playlist" ? [item.path] : model.targets(index))
        info = item
        popup()
    }
    function openPaths(paths, kindOfFile) {
        sourceModel = null
        listId = 0
        prepare(kindOfFile || (paths.length ? library.kindOf(paths[0]) : "video"), paths)
        popup()
    }
    function prepare(kindOfItem, paths) {
        kind = kindOfItem
        targets = paths
        info = ({})
        const one = paths.length === 1 ? paths[0] : ""
        imported = file && one !== "" && library.isImported(one)
        embeddable = file && one !== "" && library.canEmbedCover(one)
        customCover = one !== "" && library.hasCover(kind === "folder" ? "folder" : kind === "playlist" ? "playlist" : "media",
                                                     kind === "playlist" ? one.split(":")[1] : one)
    }
    function baseName(value) { return value.split(/[\\/]/).pop() }
    function askTrash(paths) {
        const what = paths.length === 1 ? "“" + baseName(paths[0]) + "”" : paths.length + " archivos"
        dialogs.confirm("¿Enviar " + what + " a la papelera?",
                        paths.length === 1 ? "Podrás recuperarlo desde la papelera del sistema."
                                          : "Podrás recuperarlos desde la papelera del sistema.",
                        "Enviar a la papelera", () => library.trashFiles(paths))
    }
    function chooseCover() {
        const scope = kind === "folder" ? "folder" : kind === "playlist" ? "playlist" : "media"
        const key = kind === "playlist" ? path.split(":")[1] : path
        dialogs.pickImage(url => library.setCover(scope, key, url))
    }
    function dropCover() {
        const scope = kind === "folder" ? "folder" : kind === "playlist" ? "playlist" : "media"
        library.clearCover(scope, kind === "playlist" ? path.split(":")[1] : path)
    }
    component Line: MenuSeparator { contentItem: Rectangle { implicitHeight: 1; color: Theme.line }
                                    height: visible ? implicitHeight : 0 }

    AppMenuItem { text: actions.kind === "image" ? "Abrir" : actions.file ? "Reproducir" : "Abrir"
                  iconName: actions.kind === "folder" ? "folder-open" : "play"
                  visible: actions.sourceModel !== null && actions.single
                  onTriggered: app.openFrom(actions.sourceModel, actions.sourceIndex) }
    AppMenuItem { text: "Reproducir a continuación"; iconName: "list-start"; visible: actions.playable
                  onTriggered: player.playNext(actions.targets) }
    AppMenuItem { text: "Reproducir la lista"; iconName: "play"; visible: actions.kind === "playlist"
                  onTriggered: app.playPlaylist(actions.info.path.split(":")[1], false) }
    Line { visible: actions.file }
    AppMenuItem { text: "Añadir a una lista…"; iconName: "list-plus"; visible: actions.file
                  onTriggered: actions.listPicker.openFor(actions.targets) }
    AppMenuItem { text: "Marcar o quitar favorito"; iconName: "heart"; visible: actions.file
                  onTriggered: library.toggleFavorite(actions.targets) }
    AppMenuItem { text: "Quitar de esta lista"; iconName: "x"; visible: actions.listId > 0
                  onTriggered: library.removePathsFromPlaylist(actions.listId, actions.targets) }
    AppMenuItem { text: "Quitar de la biblioteca"; iconName: "minus-circle"; visible: actions.imported
                  onTriggered: library.removeFromLibrary(actions.targets) }

    Line { visible: actions.single }
    AppMenuItem { text: "Usar como portada de su carpeta"; iconName: "image-plus"
                  visible: actions.single && (actions.kind === "image" || actions.kind === "video")
                  onTriggered: library.useAsFolderCover(actions.path) }
    AppMenuItem { text: actions.file ? "Cambiar carátula…" : "Elegir portada…"; iconName: "image-plus"
                  visible: actions.single && actions.kind !== "image"
                  onTriggered: actions.chooseCover() }
    AppMenuItem { text: "Guardar carátula en el archivo"; iconName: "save-all"
                  visible: actions.single && actions.customCover && actions.embeddable
                  onTriggered: { const chosen = actions.path
                                 actions.dialogs.confirm("¿Guardar la carátula dentro de “" + actions.baseName(chosen) + "”?",
                                     "Así la foto va con el archivo a otra computadora. Reemplaza la carátula que ya tenga; el sonido y el vídeo no cambian.",
                                     "Guardar dentro", () => library.embedCover(chosen)) } }
    AppMenuItem { text: actions.file ? "Quitar carátula elegida" : "Portada automática"; iconName: "rotate-ccw"
                  visible: actions.single && actions.customCover
                  onTriggered: actions.dropCover() }
    AppMenuItem { text: "Guardar carátula como imagen…"; iconName: "download"
                  visible: actions.single && actions.playable
                  onTriggered: { const chosen = actions.path
                                 actions.dialogs.pickSave(["Imagen JPG (*.jpg)", "Imagen PNG (*.png)"],
                                     library.suggestedCoverUrl(chosen), url => library.saveCoverImage(chosen, url)) } }

    Line { visible: actions.file }
    AppMenuItem { text: "Propiedades"; iconName: "info"; visible: actions.file && actions.single
                  onTriggered: actions.dialogs.properties(actions.path) }
    AppMenuItem { text: "Seleccionar"; iconName: "square-check"
                  visible: actions.file && actions.sourceModel !== null
                  onTriggered: actions.sourceModel.toggle(actions.sourceIndex) }
    AppMenuItem {
        text: "Cambiar nombre…"
        iconName: "pencil"
        visible: actions.file && actions.single
        onTriggered: {
            const chosen = actions.path
            actions.dialogs.prompt("Cambiar nombre", actions.baseName(chosen), "Cambiar",
                                   name => library.renameFile(chosen, name))
        }
    }
    AppMenuItem { text: "Copiar a…"; iconName: "copy"; visible: actions.file
                  onTriggered: { const chosen = actions.targets; actions.dialogs.pickFolder(dir => library.copyFiles(chosen, dir)) } }
    AppMenuItem { text: "Mover a…"; iconName: "folder-input"; visible: actions.file
                  onTriggered: { const chosen = actions.targets; actions.dialogs.pickFolder(dir => library.moveFiles(chosen, dir)) } }
    AppMenuItem { text: "Copiar ruta"; iconName: "link"; visible: actions.kind !== "playlist"
                  onTriggered: library.copyPaths(actions.targets) }
    AppMenuItem { text: "Mostrar en la carpeta"; iconName: "folder-open"; visible: actions.single && actions.kind !== "playlist"
                  onTriggered: library.reveal(actions.path) }

    AppMenuItem { text: "Cambiar nombre de la lista…"; iconName: "pencil"; visible: actions.kind === "playlist"
                  onTriggered: { const id = actions.path.split(":")[1]; const old = actions.info.title
                                 actions.dialogs.prompt("Cambiar nombre de la lista", old, "Cambiar",
                                                        name => library.renamePlaylist(id, name)) } }
    AppMenuItem { text: "Exportar lista…"; iconName: "download"; visible: actions.kind === "playlist"
                  onTriggered: actions.dialogs.exportList(actions.path.split(":")[1]) }
    Line { visible: actions.kind !== "folder" }
    AppMenuItem { text: "Enviar a la papelera…"; iconName: "trash-2"; destructive: true; visible: actions.file
                  onTriggered: actions.askTrash(actions.targets) }
    AppMenuItem { text: "Eliminar lista…"; iconName: "trash-2"; destructive: true; visible: actions.kind === "playlist"
                  onTriggered: { const id = actions.path.split(":")[1]
                                 actions.dialogs.confirm("¿Eliminar la lista “" + actions.info.title + "”?",
                                     "Los archivos no se borran.", "Eliminar lista", () => library.deletePlaylist(id)) } }
}
