import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic
import Lumbre
import "components"
import "components/Arrange.js" as Arrange
import "components/Sections.js" as Sections
import "pages"
import "theme"
import "components/ambients"
import "components/ambients/Ambients.js" as Ambients

Window {
    id: window
    width: prefs.values.window[0] || 1280
    height: prefs.values.window[1] || 800
    // The interface size the user chose, applied at once: everything but the video is scaled.
    // handed to the pages, whose own names would hide these ids
    readonly property var dialogsRef: dialogs
    readonly property var menuRef: mediaMenu
    readonly property var pickerRef: listPicker

    readonly property real uiScale: mini ? 1 : Math.max(0.8, Math.min(1.75, prefs.values.ui_scale))
    Binding { target: Theme; property: "uiScale"; value: window.uiScale }
    minimumWidth: mini ? 320 : Math.min(760 * uiScale, Screen.desktopAvailableWidth)
    minimumHeight: mini ? 180 : Math.min(520 * uiScale, Screen.desktopAvailableHeight - 40)
    visible: true
    title: player.state.active ? player.state.title + " · Lumbre"
         : viewer.state.active ? viewer.state.name + " · Lumbre" : "Lumbre"
    color: flight.opening ? Theme.bg : playerShown ? "#000000" : viewerShown ? Theme.stage : Theme.bg

    readonly property bool playerShown: app.page === "player"
    readonly property bool viewerShown: app.page === "viewer"
    readonly property bool immersive: playerShown || viewerShown
    readonly property bool compact: root.width < 1040
    readonly property bool fullscreen: visibility === Window.FullScreen
    property bool mini: false
    property rect restore
    property int normalWidth: 1280
    property int normalHeight: 800
    property int previousVisibility: Window.Windowed
    // The page under the player or viewer stays alive, keeping its scroll position.
    property string shellPage: "home"
    readonly property var places: ({}) // how far down each page was, for "back"
    Connections { target: app; function onPageChanged() { if (!window.immersive) window.shellPage = app.page } }
    Component.onCompleted: if (!immersive) shellPage = app.page

    onClosing: event => {
        if (viewer.state.active && viewer.unsaved()) {
            event.accepted = false
            dialogs.confirm("¿Salir sin guardar?", "Se perderán los cambios de esta foto. El original no se toca.",
                            "Descartar y salir", () => { viewer.discard(); window.close() })
        } else if (player.unsaved() || player.state.exporting) {
            event.accepted = false
            if (!player.state.exporting)
                dialogs.confirm("¿Salir sin guardar?", "Se perderán los cambios de imagen de este vídeo.",
                                "Descartar y salir", () => { player.discardAndContinue(); window.close() })
        }
    }
    Connections {
        target: player
        function onConfirmSave(canReplace, losses) {
            saveBox.canReplace = canReplace
            saveBox.losses = losses
            saveBox.open()
        }
        function onPausedOnBack() { pausedBox.open() }
    }
    Connections {
        target: viewer
        function onConfirmDiscard() {
            dialogs.confirm("Cambios sin guardar", "Si continúas se perderán los cambios de esta foto. El original no se toca.",
                            "Descartar cambios", () => viewer.discardAndContinue())
        }
    }

    onWidthChanged: rememberSize()
    onHeightChanged: rememberSize()
    function rememberSize() {
        if (!mini && visibility === Window.Windowed) { normalWidth = width; normalHeight = height }
    }

    function toggleFullscreen() {
        if (mini) toggleMini()
        if (fullscreen) visibility = previousVisibility
        else { previousVisibility = visibility; visibility = Window.FullScreen }
    }
    function toggleMini() {
        if (!mini) {
            if (fullscreen) visibility = previousVisibility
            restore = Qt.rect(x, y, width, height)
            mini = true
            flags = Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
            width = 420; height = 236
            x = Screen.virtualX + Screen.desktopAvailableWidth - width - 24
            y = Screen.virtualY + Screen.desktopAvailableHeight - height - 24
        } else {
            mini = false
            flags = Qt.Window
            x = restore.x; y = restore.y; width = restore.width; height = restore.height
        }
    }
    onPlayerShownChanged: {
        if (playerShown) pausedBox.close()
        else if (mini) toggleMini()
    }
    onImmersiveChanged: {
        if (immersive) arrive()
        else if (fullscreen) visibility = previousVisibility
        if (!immersive && updateWaiting) showUpdate()
    }

    // ----- a newer version ----------------------------------------------------------
    // The notice never lands on top of a video, a photo or another question.
    property bool updateWaiting: false
    function showUpdate() {
        updateWaiting = immersive || (asking && !updateBox.visible)
        if (!updateWaiting) updateBox.open()
    }
    // later: opening it changes "asking" itself
    onAskingChanged: if (!asking && updateWaiting) Qt.callLater(showUpdate)
    Connections {
        target: updates
        function onOffered() { window.showUpdate() }
        function onCloseRequested() {
            updateBox.close()
            // never at the cost of something unsaved
            if ((viewer.state.active && viewer.unsaved()) || player.unsaved() || player.state.exporting)
                updates.postpone()
            else window.close()
        }
    }

    // a theme for the whole app: its colours and its scene, carried in by a sweep of colour
    function dress(look) {
        wipe.run(Theme.accents[look.accent].fill, () => {
            prefs.set("theme", look.theme)
            prefs.set("style", look.style)
            prefs.set("accent", look.accent)
            prefs.set("ambient", look.id)
        })
    }

    // ----- what you open grows out of its tile, and shrinks back when you leave ------
    property string viewed: viewer.state.path || ""
    property string lastViewed
    property string arrivedPhoto
    onViewedChanged: if (viewed) lastViewed = viewed
    function rectOf(item) { return item.mapToItem(root, 0, 0, item.width, item.height) }
    function arrive() {
        arrivedPhoto = viewer.state.path || ""
        if (!Theme.animated || mini || !Origin.fresh()) return
        const song = playerShown && player.state.kind === "audio"
        flight.rise(rectOf(Origin.item), Origin.picture, () => {
            const cover = song && playerLoader.item ? playerLoader.item.coverArt : null
            return cover ? rectOf(cover) : flight.fitted()
        })
    }
    // asked while the page being left is still on screen
    function depart() {
        if (!Theme.animated || !immersive || mini || fullscreen) return
        const small = () => Qt.rect(root.width * 0.3, root.height * 0.3, root.width * 0.4, root.height * 0.4)
        if (playerShown) {
            const song = player.state.kind === "audio"
            const cover = song && playerLoader.item ? playerLoader.item.coverArt : null
            flight.fall(cover ? rectOf(cover) : () => flight.fitted(), song ? player.state.cover : player.state.still,
                        () => player.state.active ? rectOf(nowbar.thumb) : small())
        } else {
            const same = lastViewed === arrivedPhoto && Origin.item !== null
            // never the file itself unless the page showed it that way (animations)
            const picture = same && Origin.picture ? Origin.picture
                          : viewer.state.animated ? app.toUrl(lastViewed) : viewer.state.leftover
            if (picture)
                flight.fall(() => flight.fitted(), picture,
                            () => same && Origin.item ? rectOf(Origin.item) : small())
        }
    }
    Connections { target: app; function onLeaving() { window.depart() } }

    Binding { target: Theme; property: "mode"; value: prefs.values.theme }
    Binding { target: Theme; property: "style"; value: prefs.values.style }
    Binding { target: Theme; property: "accentName"; value: prefs.values.accent }
    Binding { target: Theme; property: "animated"; value: prefs.values.animations }
    Binding { target: Theme; property: "scenic"; value: prefs.values.ambient !== "none" }
    // Colours must not fade in while the window is still being built.
    Timer { interval: 500; running: true; onTriggered: Theme.settled = true }

    // The video is painted here, underneath everything else.
    VideoSurface {
        id: video
        anchors.fill: parent
        anchors.rightMargin: playerLoader.item ? playerLoader.item.videoRightMargin * window.uiScale : 0
        visible: window.playerShown && player.state.error === "" && player.state.kind === "video"
        opacity: flight.opening ? 0 : 1
        onFailed: message => player.state.videoError = message
    }

    Item {
        id: root
        width: window.width / window.uiScale
        height: window.height / window.uiScale
        scale: window.uiScale
        transformOrigin: Item.TopLeft

    // ----- browsing shell -------------------------------------------------------------
    Item {
        anchors.fill: parent
        visible: !window.immersive || flight.opening
        enabled: !window.immersive // hidden but alive: it must not take the keyboard

        // the scene of the chosen theme, behind everything but the side bar
        Scene {
            id: backdrop
            anchors { left: sidebar.right; right: parent.right; top: parent.top; bottom: parent.bottom }
            kind: prefs.values.ambient
            visible: kind !== "none"
            glow: 0.5
        }
        Rectangle { // and a veil over it, so what is written stays readable
            id: veil
            anchors.fill: backdrop
            visible: backdrop.visible
            // a bright scene under dark colours, or the other way round, needs a thicker veil
            readonly property bool clash: Ambients.isLight(backdrop.kind) === Theme.dark
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.alpha(Theme.bg, veil.clash ? 0.84 : 0.16) }
                GradientStop { position: 0.45; color: Qt.alpha(Theme.bg, veil.clash ? 0.9 : 0.38) }
                GradientStop { position: 1; color: Qt.alpha(Theme.bg, veil.clash ? 0.95 : 0.66) }
            }
        }
        Rectangle {
            id: sidebar
            width: window.compact ? 84 : 216
            height: parent.height
            color: Theme.side
            property Item current: null // the entry of the page on screen
            // in a short narrow window the entries close up, so none lands on Configuración
            readonly property int compactEntry: Math.min(46, Math.floor((height - 138 - 2 * (entries.count - 1))
                                                                        / Math.max(1, entries.count)))

            Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.line; opacity: 0.6 }

            // The mark that says where you are. It travels to the next entry, the edge
            // that leads arriving first.
            Rectangle {
                id: marker
                readonly property real goal: !sidebar.current || !sidebar.current.parent ? -1
                    : (sidebar.current.parent === sidebar ? 0 : sidebar.current.parent.y)
                      + sidebar.current.y + (sidebar.current.height - 22) / 2
                property real topEdge: 0
                property real bottomEdge: 22
                property bool down: true
                onGoalChanged: {
                    if (goal < 0) return
                    down = goal > topEdge
                    topEdge = goal
                    bottomEdge = goal + 22
                }
                Behavior on topEdge { enabled: Theme.fading; NumberAnimation { duration: marker.down ? 260 : 140; easing.type: Easing.OutCubic } }
                Behavior on bottomEdge { enabled: Theme.fading; NumberAnimation { duration: marker.down ? 140 : 260; easing.type: Easing.OutCubic } }
                visible: goal >= 0
                z: 1
                x: window.compact ? 2 : 6
                y: topEdge
                width: 3
                height: Math.max(8, bottomEdge - topEdge)
                radius: 2
                color: Theme.accent
            }

            Brand {
                x: window.compact ? (parent.width - width) / 2 : 20
                y: 18
                named: !window.compact
                onClicked: app.navigate("home", "")
            }

            Column {
                y: 76
                x: window.compact ? 6 : 10
                width: parent.width - 2 * x
                spacing: 2
                Repeater {
                    id: entries
                    model: [{id: "home", label: "Inicio", icon: "house"}].concat(
                               Arrange.shown(Sections.nav, prefs.values.nav_order, prefs.values.nav_hidden))
                    delegate: NavEntry {
                        required property var modelData
                        entry: modelData
                    }
                }
            }
            NavEntry {
                x: window.compact ? 6 : 10
                width: parent.width - 2 * x
                anchors { bottom: parent.bottom; bottomMargin: 14 }
                entry: ({id: "settings", label: "Configuración", icon: "settings"})
            }
        }

        // Narrow window: the name stays, under its icon.
        component NavEntry: AbstractButton {
            id: nav
            property var entry
            readonly property bool here: app.page === entry.id
            width: parent ? parent.width : 196
            height: window.compact ? sidebar.compactEntry : 40
            padding: 0
            focusPolicy: Qt.TabFocus
            hoverEnabled: true
            Accessible.name: entry.label
            Accessible.role: Accessible.PageTab
            Keys.onReturnPressed: clicked()
            onClicked: app.navigate(entry.id, "")
            onHereChanged: claim()
            Component.onCompleted: claim()
            function claim() {
                if (here) sidebar.current = nav
                else if (sidebar.current === nav) sidebar.current = null
            }
            background: Rectangle {
                radius: Theme.radiusControl
                color: nav.here ? Theme.accentSoft : nav.hovered ? Theme.hover : "transparent"
                border.width: nav.visualFocus ? 2 : 0
                border.color: Theme.accent
            }
            contentItem: Item {
                Icon { id: glyph; x: window.compact ? (parent.width - width) / 2 : 14
                       y: window.compact ? Math.max(3, (parent.height - 35) / 2) : (parent.height - height) / 2
                       name: nav.entry.icon; size: 19; color: nav.here ? Theme.accent : Theme.muted }
                AppText { x: window.compact ? 0 : 46
                          y: window.compact ? glyph.y + 21 : (parent.height - height) / 2
                          width: window.compact ? parent.width : parent.width - x
                          horizontalAlignment: window.compact ? Text.AlignHCenter : Text.AlignLeft
                          text: nav.entry.label
                          font.pixelSize: window.compact ? 10 : Theme.body
                          color: nav.here ? Theme.accent : window.compact ? Theme.muted : Theme.text
                          font.weight: nav.here ? Font.DemiBold : Font.Medium }
                // a newer version is waiting in Configuración
                Rectangle { visible: nav.entry.id === "settings" && updates.status === "available"
                            x: glyph.x + glyph.width - 3; y: glyph.y - 3
                            width: 8; height: 8; radius: 4; color: Theme.accent }
            }
        }

        Item {
            id: topbar
            anchors { left: sidebar.right; right: parent.right }
            height: 68
            IconButton { id: back; x: 20; anchors.verticalCenter: parent.verticalCenter; iconName: "arrow-left"; tip: "Atrás"
                         enabled: app.canGoBack; onClicked: app.back() }
            AppField {
                id: search
                anchors { left: back.right; leftMargin: 10; verticalCenter: parent.verticalCenter }
                width: Math.min(420, parent.width - 320)
                iconName: "search"
                placeholderText: "Buscar en tu biblioteca"
                Accessible.name: "Buscar"
                onTextEdited: {
                    if (app.page !== "search") app.navigate("search")
                    library.setFilter("text", text)
                }
                Connections {
                    target: library
                    function onViewChanged() { if (!search.activeFocus) search.text = library.view.text }
                }
            }
            Row {
                anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter }
                spacing: 10
                AppText { visible: library.scanning; text: "Analizando…"; color: Theme.muted; anchors.verticalCenter: parent.verticalCenter }
                Row {
                    spacing: 2
                    AppButton { text: "Abrir archivo"; iconName: "plus"; variant: "outline"; onClicked: dialogs.pickFiles(files => app.openFiles(files)) }
                    AppButton {
                        iconName: "chevron-down"
                        variant: "outline"
                        Accessible.name: "Más formas de abrir"
                        onClicked: openMenu.popup()
                        AppMenu {
                            id: openMenu
                            AppMenuItem { text: "Abrir archivo…"; iconName: "plus"
                                          onTriggered: dialogs.pickFiles(files => app.openFiles(files)) }
                            AppMenuItem { text: "Abrir carpeta…"; iconName: "folder-open"
                                          onTriggered: dialogs.pickFolder(dir => app.openFolder(dir)) }
                        }
                    }
                }
            }
        }

        NowBar {
            id: nowbar
            visible: player.state.active
            anchors { left: sidebar.right; right: parent.right; bottom: parent.bottom
                      leftMargin: 12; rightMargin: 12; bottomMargin: 12 }
            onExpand: { Origin.aim(nowbar.thumb, nowbar.picture); app.showPlayer() }
        }

        Loader {
            id: content
            anchors { left: sidebar.right; right: parent.right; top: topbar.bottom
                      bottom: nowbar.visible ? nowbar.top : parent.bottom }
            // each section, folder or list slides in as you get to it
            readonly property string at: window.shellPage + "|" + (window.immersive ? content.lastArgument : app.argument)
            property string lastArgument
            property string shown
            onAtChanged: {
                if (window.immersive) return
                lastArgument = app.argument
                if (shown !== "" && shown !== at && Theme.animated) entrance.restart()
                shown = at
            }
            transform: Translate { id: slide }
            ParallelAnimation {
                id: entrance
                NumberAnimation { target: content; property: "opacity"; from: 0; to: 1; duration: 260; easing.type: Easing.OutCubic }
                NumberAnimation { target: slide; property: "y"; from: 22; to: 0; duration: 300; easing.type: Easing.OutCubic }
            }
            sourceComponent: {
                switch (window.shellPage) {
                case "home": return home
                case "settings": return settings
                case "themes": return themes
                case "playlists": return playlists
                default: return browse
                }
            }
        }
    }

    Component { id: home; HomePage { dialogs: window.dialogsRef; menu: window.menuRef; places: window.places } }
    Component { id: settings; SettingsPage { dialogs: window.dialogsRef } }
    Component { id: themes; ThemesPage { onDress: look => window.dress(look) } }
    Component { id: playlists; PlaylistsPage { dialogs: window.dialogsRef; menu: window.menuRef } }
    Component { id: browse; LibraryPage { dialogs: window.dialogsRef; menu: window.menuRef; section: window.shellPage
                                         places: window.places } }


    // ----- immersive pages ---------------------------------------------------------------
    Loader {
        id: playerLoader
        anchors.fill: parent
        active: window.playerShown
        opacity: flight.opening ? 0 : 1
        sourceComponent: PlayerPage {
            dialogs: window.dialogsRef
            hostWindow: window
            listPicker: window.pickerRef
            miniMode: window.mini
            onToggleFullscreen: window.toggleFullscreen()
            onToggleMini: window.toggleMini()
        }
    }
    Loader {
        id: viewerLoader
        anchors.fill: parent
        active: window.viewerShown
        opacity: flight.opening ? 0 : 1
        sourceComponent: ViewerPage {
            dialogs: window.dialogsRef
            menu: window.menuRef
            listPicker: window.pickerRef
            fullscreen: window.fullscreen
            onToggleFullscreen: window.toggleFullscreen()
        }
    }

    Flight { id: flight; anchors.fill: parent; z: 5 }
    Wipe { id: wipe; anchors.fill: parent; z: 6 }

    Dialogs { id: dialogs }
    ListPicker { id: listPicker; dialogs: window.dialogsRef }
    MediaMenu { id: mediaMenu; dialogs: window.dialogsRef; listPicker: window.pickerRef }

    Modal { // leaving a video with picture changes
        id: saveBox
        property bool canReplace: true
        property string losses
        property bool answered: false
        title: "¿Guardar los cambios de imagen?"
        preferredWidth: 500
        onOpened: answered = false
        onClosed: if (!answered) player.cancelSave()
        AppText { width: parent.width; wrapMode: Text.Wrap; color: Theme.muted; lineHeight: 1.3
                  text: (saveBox.canReplace
                         ? "«Actualizar vídeo» reescribe el original: queda un solo archivo, con los cambios (el anterior va a la papelera). "
                         : "Este formato no se puede reescribir. ")
                        + "«Crear una copia» deja el original como está y crea un vídeo nuevo." }
        AppText { visible: saveBox.losses !== ""; width: parent.width; wrapMode: Text.Wrap; color: Theme.danger
                  text: "Ojo: el vídeo guardado no conservará " + saveBox.losses + ". Si eso te importa, elige «Crear una copia»." }
        AppButton { width: parent.width; visible: saveBox.canReplace; text: "Actualizar vídeo"; iconName: "save-all"; variant: "primary"
                    onClicked: { saveBox.answered = true; saveBox.close(); player.saveAndContinue(true) } }
        AppButton { width: parent.width; text: "Crear una copia"; iconName: "copy"
                    onClicked: { saveBox.answered = true; saveBox.close(); player.saveAndContinue(false) } }
        Row {
            anchors.right: parent.right
            spacing: 10
            AppButton { text: "Seguir editando"; variant: "quiet"; onClicked: saveBox.close() }
            AppButton { text: "No guardar"; variant: "danger"
                        onClicked: { saveBox.answered = true; saveBox.close(); player.discardAndContinue() } }
        }
    }
    Modal {
        id: exportBox
        title: player.state.exportLabel
        visible: player.state.exporting
        closePolicy: Popup.NoAutoClose
        Rectangle {
            width: parent.width; height: 8; radius: 4; color: Theme.raised
            Rectangle { width: parent.width * player.state.exportProgress; height: 8; radius: 4; color: Theme.ember }
        }
        AppText { text: Math.round(player.state.exportProgress * 100) + " % · puede tardar según lo largo que sea el vídeo"
                  color: Theme.muted; width: parent.width; wrapMode: Text.Wrap }
        AppButton { anchors.right: parent.right; text: "Cancelar"; onClicked: player.cancelExport() }
    }
    UpdateNotice { id: updateBox }
    Modal {
        id: pausedBox
        title: "El vídeo se ha pausado"
        AppText { width: parent.width; wrapMode: Text.Wrap; color: Theme.muted; lineHeight: 1.3
                  text: "Al volver atrás, Lumbre lo deja en pausa en la barra de abajo. Si prefieres que se siga reproduciendo, actívalo en Configuración." }
        Row {
            anchors.right: parent.right
            spacing: 10
            AppButton { text: "Ir a Configuración"; onClicked: { pausedBox.close(); app.navigate("settings") } }
            AppButton { text: "Entendido"; variant: "primary"; onClicked: pausedBox.close() }
        }
    }

    DropArea {
        anchors.fill: parent
        onDropped: drop => { if (drop.hasUrls) app.openFiles(drop.urls.map(String)) }
    }

    // ----- messages ----------------------------------------------------------------------
    Rectangle {
        id: toast
        property bool error: false
        property bool undo: false // the message offers to take the last thing back
        function show(text, isError, canUndo) {
            message.text = text
            error = isError
            undo = canUndo === true
            opacity = 1
            fade.interval = undo ? 7000 : 3800
            fade.restart()
        }
        readonly property real extra: undo ? undoButton.width + 8 : 0
        z: 10
        anchors.horizontalCenter: parent.horizontalCenter
        // the offer to undo waits low, above the player, where it hides no button
        y: undo ? parent.height - height - (nowbar.visible ? nowbar.height + 24 : 20) : 74
        width: Math.min(message.implicitWidth + 52 + extra, parent.width - 40)
        height: Math.max(message.height + 24, undo ? 52 : 0)
        radius: Theme.radiusControl
        color: "#f21c2534"
        border.color: error ? "#ff8a80" : "#33ffffff"
        opacity: 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.slow } }
        Accessible.role: Accessible.AlertMessage
        Accessible.name: message.text
        Icon { x: 14; anchors.verticalCenter: parent.verticalCenter; size: 17; name: toast.error ? "circle-alert" : "check"
               color: toast.error ? "#ff8a80" : Theme.ember }
        AppText { id: message; x: 40; anchors.verticalCenter: parent.verticalCenter; width: toast.width - 52 - toast.extra
                color: Theme.stageText; wrapMode: Text.Wrap }
        AppButton {
            id: undoButton
            visible: toast.undo
            anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
            text: "Deshacer"
            iconName: "rotate-ccw"
            overMedia: true
            onClicked: { toast.opacity = 0; toast.undo = false; library.undoRemove() }
        }
        // The offer to undo stays while you are reaching for it. Other messages leave on time
        // even with the pointer resting on them: in the mini player they cover the picture.
        HoverHandler {
            onHoveredChanged: if (hovered) { if (toast.undo) fade.stop() } else if (toast.opacity > 0) fade.restart()
        }
        Timer { id: fade; interval: 3800; onTriggered: toast.opacity = 0 }
        Connections { target: app; function onToast(text, isError) { toast.show(text, isError) } }
        Connections { target: library; function onRemovedFromList(text) { toast.show(text, false, true) } }
    }

    } // end of the scaled interface

    // ----- keyboard ------------------------------------------------------------------------
    readonly property bool asking: dialogs.busy || saveBox.visible || exportBox.visible || pausedBox.visible
        || listPicker.visible || updateBox.visible || (viewerLoader.item !== null && viewerLoader.item.asking)
    function allowed(action) {
        if (asking) return false
        const everywhere = ["search", "open_file"]
        const inPlayer = ["play_pause", "seek_forward", "seek_backward", "volume_up", "volume_down", "fullscreen", "mute",
                          "next", "previous", "speed_up", "speed_down", "speed_reset", "subtitles", "info", "mini_player",
                          "favorite", "rotate"]
        const inViewer = ["play_pause", "seek_forward", "seek_backward", "fullscreen", "next", "previous", "info",
                          "zoom_in", "zoom_out", "zoom_fit", "rotate", "favorite", "slideshow"]
        if (everywhere.indexOf(action) >= 0) return true
        if (playerShown) return inPlayer.indexOf(action) >= 0
        if (viewerShown) return inViewer.indexOf(action) >= 0
        return false
    }
    function perform(action) {
        const v = viewerLoader.item
        const p = playerLoader.item
        if (action === "search") { if (immersive) app.navigate("search"); else if (app.page !== "search") app.navigate("search"); search.forceActiveFocus(); return }
        if (action === "open_file") { dialogs.pickFiles(files => app.openFiles(files)); return }
        if (action === "fullscreen") { toggleFullscreen(); return }
        if (playerShown) {
            p.wake()
            switch (action) {
            case "play_pause": player.playPause(); break
            case "seek_forward": player.seekBy(prefs.values.seek_step); break
            case "seek_backward": player.seekBy(-prefs.values.seek_step); break
            case "volume_up": player.changeVolume(5); break
            case "volume_down": player.changeVolume(-5); break
            case "mute": player.toggleMute(); break
            case "next": player.next(); break
            case "previous": player.previous(); break
            case "speed_up": player.stepSpeed(1); break
            case "speed_down": player.stepSpeed(-1); break
            case "speed_reset": player.setSpeed(1); break
            case "subtitles": player.toggleSubtitles(); break
            case "info": p.openPanel("info"); break
            case "mini_player": toggleMini(); break
            case "favorite": player.toggleFavorite(); break
            case "rotate": player.rotate(); break
            }
        } else if (viewerShown) {
            switch (action) {
            case "seek_forward": case "next": viewer.next(); break
            case "seek_backward": case "previous": viewer.previous(); break
            case "zoom_in": v.zoomBy(1.25); break
            case "zoom_out": v.zoomBy(0.8); break
            case "zoom_fit": v.fit(); break
            case "rotate": viewer.state.editing ? viewer.rotate(1) : v.rotateView(); break
            case "favorite": viewer.toggleFavorite(); break
            case "info": v.infoOpen = !v.infoOpen; break
            case "slideshow": case "play_pause": viewer.setSlideshow(!viewer.state.slideshow); break
            }
        }
    }
    Instantiator {
        model: prefs.shortcutList
        delegate: Shortcut {
            required property var modelData
            sequence: modelData.keys
            enabled: window.allowed(modelData.action)
            autoRepeat: ["play_pause", "fullscreen", "mute", "mini_player"].indexOf(modelData.action) < 0
            onActivated: window.perform(modelData.action)
        }
    }
    Shortcut {
        sequence: "Esc"
        enabled: !window.asking
        onActivated: {
            if (window.fullscreen) window.toggleFullscreen()
            else if (window.mini) window.toggleMini()
            else if (window.viewerShown && viewerLoader.item.cropping) viewerLoader.item.cropping = false
            else if (window.immersive) app.back()
            else if (library.gridModel.selectedCount > 0) library.gridModel.clearSelection()
        }
    }
}
