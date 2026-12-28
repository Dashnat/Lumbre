import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Effects
import "../components"
import "../components/ambients"
import "../components/ambients/Ambients.js" as Ambients
import "../components/themes"
import "../components/themes/Themes.js" as Themes
import "../theme"

// Controls drawn over the video, which the window renders underneath.
Item {
    id: page
    property var dialogs
    property var hostWindow
    property var listPicker
    readonly property bool song: s.kind === "audio"
    readonly property bool phone: song && !miniMode && prefs.values.music_look === "phone"
    readonly property bool themed: song && !miniMode && Themes.themed(prefs.values.music_look)
    readonly property bool ownScreen: phone || themed // the song screen brings its own controls
    onSongChanged: if (song && (panelTab === "picture" || panelTab === "subtitles")) panelOpen = false
    property bool miniMode: false
    signal toggleFullscreen()
    signal toggleMini()

    readonly property var s: player.state
    property bool panelOpen: false
    property string panelTab: "audio"
    readonly property real videoRightMargin: panelOpen && !miniMode ? panel.width : 0
    property bool showRemaining: false
    property bool chrome: true
    readonly property bool holdChrome: s.paused || s.error !== "" || timeline.scrubbing || panelOpen
        || speedMenu.visible || aspectMenu.visible || repeatMenu.visible || optionsMenu.visible || song
        || volumeHover.hovered || phoneView.volumeWanted || themedView.volumeWanted || bottomHover.hovered || topHover.hovered
    readonly property bool visibleChrome: chrome || holdChrome
    // where the cover of a song is drawn, for the picture that grows into it
    readonly property Item coverArt: themed ? themedView.coverArt : phone ? phoneView.coverArt : classicCover
    readonly property real subtitleInset: visibleChrome && height > 0 ? (bottom.height - (miniMode ? 0 : 24)) / height : 0

    onSubtitleInsetChanged: player.setSubtitleInset(subtitleInset)
    Component.onCompleted: player.setSubtitleInset(subtitleInset)
    Component.onDestruction: player.setSubtitleInset(0)

    function wake() { chrome = true; hideTimer.restart() }
    function openPanel(tab) {
        if (panelOpen && panelTab === tab) { panelOpen = false; return }
        panelTab = tab
        panelOpen = true
        if (tab === "info") player.refreshInfo()
    }

    Timer { id: hideTimer; interval: 2600; running: true; onTriggered: page.chrome = false }
    Timer { interval: 1500; repeat: true; running: page.panelOpen && page.panelTab === "info"; onTriggered: player.refreshInfo() }

    // ----- menus, at the page: both looks of a song open them ------------------
    AppMenu {
        id: speedMenu
        implicitWidth: 210
        Instantiator {
            model: player.speeds
            delegate: AppMenuItem {
                required property var modelData
                text: modelData + "x"
                checkable: true
                checked: Math.abs(page.s.speed - modelData) < 0.01
                onTriggered: player.setSpeed(modelData)
            }
            onObjectAdded: (index, object) => speedMenu.insertItem(index, object)
            onObjectRemoved: (index, object) => speedMenu.removeItem(object)
        }
        AppMenuItem {
            text: "Otra velocidad…"
            onTriggered: page.dialogs.prompt("Velocidad (0,25 a 4)", String(page.s.speed), "Aplicar", text => {
                const value = parseFloat(text.replace(",", "."))
                if (!isNaN(value)) player.setSpeed(value)
            })
        }
    }
    AppMenu {
        id: aspectMenu
        implicitWidth: 280
        AppMenuItem { text: "Ajustar (proporción original)"; checkable: true; checked: page.s.aspect === "fit"; onTriggered: player.setAspect("fit") }
        AppMenuItem { text: "Recortar para llenar"; checkable: true; checked: page.s.aspect === "crop"; onTriggered: player.setAspect("crop") }
        AppMenuItem { text: "Estirar para llenar"; checkable: true; checked: page.s.aspect === "stretch"; onTriggered: player.setAspect("stretch") }
        AppMenuItem { text: "Tamaño original"; checkable: true; checked: page.s.aspect === "original"; onTriggered: player.setAspect("original") }
    }
    AppMenu {
        id: optionsMenu
        implicitWidth: 320
        component Title: MenuItem {
            enabled: false
            implicitHeight: 30
            contentItem: AppText { text: parent.text; color: Theme.muted; font.pixelSize: Theme.small
                                   verticalAlignment: Text.AlignVCenter; leftPadding: 4 }
            background: null
        }
        Title { text: "Cuando termina un vídeo" }
        AppMenuItem { text: "Pasar al siguiente y reproducir"; checkable: true
                      checked: prefs.values.end_action === "play"; onTriggered: prefs.set("end_action", "play") }
        AppMenuItem { text: "Pasar al siguiente en pausa"; checkable: true
                      checked: prefs.values.end_action === "next_paused"; onTriggered: prefs.set("end_action", "next_paused") }
        AppMenuItem { text: "No hacer nada"; checkable: true
                      checked: prefs.values.end_action === "stop"; onTriggered: prefs.set("end_action", "stop") }
        MenuSeparator { contentItem: Rectangle { implicitHeight: 1; color: Theme.line } }
        Title { text: "Las flechas y los botones saltan" }
        AppMenuItem { text: "5 segundos"; checkable: true; checked: prefs.values.seek_step === 5; onTriggered: prefs.set("seek_step", 5) }
        AppMenuItem { text: "10 segundos"; checkable: true; checked: prefs.values.seek_step === 10; onTriggered: prefs.set("seek_step", 10) }
        AppMenuItem { text: "30 segundos"; checkable: true; checked: prefs.values.seek_step === 30; onTriggered: prefs.set("seek_step", 30) }
        AppMenuItem {
            text: [5, 10, 30].indexOf(prefs.values.seek_step) < 0 ? "Otro (" + prefs.values.seek_step + " s)…" : "Otro…"
            onTriggered: page.dialogs.prompt("Segundos por salto", String(prefs.values.seek_step), "Aplicar", text => {
                const value = parseInt(text)
                if (!isNaN(value)) prefs.set("seek_step", value)
            })
        }
    }
    RepeatMenu { id: repeatMenu }

    // ----- a song: its cover ----------------------------------------------------
    Rectangle {
        anchors.fill: surfaceArea
        visible: page.song && !page.miniMode && page.s.error === "" && !page.ownScreen
        gradient: Gradient {
            GradientStop { position: 0; color: "#241a2c" }
            GradientStop { position: 1; color: "#0d1220" }
        }
        Scene { id: stageScene; anchors.fill: parent; kind: prefs.values.ambient; visible: kind !== "none" }
        Rectangle { anchors.fill: parent; visible: stageScene.visible
                    color: Ambients.isLight(stageScene.kind) ? "#b8000000" : "#52000000" }
        Column {
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -24
            spacing: 14
            width: Math.min(520, parent.width - 48)
            Item {
                id: classicCover
                anchors.horizontalCenter: parent.horizontalCenter
                width: Math.max(120, Math.min(360, parent.width, page.height - 330)); height: width
                Rectangle { anchors.centerIn: parent; width: parent.width + 36; height: width; radius: 40; color: "#14ffb547" }
                Rectangle {
                    anchors.fill: parent
                    radius: 24
                    gradient: Gradient {
                        GradientStop { position: 0; color: "#e8434c" }
                        GradientStop { position: 1; color: "#f7a928" }
                    }
                    Icon { anchors.centerIn: parent; name: "music"; size: parent.width * 0.3; color: "white"
                           visible: art.status !== Image.Ready }
                }
                Item {
                    id: shape
                    anchors.fill: parent
                    visible: false
                    layer.enabled: true
                    Rectangle { anchors.fill: parent; radius: 24 }
                }
                Image { id: art; anchors.fill: parent; visible: false; source: page.song ? page.s.cover : ""
                        fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize.width: 720
                        layer.enabled: true }
                MultiEffect { anchors.fill: parent; source: art; maskEnabled: true; maskSource: shape
                              visible: art.status === Image.Ready }
            }
            Heading { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: page.s.title
                      color: Theme.stageText; font.pixelSize: 24 }
            AppText { width: parent.width; horizontalAlignment: Text.AlignHCenter; text: page.s.artist
                      color: Theme.stageMuted }
        }
    }

    // ----- pointer and touch on the picture ------------------------------------
    // Pointer handlers, not a MouseArea: a MouseArea also receives the mouse events
    // Qt makes up from touches, so one tap would do two things.
    Item {
        id: surfaceArea
        anchors.fill: parent
        anchors.rightMargin: page.videoRightMargin
        readonly property bool zoomed: page.s.zoom > 0.01

        HoverHandler {
            cursorShape: page.visibleChrome ? Qt.ArrowCursor : Qt.BlankCursor
            onPointChanged: page.wake()
        }
        TapHandler { // mouse and touchpad
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            onTapped: {
                if (tapCount === 1 && !page.miniMode) clickTimer.restart()
                else if (tapCount === 2) {
                    clickTimer.stop()
                    if (page.miniMode) page.toggleMini(); else page.toggleFullscreen()
                }
            }
        }
        Timer { id: clickTimer; interval: Qt.styleHints.mouseDoubleClickInterval; onTriggered: player.playPause() }
        WheelHandler {
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            onWheel: event => { player.changeVolume(event.angleDelta.y / 24); page.wake() }
        }
        DragHandler { // move the frameless mini player, or an enlarged picture
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            enabled: page.miniMode || surfaceArea.zoomed
            target: null
            property point last
            onActiveChanged: {
                last = Qt.point(0, 0)
                if (active && page.miniMode && page.hostWindow) page.hostWindow.startSystemMove()
            }
            onTranslationChanged: {
                if (!active || page.miniMode) return
                player.panBy((translation.x - last.x) / surfaceArea.width, (translation.y - last.y) / surfaceArea.height)
                last = Qt.point(translation.x, translation.y)
            }
        }

        TapHandler {
            acceptedDevices: PointerDevice.TouchScreen
            onTapped: page.wake()
            onDoubleTapped: point => {
                const x = point.position.x / surfaceArea.width
                if (x < 0.35) player.seekBy(-prefs.values.seek_step)
                else if (x > 0.65) player.seekBy(prefs.values.seek_step)
                else player.playPause()
            }
        }
        DragHandler {
            id: swipe
            acceptedDevices: PointerDevice.TouchScreen
            target: null
            property string axis: ""
            property real start: 0
            property bool left: false
            property point last
            onActiveChanged: {
                if (!active && axis === "x") player.seek(start + last.x / surfaceArea.width * 90)
                axis = ""
                last = Qt.point(0, 0)
            }
            onTranslationChanged: {
                if (!active) return
                if (surfaceArea.zoomed) { // one finger looks around an enlarged picture
                    player.panBy((translation.x - last.x) / surfaceArea.width, (translation.y - last.y) / surfaceArea.height)
                    last = Qt.point(translation.x, translation.y)
                    return
                }
                if (!axis && Math.max(Math.abs(translation.x), Math.abs(translation.y)) > 16) {
                    axis = Math.abs(translation.x) > Math.abs(translation.y) ? "x" : "y"
                    left = centroid.pressPosition.x < surfaceArea.width / 2
                    if (page.song) left = false // a song has no brightness to drag
                    start = axis === "x" ? page.s.position : left ? page.s.brightness : page.s.volume
                }
                last = Qt.point(translation.x, translation.y)
                if (axis === "y") {
                    const change = -translation.y / surfaceArea.height * 140
                    if (left) player.setAdjustment("brightness", Math.round(start + change))
                    else player.setVolume(start + change)
                }
            }
        }
        PinchHandler {
            target: null
            property real start: 0
            onActiveChanged: if (active) start = page.s.zoom
            onActiveScaleChanged: if (active) player.setZoom(start + Math.log2(activeScale))
        }
    }

    PhoneSong {
        id: phoneView
        anchors.fill: surfaceArea
        visible: page.phone && page.s.error === ""
        panel: page.panelOpen ? page.panelTab : ""
        onSpeedRequested: speedMenu.popup()
        onRepeatRequested: repeatMenu.popup()
        onOptionsRequested: optionsMenu.popup()
        onPanelRequested: tab => page.openPanel(tab)
        onMiniRequested: page.toggleMini()
        onFullscreenRequested: page.toggleFullscreen()
    }

    ThemedSong {
        id: themedView
        anchors.fill: surfaceArea
        visible: page.themed && page.s.error === ""
        look: page.themed ? prefs.values.music_look : "vinyl"
        panel: page.panelOpen ? page.panelTab : ""
        onSpeedRequested: speedMenu.popup()
        onRepeatRequested: repeatMenu.popup()
        onOptionsRequested: optionsMenu.popup()
        onPanelRequested: tab => page.openPanel(tab)
        onMiniRequested: page.toggleMini()
        onFullscreenRequested: page.toggleFullscreen()
    }

    // ----- error -------------------------------------------------------------------
    Rectangle {
        anchors.centerIn: surfaceArea
        visible: page.s.error !== ""
        width: Math.min(460, surfaceArea.width - 40)
        height: errorColumn.height + 48
        radius: Theme.radiusPanel
        color: Theme.glass
        Column {
            id: errorColumn
            anchors.centerIn: parent
            width: parent.width - 48
            spacing: 14
            Icon { name: "circle-alert"; size: 34; color: Theme.ember; anchors.horizontalCenter: parent.horizontalCenter }
            AppText { width: parent.width; text: page.s.error; color: Theme.stageText; wrapMode: Text.Wrap; horizontalAlignment: Text.AlignHCenter }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 10
                AppButton { text: "Volver"; iconName: "arrow-left"; overMedia: true; onClicked: app.back() }
                AppButton { text: "Siguiente"; iconName: "skip-forward"; variant: "primary"
                            visible: page.s.hasNext; onClicked: player.next() }
            }
        }
    }
    Rectangle {
        anchors.centerIn: surfaceArea
        visible: page.s.videoError !== ""
        width: Math.min(460, surfaceArea.width - 40)
        height: glError.height + 40
        radius: Theme.radiusPanel
        color: Theme.glass
        AppText { id: glError; anchors.centerIn: parent; width: parent.width - 40; wrapMode: Text.Wrap
                text: page.s.videoError; color: Theme.stageText }
    }

    // ----- top ---------------------------------------------------------------------
    Rectangle {
        id: top
        anchors { left: parent.left; right: parent.right; rightMargin: page.videoRightMargin }
        height: 86
        opacity: page.visibleChrome ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: Theme.slow } }
        gradient: Gradient {
            GradientStop { position: 0; color: page.themed ? "#00000000" : "#cc000000" }
            GradientStop { position: 1; color: "#00000000" }
        }
        // a theme keeps its own colours up here: the buttons get a dark seat of their own
        Rectangle { visible: page.themed; x: 8; y: 10; width: 50; height: 46; radius: 23; color: "#a6000000" }
        Rectangle { visible: page.themed; anchors { right: parent.right; rightMargin: 8 } y: 10
                    width: actions.width + 12; height: 46; radius: 23; color: "#a6000000" }
        HoverHandler { id: topHover }
        MouseArea { anchors.fill: parent; enabled: !page.miniMode }
        Row {
            x: 14; y: 14
            spacing: 10
            IconButton { iconName: "arrow-left"; tip: "Volver (Esc)"; overMedia: true; onClicked: app.back() }
            Heading { visible: !page.miniMode && !page.ownScreen; width: Math.min(implicitWidth, top.width - (top.width > 620 ? 380 : 260))
                      anchors.verticalCenter: parent.verticalCenter; text: page.s.title; color: Theme.stageText }
        }
        Row {
            id: actions
            anchors { right: parent.right; rightMargin: 14 }
            y: 14
            spacing: 4
            IconButton { visible: !page.miniMode; iconName: page.s.favorite ? "heart-filled" : "heart"; overMedia: true; active: page.s.favorite
                         tip: page.s.favorite ? "Quitar de favoritos" : "Añadir a favoritos"; onClicked: player.toggleFavorite() }
            AppButton { visible: !page.miniMode; iconName: "list-plus"; text: top.width > 620 ? "Añadir a lista" : ""
                        Accessible.name: "Añadir a una lista"; overMedia: true; variant: "quiet"
                        onClicked: page.listPicker.openFor([page.s.path]) }
            IconButton { visible: !page.miniMode; iconName: "info"; overMedia: true; tip: "Información técnica"
                         active: page.panelOpen && page.panelTab === "info"; onClicked: page.openPanel("info") }
            IconButton { visible: page.miniMode; iconName: "expand"; overMedia: true; tip: "Salir del minirreproductor"
                         onClicked: page.toggleMini() }
        }
    }

    // ----- resume notice -------------------------------------------------------------
    Rectangle {
        id: resume
        property bool dismissed: false
        visible: page.s.resumedFrom > 0 && !dismissed && !page.miniMode && page.s.error === ""
        anchors { left: parent.left; leftMargin: 20; top: top.bottom }
        width: resumeRow.width + 24
        height: 50
        radius: Theme.radiusControl
        color: Theme.glass
        Row {
            id: resumeRow
            anchors.centerIn: parent
            spacing: 12
            AppText { text: "Continuando desde " + player.formatTime(page.s.resumedFrom); color: Theme.stageText
                    anchors.verticalCenter: parent.verticalCenter }
            AppButton { text: "Empezar desde el principio"; overMedia: true; onClicked: player.restart() }
        }
        Timer { id: resumeTimer; interval: 6000; onTriggered: resume.dismissed = true }
        Connections {
            target: player
            function onMediaChanged() { resume.dismissed = false; resumeTimer.restart() }
        }
        Component.onCompleted: resumeTimer.start()
    }

    // ----- bottom controls -----------------------------------------------------------
    Rectangle {
        id: bottom
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom; rightMargin: page.videoRightMargin }
        height: page.miniMode ? 76 : 132
        opacity: page.visibleChrome ? 1 : 0
        visible: opacity > 0 && !page.ownScreen // those screens have their own controls
        Behavior on opacity { NumberAnimation { duration: Theme.slow } }
        gradient: Gradient {
            GradientStop { position: 0; color: "#00000000" }
            GradientStop { position: 0.55; color: "#b3000000" }
            GradientStop { position: 1; color: "#e6000000" }
        }
        HoverHandler { id: bottomHover }
        MouseArea { anchors { left: parent.left; right: parent.right; top: timeline.top; bottom: parent.bottom } }

        Timeline {
            id: timeline
            anchors { left: parent.left; right: parent.right; bottom: controls.top; leftMargin: 22; rightMargin: 22; bottomMargin: 4 }
            position: page.s.position
            duration: page.s.duration
            previewSource: page.s.previewSource
        }

        Item {
            id: controls
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 12; bottomMargin: page.miniMode ? 6 : 14 }
            height: 44

            Row {
                id: leftControls
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2
                IconButton { iconName: "skip-back"; tip: "Anterior (" + prefs.values.shortcuts.previous + ")"; overMedia: true; onClicked: player.previous() }
                IconButton { iconName: page.s.paused ? "play" : "pause"; iconSize: 26; implicitWidth: 46
                             tip: page.s.paused ? "Reproducir" : "Pausar"; overMedia: true; onClicked: player.playPause() }
                IconButton { iconName: "skip-forward"; tip: "Siguiente (" + prefs.values.shortcuts.next + ")"; overMedia: true
                             enabled: page.s.hasNext; onClicked: player.next() }
                IconButton { visible: controls.width > 1060 && !page.miniMode; iconName: "square"; iconSize: 16; tip: "Detener"; overMedia: true; onClicked: player.stop() }
                AppButton { visible: controls.width > 760 && !page.miniMode; iconName: "rewind"; text: prefs.values.seek_step + " s"
                            Accessible.name: "Retroceder " + prefs.values.seek_step + " segundos"; overMedia: true; variant: "quiet"
                            onClicked: player.seekBy(-prefs.values.seek_step) }
                AppButton { visible: controls.width > 760 && !page.miniMode; iconName: "fast-forward"; text: prefs.values.seek_step + " s"
                            Accessible.name: "Avanzar " + prefs.values.seek_step + " segundos"; overMedia: true; variant: "quiet"
                            onClicked: player.seekBy(prefs.values.seek_step) }
                IconButton {
                    id: volumeButton
                    visible: !page.miniMode
                    iconName: page.s.muted || page.s.volume === 0 ? "volume-x" : page.s.volume < 50 ? "volume-1" : "volume-2"
                    tip: page.s.muted ? "Activar sonido" : "Silenciar"
                    overMedia: true
                    onClicked: player.toggleMute()
                }
                AppSlider {
                    visible: !page.miniMode && controls.width > 980
                    width: 100
                    anchors.verticalCenter: parent.verticalCenter
                    overMedia: true
                    from: 0; to: 130
                    value: page.s.muted ? 0 : page.s.volume
                    Accessible.name: "Volumen"
                    onMoved: player.setVolume(value)
                    HoverHandler { id: volumeHover }
                }
                ValueField {
                    visible: !page.miniMode && controls.width > 980
                    width: 40
                    anchors.verticalCenter: parent.verticalCenter
                    value: page.s.volume; from: 0; to: 130
                    Accessible.name: "Volumen, de 0 a 130"
                    onPicked: x => player.setVolume(x)
                }
                AppText {
                    visible: !page.miniMode
                    anchors.verticalCenter: parent.verticalCenter
                    leftPadding: 10
                    color: Theme.stageText
                    font.features: ({"tnum": 1})
                    text: player.formatTime(page.s.position) + "  /  "
                          + (page.showRemaining ? "-" + player.formatTime(page.s.duration - page.s.position)
                                                : player.formatTime(page.s.duration))
                    TapHandler { onTapped: page.showRemaining = !page.showRemaining }
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                }
            }

            Row {
                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                spacing: 2
                AppButton {
                    visible: !page.miniMode
                    text: page.s.speed + "x"
                    Accessible.name: "Velocidad de reproducción"
                    overMedia: true
                    variant: "quiet"
                    onClicked: speedMenu.popup()
                }
                IconButton { visible: !page.miniMode; iconName: page.s.repeat === "one" ? "repeat-1" : "repeat"; overMedia: true
                             active: page.s.repeat !== "off"
                             tip: page.s.repeat === "off" ? "Repetir: no" : page.s.repeat === "all" ? "Repetir la lista" : "Repetir este archivo"
                             onClicked: repeatMenu.popup() }
                IconButton { visible: !page.miniMode && controls.width > 880; iconName: "shuffle"; overMedia: true; active: page.s.shuffle
                             tip: "Aleatorio"; onClicked: player.toggleShuffle() }
                IconButton { visible: !page.miniMode && !page.song; iconName: "captions"; overMedia: true; tip: "Subtítulos"
                             active: page.panelOpen && page.panelTab === "subtitles"; onClicked: page.openPanel("subtitles") }
                IconButton { visible: !page.miniMode; iconName: "audio-lines"; overMedia: true; tip: "Audio"
                             active: page.panelOpen && page.panelTab === "audio"; onClicked: page.openPanel("audio") }
                IconButton {
                    visible: !page.miniMode && !page.song
                    iconName: "frame"
                    overMedia: true
                    tip: "Encuadre"
                    onClicked: aspectMenu.popup()
                }
                IconButton { visible: !page.miniMode && !page.song; iconName: "sliders-horizontal"; overMedia: true; tip: "Imagen"
                             active: page.panelOpen && page.panelTab === "picture"; onClicked: page.openPanel("picture") }
                IconButton { visible: !page.miniMode; iconName: "list"; overMedia: true; tip: "Cola de reproducción"
                             active: page.panelOpen && page.panelTab === "queue"; onClicked: page.openPanel("queue") }
                IconButton {
                    visible: !page.miniMode
                    iconName: "settings"
                    overMedia: true
                    tip: "Al terminar y saltos"
                    onClicked: optionsMenu.popup()
                }
                IconButton { visible: controls.width > 680 || page.miniMode; iconName: "picture-in-picture-2"; overMedia: true
                             tip: page.miniMode ? "Salir del minirreproductor" : "Minirreproductor"; onClicked: page.toggleMini() }
                IconButton { visible: !page.miniMode; iconName: "maximize"; overMedia: true; tip: "Pantalla completa (" + prefs.values.shortcuts.fullscreen + ")"
                             onClicked: page.toggleFullscreen() }
            }
        }
    }

    // ----- side panel ----------------------------------------------------------------
    Rectangle {
        id: panel
        visible: page.panelOpen && !page.miniMode
        anchors { top: parent.top; bottom: parent.bottom; right: parent.right }
        width: Math.min(340, page.width * 0.46)
        color: "#111824"
        MouseArea { anchors.fill: parent; hoverEnabled: true; onWheel: wheel => wheel.accepted = true }

        Item {
            id: panelHead
            width: parent.width
            height: 60
            Heading { x: 20; anchors.verticalCenter: parent.verticalCenter; color: Theme.stageText
                      text: ({audio: "Audio", subtitles: "Subtítulos", picture: "Imagen", info: "Información", queue: "Cola"})[page.panelTab] || "" }
            IconButton { anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                         iconName: "x"; tip: "Cerrar panel"; overMedia: true; onClicked: page.panelOpen = false }
        }

        component Choice: AppButton {
            property bool chosen: false
            property string detail
            width: parent.width
            overMedia: true
            variant: chosen ? "primary" : "secondary"
            Accessible.checked: chosen
        }
        component Stepper: Column {
            id: stepper
            property string label
            property real amount: 0
            signal step(real delta)
            signal typed(real seconds)
            width: parent.width
            spacing: 8
            Item {
                width: parent.width
                height: 26
                AppText { text: stepper.label; color: Theme.stageText; anchors.verticalCenter: parent.verticalCenter }
                ValueField { anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                             value: stepper.amount; from: -600; to: 600; decimals: 1; suffix: " s"
                             Accessible.name: stepper.label + " en segundos"; onPicked: x => stepper.typed(x) }
            }
            Row {
                spacing: 8
                AppButton { text: "Adelantar"; iconName: "minus"; overMedia: true; onClicked: step(-0.1) }
                AppButton { text: "Retrasar"; iconName: "plus"; overMedia: true; onClicked: step(0.1) }
                AppButton { text: "0"; Accessible.name: "Restablecer sincronización"; overMedia: true; onClicked: step(0) }
            }
        }
        component Adjust: Column {
            id: adjust
            property string label
            property string key
            readonly property int amount: player.state[key]
            readonly property bool pending: player.state.pending.indexOf(key) >= 0
            width: parent.width
            Item {
                width: parent.width
                height: 32
                AppText { anchors.verticalCenter: parent.verticalCenter; text: adjust.label; color: Theme.stageMuted
                          font.pixelSize: Theme.small }
                Row {
                    anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                    spacing: 2
                    IconButton { visible: adjust.pending; implicitWidth: 30; implicitHeight: 30; iconSize: 16; overMedia: true
                                 iconName: "check"; tip: "Aceptar " + adjust.label.toLowerCase()
                                 onClicked: player.confirmAdjustment(adjust.key) }
                    IconButton { visible: adjust.pending; implicitWidth: 30; implicitHeight: 30; iconSize: 16; overMedia: true
                                 iconName: "rotate-ccw"; tip: "Deshacer " + adjust.label.toLowerCase()
                                 onClicked: player.revertAdjustment(adjust.key) }
                    ValueField { anchors.verticalCenter: parent.verticalCenter; value: adjust.amount; Accessible.name: adjust.label
                                 onPicked: x => player.setAdjustment(adjust.key, Math.round(x)) }
                }
            }
            AppSlider { width: parent.width; overMedia: true; centered: true; from: -100; to: 100; stepSize: 1
                        value: adjust.amount; Accessible.name: adjust.label
                        onMoved: player.setAdjustment(adjust.key, Math.round(value)) }
        }

        ListView { // the play queue, with its pictures and lengths
            id: queueList
            anchors { top: panelHead.bottom; bottom: parent.bottom; left: parent.left; right: parent.right
                      leftMargin: 10; rightMargin: 6; bottomMargin: 8 }
            visible: page.panelTab === "queue"
            clip: true
            spacing: 4
            model: visible && panel.visible ? library.queueModel : null
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: AppScrollBar {}
            onCountChanged: Qt.callLater(() => positionViewAtIndex(page.s.index, ListView.Contain))
            delegate: MediaRow {
                width: queueList.width - 8
                overMedia: true
                trailing: 6
                playing: index === page.s.index
                onOpened: player.jump(index)
                onMenuRequested: page.listPicker.openFor([library.queueModel.get(index).path])
            }
        }
        Flickable {
            visible: page.panelTab !== "queue"
            anchors { top: panelHead.bottom; bottom: parent.bottom; left: parent.left; right: parent.right }
            contentHeight: panelBody.height + 30
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: AppScrollBar {}

            Column {
                id: panelBody
                x: 20
                width: parent.width - 40

                Column { // audio
                    width: parent.width
                    spacing: 16
                    visible: page.panelTab === "audio"
                    Column {
                        width: parent.width
                        spacing: 6
                        Repeater {
                            model: page.s.audioTracks
                            delegate: Choice {
                                required property var modelData
                                text: modelData.label + (modelData.detail ? "  (" + modelData.detail + ")" : "")
                                chosen: modelData.selected
                                onClicked: player.setAudioTrack(modelData.id)
                            }
                        }
                        AppText { visible: page.s.audioTracks.length === 0; text: "Este archivo no tiene audio."; color: Theme.stageMuted }
                    }
                    Stepper { label: "Sincronía del audio"; amount: page.s.audioDelay; onStep: delta => player.shiftAudio(delta)
                              onTyped: seconds => player.setAudioDelay(seconds) }
                    AppSwitch {
                        id: normalize
                        width: parent.width
                        text: "Normalizar volumen"
                        palette.windowText: Theme.stageText
                        contentItem: AppText { leftPadding: 50; text: normalize.text; color: Theme.stageText; verticalAlignment: Text.AlignVCenter }
                        checked: page.s.normalize
                        onToggled: player.setNormalize(checked)
                    }
                    AppText { text: "Ecualizador"; color: Theme.stageText; font.weight: Font.DemiBold }
                    AppText {
                        width: parent.width; wrapMode: Text.Wrap; color: Theme.stageMuted; font.pixelSize: Theme.small
                        text: page.s.eqShared
                              ? (page.song ? "Es el mismo para todas las canciones: si lo cambias aquí, cambia en todas."
                                           : "Es el mismo para todos los vídeos: si lo cambias aquí, cambia en todos.")
                              : "Es solo para este archivo. En Configuración puedes usar uno igual para "
                                + (page.song ? "toda la música." : "todos los vídeos.")
                    }
                    AppButton { text: "Abrir Configuración"; iconName: "settings"; overMedia: true; implicitHeight: 30
                                onClicked: app.navigate("settings") }
                    Flow {
                        width: parent.width
                        spacing: 6
                        Repeater {
                            model: player.eqPresets
                            delegate: AppButton { required property var modelData; text: modelData; overMedia: true
                                                  variant: String(player.eqValues[modelData]) === String(page.s.equalizer) ? "primary" : "secondary"
                                                  implicitHeight: 30; onClicked: player.equalizerPreset(modelData) }
                        }
                    }
                    Row {
                        width: parent.width
                        Repeater {
                            model: player.eqBands
                            delegate: Column {
                                required property var modelData
                                required property int index
                                width: panelBody.width / 10
                                spacing: 4
                                AppSlider { orientation: Qt.Vertical; overMedia: true; from: -12; to: 12; stepSize: 0.5
                                            anchors.horizontalCenter: parent.horizontalCenter
                                            value: page.s.equalizer[index]
                                            Accessible.name: modelData + " hercios"
                                            onMoved: player.setEqualizerBand(index, value) }
                                ValueField { width: parent.width - 1; implicitWidth: 28; padding: 0; font.pixelSize: 10
                                             anchors.horizontalCenter: parent.horizontalCenter
                                             value: page.s.equalizer[index]; from: -12; to: 12
                                             decimals: value % 1 === 0 ? 0 : 1
                                             Accessible.name: modelData + " hercios, en decibelios"
                                             onPicked: x => player.setEqualizerBand(index, x) }
                                AppText { width: parent.width; horizontalAlignment: Text.AlignHCenter; color: Theme.stageMuted; font.pixelSize: 10
                                        text: modelData >= 1000 ? modelData / 1000 + "k" : modelData }
                            }
                        }
                    }
                    AppText { width: parent.width; wrapMode: Text.Wrap; color: Theme.stageMuted; font.pixelSize: Theme.small
                              text: "Haz clic en un número para escribirlo." }
                    AppButton { text: "Restablecer sonido"; iconName: "rotate-ccw"; overMedia: true; onClicked: player.resetAudio() }
                }

                Column { // subtitles
                    width: parent.width
                    spacing: 16
                    visible: page.panelTab === "subtitles"
                    Column {
                        width: parent.width
                        spacing: 6
                        Choice { text: "Sin subtítulos"; chosen: !page.s.subtitleTracks.some(t => t.selected)
                                 onClicked: player.setSubtitleTrack(0) }
                        Repeater {
                            model: page.s.subtitleTracks
                            delegate: Choice {
                                required property var modelData
                                text: modelData.label
                                chosen: modelData.selected
                                onClicked: player.setSubtitleTrack(modelData.id)
                            }
                        }
                    }
                    AppButton { text: "Cargar archivo…"; iconName: "upload"; overMedia: true
                                onClicked: page.dialogs.pickSubtitle(url => player.loadSubtitle(url)) }
                    AppButton { text: page.s.subtitlesVisible ? "Ocultar subtítulos" : "Mostrar subtítulos"; iconName: "captions"
                                overMedia: true; onClicked: player.toggleSubtitles() }
                    Stepper { label: "Sincronía"; amount: page.s.subDelay; onStep: delta => player.shiftSubtitles(delta)
                              onTyped: seconds => player.setSubtitleDelay(seconds) }
                    SubtitleStyle { width: parent.width }
                }

                Column { // picture
                    width: parent.width
                    spacing: 12
                    visible: page.panelTab === "picture"
                    AppText { width: parent.width; wrapMode: Text.Wrap; color: Theme.stageMuted; font.pixelSize: Theme.small
                              text: "Cada cambio se puede aceptar (✓) o deshacer (↺) por separado. Al salir del vídeo te preguntaré si quieres guardarlos." }
                    Adjust { label: "Brillo"; key: "brightness" }
                    Adjust { label: "Contraste"; key: "contrast" }
                    Adjust { label: "Saturación"; key: "saturation" }
                    Adjust { label: "Gamma"; key: "gamma" }
                    Column {
                        width: parent.width
                        Item {
                            width: parent.width; height: 30
                            AppText { text: "Zoom"; color: Theme.stageMuted; font.pixelSize: Theme.small
                                      anchors.verticalCenter: parent.verticalCenter }
                            ValueField { anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                                         value: Math.round(Math.pow(2, page.s.zoom) * 100); from: 50; to: 400; suffix: " %"
                                         Accessible.name: "Zoom en por ciento"; onPicked: x => player.setZoom(Math.log2(x / 100)) }
                        }
                        AppSlider { width: parent.width; overMedia: true; from: -1; to: 2; value: page.s.zoom
                                    Accessible.name: "Zoom"; onMoved: player.setZoom(value) }
                    }
                    AppText { text: "Proporción"; color: Theme.stageMuted; font.pixelSize: Theme.small }
                    Segmented { overMedia: true; value: page.s.aspectRatio
                                options: [{label: "Original", value: ""}, {label: "16:9", value: "16:9"}, {label: "4:3", value: "4:3"}, {label: "21:9", value: "21:9"}]
                                onPicked: v => player.setAspectRatio(v) }
                    Flow {
                        width: parent.width
                        spacing: 8
                        AppButton { text: "Girar 90°"; iconName: "rotate-cw"; overMedia: true; onClicked: player.rotate() }
                        AppButton { text: "Voltear horizontal"; iconName: "flip-vertical-2"; overMedia: true
                                    variant: page.s.flipH ? "primary" : "secondary"; onClicked: player.toggleFlip("h") }
                        AppButton { text: "Voltear vertical"; iconName: "flip-horizontal-2"; overMedia: true
                                    variant: page.s.flipV ? "primary" : "secondary"; onClicked: player.toggleFlip("v") }
                        AppButton { text: "Restablecer"; iconName: "rotate-ccw"; overMedia: true; onClicked: player.resetPicture() }
                    }
                }

                Column { // info
                    width: parent.width
                    spacing: 10
                    visible: page.panelTab === "info"
                    AppText { visible: page.s.info.length === 0; text: "Sin datos de este archivo."; color: Theme.stageMuted }
                    Repeater {
                        model: page.s.info
                        delegate: Column {
                            required property var modelData
                            width: panelBody.width
                            AppText { text: modelData.label; color: Theme.stageMuted; font.pixelSize: Theme.small }
                            AppText { width: parent.width; text: modelData.value; color: Theme.stageText; wrapMode: Text.Wrap }
                        }
                    }
                }

            }
        }
    }
}
