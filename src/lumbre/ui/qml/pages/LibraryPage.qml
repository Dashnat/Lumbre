import QtQuick
import "../components"
import "../theme"

// Grids: videos, pictures, music (all three grouped by folder or not), favourites,
// recents, history, search and folder browsing.
Item {
    id: page
    property var dialogs
    property var menu
    property var places // see KeepPlace
    property string section
    readonly property var view: library.view
    readonly property var model: library.gridModel
    readonly property bool sortable: section !== "recent" && section !== "history"
    readonly property bool folders: section === "folders"
    readonly property bool byKind: section === "videos" || section === "images" || section === "music"
    readonly property bool groups: byKind && view.grouped && view.directory === ""

    readonly property string heading: ({
        videos: "Vídeos", images: "Imágenes", music: "Música", favorites: "Favoritos", recent: "Recientes",
        history: "Historial", search: "Buscar", folders: "Carpetas"})[section] || ""

    function parentDirectory(path) {
        for (const f of library.folders)
            if (f.path === path) return ""
        return path.replace(/[\\/][^\\/]*$/, "")
    }
    function goUp() {
        if (byKind) app.navigate(section, "")
        else app.navigate("folders", parentDirectory(view.directory))
    }

    KeepPlace { places: page.places; view: grid.view }

    Column {
        id: header
        x: 28
        width: parent.width - 56
        spacing: 12

        Flow {
            width: parent.width
            spacing: 10
            Row {
                spacing: 8
                height: 44
                IconButton {
                    visible: page.view.directory !== "" && (page.folders || page.byKind)
                    anchors.verticalCenter: parent.verticalCenter
                    iconName: "arrow-up"
                    tip: page.byKind ? "Ver todas las carpetas" : "Subir un nivel"
                    onClicked: page.goUp()
                }
                Heading {
                    anchors.verticalCenter: parent.verticalCenter
                    width: Math.min(implicitWidth, Math.max(120, header.width - 420))
                    font.pixelSize: Theme.title
                    text: page.view.directory !== "" && (page.folders || page.byKind)
                          ? page.view.directoryName : page.heading
                }
                AppText {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: page.model.count > 0
                    text: page.model.count + (page.groups ? (page.model.count === 1 ? " carpeta" : " carpetas")
                                                          : (page.model.count === 1 ? " elemento" : " elementos"))
                          + (page.groups && page.model.total > 0
                             ? "  ·  " + page.model.total + (page.model.total === 1 ? " archivo" : " archivos") : "")
                    color: Theme.muted
                }
            }
        }

        Flow {
            width: parent.width
            spacing: 10

            AppButton { visible: (page.section === "music" || page.section === "videos") && !page.groups && page.model.count > 0
                        text: "Reproducir todo"; iconName: "play"; variant: "primary"; onClicked: app.playRows(0, false) }
            AppButton { visible: (page.section === "music" || page.section === "videos") && !page.groups && page.model.count > 1
                        text: "Aleatorio"; iconName: "shuffle"; onClicked: app.playRows(0, true) }
            Segmented {
                visible: page.byKind && page.view.directory === ""
                options: [{label: "Carpetas", value: true}, {label: "Todo", value: false}]
                value: page.view.grouped
                onPicked: v => library.setFilter("grouped", v)
            }
            Segmented {
                visible: page.section === "search" || page.section === "favorites"
                         || (page.folders && page.view.directory !== "")
                options: [{label: "Todo", value: ""}, {label: "Vídeos", value: "video"}, {label: "Fotos", value: "image"},
                          {label: "Música", value: "audio"}]
                value: page.view.kind
                onPicked: v => library.setFilter("kind", v)
            }
            ViewPicker { mode: page.view.mode; onPicked: m => library.setFilter("mode", m) }
            AppCombo {
                visible: page.sortable
                width: 160
                Accessible.name: "Ordenar por"
                model: page.groups ? [{label: "Nombre", value: "name"}, {label: "Fecha", value: "date"}]
                                   : [{label: "Nombre", value: "name"}, {label: "Fecha", value: "date"},
                                      {label: "Tamaño", value: "size"}, {label: "Resolución", value: "resolution"},
                                      {label: "Duración", value: "duration"}]
                value: page.view.sort
                onPicked: v => library.setFilter("sort", v)
            }
            IconButton {
                visible: page.sortable
                iconName: page.view.descending ? "arrow-down" : "arrow-up"
                tip: page.view.descending ? "Orden descendente" : "Orden ascendente"
                onClicked: library.setFilter("descending", !page.view.descending)
            }
            AppCombo {
                visible: page.sortable && !page.groups
                width: 160
                Accessible.name: "Formato"
                model: [{label: "Todo formato", value: ""}].concat(
                           page.view.extensions.map(e => ({label: e.toUpperCase(), value: e})))
                value: page.view.ext
                onPicked: v => library.setFilter("ext", v)
            }
            AppCombo {
                visible: page.sortable && !page.groups
                width: 156
                Accessible.name: "Fecha"
                model: [{label: "Cualquier fecha", value: 0}, {label: "Última semana", value: 7},
                        {label: "Último mes", value: 30}, {label: "Último año", value: 365}]
                value: page.view.days
                onPicked: v => library.setFilter("days", v)
            }
            AppButton {
                visible: page.section === "history" && page.model.count > 0
                text: "Borrar historial"
                iconName: "trash-2"
                onClicked: page.dialogs.confirm("¿Borrar el historial?",
                    "También se olvidan las posiciones para continuar viendo. No se borra ningún archivo.",
                    "Borrar historial", () => library.clearHistory())
            }
            AppButton {
                visible: page.section === "music"
                text: "Importar música"
                iconName: "plus"
                onClicked: page.dialogs.pickMusic(files => library.importFiles(files))
            }
            AppButton {
                visible: page.byKind || page.folders
                text: "Añadir carpeta"
                iconName: "folder-plus"
                variant: "outline"
                onClicked: page.dialogs.pickFolder(dir => library.addFolder(dir))
            }
            IconButton { iconName: "refresh-cw"; tip: "Actualizar la biblioteca"
                         enabled: !library.scanning; onClicked: library.rescan() }
        }

        // selection toolbar
        Rectangle {
            visible: page.model.selectedCount > 0
            width: parent.width
            height: visible ? actions.height + 12 : 0
            radius: Theme.radiusControl
            color: Theme.accentSoft
            Flow {
                id: actions
                x: 12
                y: 6
                width: parent.width - 24
                spacing: 6
                AppText { height: 38; verticalAlignment: Text.AlignVCenter; font.weight: Font.DemiBold
                        text: page.model.selectedCount + (page.model.selectedCount === 1 ? " seleccionado" : " seleccionados") }
                AppButton { text: "Todos"; iconName: "square-check"; variant: "quiet"; onClicked: page.model.selectAll() }
                AppButton { text: "Añadir a lista"; iconName: "list-plus"; variant: "quiet"
                            onClicked: page.menu.listPicker.openFor(page.model.selection()) }
                AppButton { text: "Favorito"; iconName: "heart"; variant: "quiet"
                            onClicked: library.toggleFavorite(page.model.selection()) }
                AppButton { text: "Más acciones"; iconName: "ellipsis"; variant: "quiet"
                            onClicked: page.menu.openPaths(page.model.selection()) }
                AppButton { text: "Papelera"; iconName: "trash-2"; variant: "danger"
                            onClicked: page.menu.askTrash(page.model.selection()) }
                AppButton { text: "Cancelar"; iconName: "x"; variant: "quiet"; onClicked: page.model.clearSelection() }
            }
        }

        AppText { // nothing has those words: say that what follows only looks like them
            visible: page.section === "search" && page.view.similar === true && page.model.count > 0
            width: parent.width
            wrapMode: Text.Wrap
            color: Theme.muted
            text: "No hay resultados exactos para “" + page.view.text.trim() + "”. Esto se le parece:"
        }

        // matching folders and lists (search)
        Flow {
            width: parent.width
            spacing: 10
            visible: children.length > 1
            Repeater {
                model: page.section === "search" ? page.view.folderMatches : []
                delegate: AppButton {
                    required property var modelData
                    text: modelData.name
                    iconName: "folder"
                    onClicked: app.navigate("folders", modelData.path)
                }
            }
            Repeater {
                model: page.section === "search" ? page.view.playlistMatches : []
                delegate: AppButton {
                    required property var modelData
                    text: modelData.name
                    iconName: "list-music"
                    onClicked: app.navigate("playlists", String(modelData.id))
                }
            }
        }
    }

    MediaGrid {
        id: grid
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; top: header.bottom
                  leftMargin: 22; rightMargin: 14; topMargin: 14 }
        mediaModel: page.model
        menu: page.menu
        mode: page.view.mode
    }

    EmptyState {
        visible: page.model.count === 0 && !library.scanning
                 && !(page.section === "search" && (page.view.folderMatches.length + page.view.playlistMatches.length) > 0)
        anchors.centerIn: grid
        iconName: ({videos: "film", images: "image", music: "music", favorites: "heart", recent: "clock",
                    history: "history", search: "search", folders: "folder"})[page.section] || "film"
        title: page.section === "search"
               ? (page.view.text === "" && page.view.ext === "" && !page.view.days ? "¿Qué buscas?" : "Sin resultados")
               : ({videos: "Aún no hay vídeos", images: "Aún no hay imágenes", music: "Aún no hay música",
                   favorites: "Sin favoritos todavía", recent: "Nada reciente", history: "El historial está vacío",
                   folders: "Carpeta sin archivos compatibles"})[page.section] || ""
        body: ({videos: "Añade una carpeta que los contenga.", images: "Añade una carpeta que las contenga.",
                music: "Importa tus MP3 o añade la carpeta donde los tienes. Cada canción muestra su carátula.",
                favorites: "Marca archivos con el corazón y los tendrás a mano aquí.",
                recent: "Lo que abras aparecerá aquí.", history: "Lo que abras aparecerá aquí.",
                search: "Escribe arriba parte del nombre. Los acentos no importan.",
                folders: ""})[page.section] || ""
        AppButton {
            visible: page.section === "music"
            text: "Importar música"
            iconName: "plus"
            variant: "primary"
            onClicked: page.dialogs.pickMusic(files => library.importFiles(files))
        }
        AppButton {
            visible: page.byKind || (page.folders && page.view.directory === "")
            text: "Añadir carpeta"
            iconName: "folder-plus"
            variant: page.section === "music" ? "secondary" : "primary"
            onClicked: page.dialogs.pickFolder(dir => library.addFolder(dir))
        }
    }
}
