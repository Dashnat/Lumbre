import QtQuick
import QtQuick.Controls.Basic
import "../components"
import "../components/Arrange.js" as Arrange
import "../components/Sections.js" as Sections
import "../theme"

Flickable {
    id: page
    property var dialogs
    property var menu
    property var places // see KeepPlace
    readonly property var order: prefs.values.home_order
    readonly property var off: Array.from(prefs.values.home_hidden || [])
    function on(id) { return off.indexOf(id) < 0 }
    // The blocks stay the same items; only their order in the column changes.
    function arrange() {
        const blocks = {hero: hero, played: played, continue: halfway, folders: folders, videos: videos,
                        music: music, images: images, favorites: favorites}
        const wanted = Arrange.sorted(Sections.home, order).map(s => blocks[s.id])
        // a column stacks its children in the order they arrive: take them out and back
        for (const block of wanted) block.parent = shelf
        for (const block of wanted) block.parent = column
    }
    onOrderChanged: arrange()
    Component.onCompleted: arrange()
    readonly property bool blank: library.folders.length === 0 && library.playedModel.count === 0
        && library.continueModel.count === 0 && library.favoritesModel.count === 0
        && library.recentVideosModel.count === 0 && library.recentImagesModel.count === 0
        && library.musicModel.count === 0

    contentWidth: width
    contentHeight: blank ? height : column.height + 40
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: AppScrollBar {}

    KeepPlace { places: page.places; view: page }
    Item { id: shelf; visible: false; width: column.width } // see arrange()

    EmptyState { // everything was switched off: say how to get it back
        visible: !page.blank && page.off.length > 0 && column.height === 0
        x: (page.width - width) / 2
        y: (page.height - height) / 2
        iconName: "house"
        title: "Inicio está vacío"
        body: "Has ocultado los bloques que tendrían algo que enseñar."
        AppButton { text: "Elegir qué se ve"; iconName: "settings"; variant: "primary"
                    onClicked: app.navigate("settings") }
    }

    EmptyState {
        visible: page.blank
        anchors.centerIn: parent
        iconName: "film"
        title: "Tu sala está vacía"
        body: "Añade una carpeta con vídeos, fotos o música para crear tu biblioteca, o abre un archivo suelto. También puedes arrastrarlos a esta ventana."
        AppButton { text: "Añadir carpeta"; iconName: "folder-plus"; variant: "primary"
                    onClicked: page.dialogs.pickFolder(dir => library.addFolder(dir)) }
        AppButton { text: "Abrir archivo"; iconName: "play"
                    onClicked: page.dialogs.pickFiles(files => app.openFiles(files)) }
    }

    Column {
        id: column
        visible: !page.blank
        x: 28
        y: 8
        width: page.width - 56
        spacing: 24

        // The last thing you were watching, front and centre.
        Item {
            id: hero
            // side by side whenever it fits: stacked, the picture took the whole window
            readonly property bool wide: width > 520
            readonly property real artWidth: wide ? Math.min(380, (width - 40) * 0.46) : Math.min(380, width - 40)
            readonly property real artHeight: Math.round(artWidth * 9 / 16)
            width: parent.width
            height: visible ? (wide ? artHeight : artHeight + 200) + 40 : 0
            readonly property bool wanted: page.on("hero") && library.continueModel.count > 0
            visible: wanted

            function timeLeft(seconds) {
                if (seconds >= 3600) return Math.floor(seconds / 3600) + " h " + Math.round(seconds % 3600 / 60) + " min"
                return seconds >= 60 ? Math.round(seconds / 60) + " min" : Math.round(seconds) + " s"
            }

            Repeater {
                model: library.continueModel
                delegate: Item {
                    id: first
                    required property int index
                    required property string title
                    required property string thumb
                    required property real progress
                    required property real duration
                    visible: index === 0
                    anchors.fill: parent

                    Backdrop { anchors.fill: parent; source: first.thumb }
                    MediaCard {
                        id: big
                        x: 20; y: 20
                        width: hero.artWidth
                        height: hero.artHeight
                        mode: "image"
                        kind: "video"
                        title: first.title
                        thumb: first.thumb
                        selectable: false
                        onOpened: app.openFrom(library.continueModel, 0)
                        onToggled: app.openFrom(library.continueModel, 0)
                        onMenuRequested: page.menu.openFor(library.continueModel, 0)
                    }
                    Column {
                        x: hero.wide ? hero.artWidth + 48 : 20
                        y: hero.wide ? (hero.height - height) / 2 : hero.artHeight + 36
                        width: parent.width - x - 24
                        spacing: 12
                        Row {
                            spacing: 8
                            Icon { name: "history"; size: 16; color: Theme.accent; anchors.verticalCenter: parent.verticalCenter }
                            AppText { text: "Continúa donde lo dejaste"; color: Theme.accent; font.weight: Font.DemiBold }
                        }
                        Heading { width: parent.width; text: first.title
                                  font.pixelSize: Theme.title; wrapMode: Text.Wrap; maximumLineCount: 2 }
                        AppText { width: parent.width; color: Theme.muted
                                  text: "Has visto el " + Math.round(first.progress * 100) + " %"
                                        + (first.duration > 0 ? "  ·  quedan " + hero.timeLeft(first.duration * (1 - first.progress)) : "") }
                        Rectangle {
                            width: parent.width; height: 6; radius: 3
                            color: Theme.line
                            Rectangle { width: parent.width * first.progress; height: 6; radius: 3; color: Theme.ember }
                        }
                        AppButton { text: "Continuar reproducción"; iconName: "play"; variant: "primary"
                                    onClicked: big.open() }
                    }
                }
            }
        }

        MediaStrip { id: played; wanted: page.on("played"); title: "Reproducido recientemente"; mediaModel: library.playedModel; menu: page.menu; moreSection: "recent" }
        // the first one is already up there when the big card is shown
        MediaStrip { id: halfway; wanted: page.on("continue"); title: hero.wanted ? "También a medias" : "A medias"
                     mediaModel: library.continueModel; menu: page.menu; skip: hero.wanted ? 1 : 0 }
        MediaStrip { id: folders; wanted: page.on("folders"); title: "Carpetas"; mediaModel: library.homeFoldersModel; menu: page.menu; moreSection: "folders" }
        MediaStrip { id: videos; wanted: page.on("videos"); title: "Vídeos recientes"; mediaModel: library.recentVideosModel; menu: page.menu; moreSection: "videos" }
        MediaStrip { id: music; wanted: page.on("music"); title: "Música"; mediaModel: library.musicModel; menu: page.menu; moreSection: "music" }
        MediaStrip { id: images; wanted: page.on("images"); title: "Fotos recientes"; mediaModel: library.recentImagesModel; menu: page.menu; tile: 140; moreSection: "images" }
        MediaStrip { id: favorites; wanted: page.on("favorites"); title: "Favoritos"; mediaModel: library.favoritesModel; menu: page.menu; moreSection: "favorites" }
    }
}
