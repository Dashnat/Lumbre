import QtQuick
import QtQuick.Controls.Basic
import "../components"
import "../theme"

// One picture at a time, with zoom, information and non-destructive editing.
Rectangle {
    id: page
    property var dialogs
    property var menu
    property var listPicker
    property bool fullscreen: false
    property bool ownFullscreen: false // the slideshow switched it on, so it switches it off
    readonly property bool asking: slideshowBox.visible
    signal toggleFullscreen()
    color: Theme.stage

    readonly property var s: viewer.state
    readonly property var e: viewer.edit
    property bool infoOpen: false
    property bool cropping: false
    property string fitMode: "fit" // fit | fill | free
    property real freeScale: 1
    property real panX: 0
    property real panY: 0
    property int turn: 0         // view-only rotation
    property real tilt: 0
    property bool mirrorH: false
    property bool mirrorV: false
    property bool chrome: true
    readonly property bool showChrome: !s.slideshow || chrome

    readonly property real imgW: Math.max(1, s.imageWidth)
    readonly property real imgH: Math.max(1, s.imageHeight)
    readonly property real angle: turn * 90 + tilt
    readonly property real boundW: Math.abs(imgW * Math.cos(angle * Math.PI / 180)) + Math.abs(imgH * Math.sin(angle * Math.PI / 180))
    readonly property real boundH: Math.abs(imgW * Math.sin(angle * Math.PI / 180)) + Math.abs(imgH * Math.cos(angle * Math.PI / 180))
    readonly property real fitScale: Math.min(stage.width / boundW, stage.height / boundH)
    readonly property real fillScale: Math.max(stage.width / boundW, stage.height / boundH)
    readonly property real scaleNow: fitMode === "fit" ? fitScale : fitMode === "fill" ? fillScale : freeScale

    function resetView() { fitMode = s.slideshow && prefs.values.slideshow_fill ? "fill" : "fit"; panX = 0; panY = 0; turn = 0; tilt = 0; mirrorH = false; mirrorV = false; cropping = false }
    function clampPan() {
        const mx = Math.max(0, (boundW * scaleNow - stage.width) / 2)
        const my = Math.max(0, (boundH * scaleNow - stage.height) / 2)
        panX = Math.max(-mx, Math.min(mx, panX))
        panY = Math.max(-my, Math.min(my, panY))
    }
    function zoomAt(factor, x, y) {
        const old = scaleNow
        const next = Math.max(Math.min(fitScale, 1) * 0.25, Math.min(16, old * factor))
        const cx = x - stage.width / 2
        const cy = y - stage.height / 2
        panX = cx - (cx - panX) * next / old
        panY = cy - (cy - panY) * next / old
        freeScale = next
        fitMode = "free"
        clampPan()
    }
    function zoomBy(factor) { zoomAt(factor, stage.width / 2, stage.height / 2) }
    function fit() { fitMode = "fit"; panX = 0; panY = 0 }
    function actualSize() { freeScale = 1 / Screen.devicePixelRatio; fitMode = "free"; panX = 0; panY = 0 }
    function rotateView() { turn = (turn + 1) % 4; panX = 0; panY = 0 }
    function startSlideshow() {
        infoOpen = false
        if (prefs.values.slideshow_fullscreen && !fullscreen) { ownFullscreen = true; toggleFullscreen() }
        viewer.setSlideshow(true)
        fitMode = prefs.values.slideshow_fill ? "fill" : "fit"
        panX = 0; panY = 0
        chrome = true
        hideTimer.restart()
    }

    Connections {
        target: viewer.state
        function onValueChanged(key) {
            if (key === "path") page.resetView()
            if (key === "editing") { page.resetView() }
            if (key === "source" && page.s.slideshow && prefs.values.slideshow_transition === "fade") appear.restart()
            if (key === "slideshow" && !page.s.slideshow) {
                page.chrome = true
                if (page.fitMode === "fill") page.fit()
                if (page.ownFullscreen && page.fullscreen) page.toggleFullscreen()
                page.ownFullscreen = false
            }
        }
    }
    Timer { id: hideTimer; interval: 2000; running: page.s.slideshow; onTriggered: page.chrome = false }
    NumberAnimation { id: appear; target: holder; property: "opacity"; from: 0; to: 1; duration: 420 }
    SlideshowDialog { id: slideshowBox; onStart: page.startSlideshow() }

    // ----- picture -------------------------------------------------------------------
    Item {
        id: stage
        anchors {
            left: parent.left; top: bar.bottom; bottom: tools.top
            right: parent.right; rightMargin: side.visible ? side.width : 0
        }
        clip: true

        Item {
            id: holder
            width: page.imgW * page.scaleNow
            height: page.imgH * page.scaleNow
            x: (stage.width - width) / 2 + page.panX
            y: (stage.height - height) / 2 + page.panY
            rotation: page.angle
            transform: Scale { origin.x: holder.width / 2; origin.y: holder.height / 2
                               xScale: page.mirrorH ? -1 : 1; yScale: page.mirrorV ? -1 : 1 }
            Image {
                anchors.fill: parent
                visible: !page.s.animated
                source: page.s.animated ? "" : page.s.source
                cache: false
                mipmap: true
                smooth: page.scaleNow < 3
                Accessible.role: Accessible.Graphic
                Accessible.name: page.s.name
            }
            AnimatedImage {
                anchors.fill: parent
                visible: page.s.animated
                source: page.s.animated ? page.s.source : ""
                playing: visible
                mipmap: true
            }
        }

        MouseArea {
            anchors.fill: parent
            enabled: !page.cropping
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            hoverEnabled: true
            property real lastX
            property real lastY
            cursorShape: !page.showChrome ? Qt.BlankCursor : pressed ? Qt.ClosedHandCursor
                         : page.fitMode === "free" ? Qt.OpenHandCursor : Qt.ArrowCursor
            onPressed: m => {
                lastX = m.x; lastY = m.y
                if (m.button === Qt.RightButton) page.menu.openPaths([page.s.path], "image")
            }
            onPositionChanged: m => {
                page.chrome = true
                if (page.s.slideshow) hideTimer.restart()
                if (pressed) { page.panX += m.x - lastX; page.panY += m.y - lastY; lastX = m.x; lastY = m.y; page.clampPan() }
            }
            onDoubleClicked: m => page.fitMode === "fit" ? page.zoomAt(1 / Screen.devicePixelRatio / page.scaleNow, m.x, m.y) : page.fit()
            onWheel: w => page.zoomAt(Math.pow(1.0015, w.angleDelta.y), w.x, w.y)
        }
        PinchHandler {
            target: null
            enabled: !page.cropping
            property real start: 1
            onActiveChanged: if (active) start = page.scaleNow
            onActiveScaleChanged: if (active) page.zoomAt(start * activeScale / page.scaleNow, centroid.position.x, centroid.position.y)
        }
        DragHandler { // swipe to change picture when it fits the screen
            acceptedDevices: PointerDevice.TouchScreen
            enabled: page.fitMode === "fit" && !page.cropping
            target: null
            property real travel: 0
            onTranslationChanged: if (active) travel = translation.x
            onActiveChanged: if (!active) { if (travel > 80) viewer.previous(); else if (travel < -80) viewer.next(); travel = 0 }
        }

        // crop selection over the picture
        Item {
            id: crop
            visible: page.cropping
            x: (stage.width - page.imgW * page.scaleNow) / 2
            y: (stage.height - page.imgH * page.scaleNow) / 2
            width: page.imgW * page.scaleNow
            height: page.imgH * page.scaleNow
            property real sx: 0.1
            property real sy: 0.1
            property real ex: 0.9
            property real ey: 0.9
            onVisibleChanged: if (visible) { sx = 0.1; sy = 0.1; ex = 0.9; ey = 0.9 }
            Rectangle { width: parent.width; height: crop.sy * parent.height; color: "#99000000" }
            Rectangle { y: crop.ey * parent.height; width: parent.width; height: parent.height - y; color: "#99000000" }
            Rectangle { y: crop.sy * parent.height; width: crop.sx * parent.width; height: (crop.ey - crop.sy) * parent.height; color: "#99000000" }
            Rectangle { x: crop.ex * parent.width; y: crop.sy * parent.height; width: parent.width - x; height: (crop.ey - crop.sy) * parent.height; color: "#99000000" }
            Rectangle { x: crop.sx * parent.width; y: crop.sy * parent.height; width: (crop.ex - crop.sx) * parent.width
                        height: (crop.ey - crop.sy) * parent.height; color: "transparent"; border.color: "white"; border.width: 1 }
            MouseArea { // draw a new rectangle
                anchors.fill: parent
                cursorShape: Qt.CrossCursor
                property real ax
                property real ay
                onPressed: m => { ax = Math.max(0, Math.min(1, m.x / width)); ay = Math.max(0, Math.min(1, m.y / height)) }
                onPositionChanged: m => {
                    const bx = Math.max(0, Math.min(1, m.x / width))
                    const by = Math.max(0, Math.min(1, m.y / height))
                    crop.sx = Math.min(ax, bx); crop.ex = Math.max(ax, bx)
                    crop.sy = Math.min(ay, by); crop.ey = Math.max(ay, by)
                }
            }
            Repeater {
                model: [[0, 0], [1, 0], [0, 1], [1, 1]]
                delegate: Rectangle {
                    required property var modelData
                    width: 16; height: 16; radius: 8; color: Theme.ember
                    x: (modelData[0] ? crop.ex : crop.sx) * crop.width - 8
                    y: (modelData[1] ? crop.ey : crop.sy) * crop.height - 8
                    MouseArea {
                        anchors.fill: parent
                        anchors.margins: -8
                        cursorShape: Qt.SizeAllCursor
                        onPositionChanged: m => {
                            const p = mapToItem(crop, m.x, m.y)
                            const px = Math.max(0, Math.min(1, p.x / crop.width))
                            const py = Math.max(0, Math.min(1, p.y / crop.height))
                            if (parent.modelData[0]) crop.ex = Math.max(px, crop.sx + 0.03); else crop.sx = Math.min(px, crop.ex - 0.03)
                            if (parent.modelData[1]) crop.ey = Math.max(py, crop.sy + 0.03); else crop.sy = Math.min(py, crop.ey - 0.03)
                        }
                    }
                }
            }
        }

        BusyIndicator { anchors.centerIn: parent; running: page.s.loading; visible: running; palette.dark: Theme.ember }
        EmptyState {
            visible: page.s.error !== ""
            anchors.centerIn: parent
            iconName: "circle-alert"
            title: ""
            body: page.s.error
        }
        IconButton {
            visible: page.showChrome && page.s.count > 1 && !page.s.editing
            anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter }
            iconName: "chevron-left"; iconSize: 28; implicitWidth: 46; implicitHeight: 46
            tip: "Foto anterior"; overMedia: true; onClicked: viewer.previous()
        }
        IconButton {
            visible: page.showChrome && page.s.count > 1 && !page.s.editing
            anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
            iconName: "chevron-right"; iconSize: 28; implicitWidth: 46; implicitHeight: 46
            tip: "Foto siguiente"; overMedia: true; onClicked: viewer.next()
        }
    }

    // ----- top bar ----------------------------------------------------------------------
    Item {
        id: bar
        width: parent.width
        height: page.s.slideshow && !page.chrome ? 0 : 60
        clip: true
        Row {
            id: barLeft
            x: 12
            anchors.verticalCenter: parent.verticalCenter
            spacing: 10
            IconButton { iconName: "arrow-left"; tip: "Volver (Esc)"; overMedia: true; onClicked: app.back() }
            Heading { text: page.s.name; color: Theme.stageText; anchors.verticalCenter: parent.verticalCenter
                      width: Math.min(implicitWidth, Math.max(60, bar.width - barRight.width - 170)); elide: Text.ElideMiddle }
            AppText { text: (page.s.index + 1) + " de " + page.s.count; color: Theme.stageMuted; anchors.verticalCenter: parent.verticalCenter }
        }
        Row {
            id: barRight
            anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
            spacing: 4
            IconButton { iconName: page.s.favorite ? "heart-filled" : "heart"; overMedia: true; active: page.s.favorite
                         tip: page.s.favorite ? "Quitar de favoritos" : "Añadir a favoritos"; onClicked: viewer.toggleFavorite() }
            IconButton { iconName: "list-plus"; overMedia: true; tip: "Añadir a una lista"
                         onClicked: page.listPicker.openFor([page.s.path]) }
            IconButton { iconName: "info"; overMedia: true; active: page.infoOpen; tip: "Información"
                         onClicked: { page.infoOpen = !page.infoOpen; if (page.infoOpen) viewer.setEditing(false) } }
            IconButton { iconName: "sliders-horizontal"; overMedia: true; active: page.s.editing; tip: "Editar"
                         enabled: !page.s.animated && page.s.error === "" && !page.s.loading
                         onClicked: { page.infoOpen = false; viewer.setEditing(!page.s.editing) } }
            IconButton { iconName: page.s.slideshow ? "pause" : "presentation"; overMedia: true; active: page.s.slideshow
                         enabled: page.s.count > 1; tip: page.s.slideshow ? "Detener presentación" : "Presentación"
                         onClicked: page.s.slideshow ? viewer.setSlideshow(false) : slideshowBox.open() }
            IconButton { iconName: "maximize"; overMedia: true; tip: "Pantalla completa"; onClicked: page.toggleFullscreen() }
            IconButton { iconName: "ellipsis"; overMedia: true; tip: "Más acciones"; onClicked: page.menu.openPaths([page.s.path], "image") }
        }
    }

    // ----- view tools -------------------------------------------------------------------
    Item {
        id: tools
        anchors { bottom: parent.bottom; left: parent.left; right: parent.right; rightMargin: side.visible ? side.width : 0 }
        height: page.s.slideshow && !page.chrome ? 0 : 58
        clip: true
        Row {
            anchors.centerIn: parent
            spacing: 4
            IconButton { iconName: "zoom-out"; overMedia: true; tip: "Alejar"; onClicked: page.zoomBy(0.8) }
            ValueField { width: 62; anchors.verticalCenter: parent.verticalCenter
                         value: Math.round(page.scaleNow * Screen.devicePixelRatio * 100); from: 1; to: 3200; suffix: " %"
                         Accessible.name: "Zoom en por ciento"
                         onPicked: x => page.zoomBy(x / 100 / Screen.devicePixelRatio / page.scaleNow) }
            IconButton { iconName: "zoom-in"; overMedia: true; tip: "Acercar"; onClicked: page.zoomBy(1.25) }
            AppButton { text: "Ajustar"; overMedia: true; variant: page.fitMode === "fit" ? "secondary" : "quiet"; onClicked: page.fit() }
            AppButton { text: "Llenar"; overMedia: true; variant: page.fitMode === "fill" ? "secondary" : "quiet"
                        onClicked: { page.fitMode = "fill"; page.panX = 0; page.panY = 0 } }
            AppButton { text: "1:1"; Accessible.name: "Tamaño original"; overMedia: true; variant: "quiet"; onClicked: page.actualSize() }
            IconButton { visible: !page.s.editing; iconName: "rotate-cw"; overMedia: true; tip: "Girar la vista 90°"; onClicked: page.rotateView() }
            IconButton { visible: !page.s.editing; iconName: "flip-vertical-2"; overMedia: true; tip: "Voltear en horizontal"; active: page.mirrorH; onClicked: page.mirrorH = !page.mirrorH }
            IconButton { visible: !page.s.editing; iconName: "flip-horizontal-2"; overMedia: true; tip: "Voltear en vertical"; active: page.mirrorV; onClicked: page.mirrorV = !page.mirrorV }
            AppSlider { visible: !page.s.editing && tools.width > 720; width: 120; anchors.verticalCenter: parent.verticalCenter; overMedia: true; centered: true
                        from: -45; to: 45; value: page.tilt; Accessible.name: "Rotación libre de la vista"; onMoved: page.tilt = value }
            ValueField { visible: !page.s.editing && tools.width > 720; width: 46; anchors.verticalCenter: parent.verticalCenter
                         value: page.tilt; from: -45; to: 45; suffix: "°"
                         Accessible.name: "Giro de la vista en grados"; onPicked: x => page.tilt = x }
        }
    }

    // ----- side panels ----------------------------------------------------------------------
    Rectangle {
        id: side
        visible: page.infoOpen || page.s.editing
        anchors { right: parent.right; top: bar.bottom; bottom: parent.bottom }
        width: Math.min(320, parent.width * 0.42)
        color: "#111824"

        Flickable {
            anchors { fill: parent; bottomMargin: page.s.editing ? saveBar.height + 24 : 0 }
            contentHeight: (page.s.editing ? editor.height : info.height) + 40
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: AppScrollBar {}

            Column {
                id: info
                visible: !page.s.editing
                x: 20; y: 12
                width: parent.width - 40
                spacing: 12
                Heading { text: "Información"; color: Theme.stageText }
                Repeater {
                    model: viewer.info
                    delegate: Column {
                        required property var modelData
                        width: info.width
                        AppText { text: modelData.label; color: Theme.stageMuted; font.pixelSize: Theme.small }
                        AppText { width: parent.width; text: modelData.value; color: Theme.stageText; wrapMode: Text.WrapAnywhere }
                    }
                }
            }

            Column {
                id: editor
                visible: page.s.editing
                x: 20; y: 12
                width: parent.width - 40
                spacing: 12
                Item {
                    width: parent.width
                    height: 38
                    Heading { text: "Editar"; color: Theme.stageText; anchors.verticalCenter: parent.verticalCenter }
                    Row {
                        anchors.right: parent.right
                        IconButton { iconName: "undo-2"; tip: "Deshacer (Ctrl+Z)"; overMedia: true; enabled: page.s.canUndo; onClicked: viewer.undo() }
                        IconButton { iconName: "redo-2"; tip: "Rehacer (Ctrl+Mayús+Z)"; overMedia: true; enabled: page.s.canRedo; onClicked: viewer.redo() }
                    }
                }
                Flow {
                    width: parent.width
                    spacing: 6
                    AppButton { text: page.cropping ? "Aplicar recorte" : "Recortar"; iconName: "crop"; overMedia: true
                                variant: page.cropping ? "primary" : "secondary"
                                onClicked: {
                                    if (page.cropping) { viewer.setCrop(crop.sx, crop.sy, crop.ex - crop.sx, crop.ey - crop.sy); page.cropping = false }
                                    else { page.fit(); page.cropping = true }
                                } }
                    AppButton { visible: page.cropping; text: "Cancelar"; overMedia: true; onClicked: page.cropping = false }
                    AppButton { text: "Girar"; iconName: "rotate-cw"; overMedia: true; onClicked: { page.cropping = false; viewer.rotate(1) } }
                    AppButton { text: "Voltear horizontal"; iconName: "flip-vertical-2"; overMedia: true; onClicked: { page.cropping = false; viewer.flip("h") } }
                    AppButton { text: "Voltear vertical"; iconName: "flip-horizontal-2"; overMedia: true; onClicked: { page.cropping = false; viewer.flip("v") } }
                }
                Repeater {
                    model: [{k: "exposure", n: "Exposición", lo: -1}, {k: "brightness", n: "Brillo", lo: -1},
                            {k: "contrast", n: "Contraste", lo: -1}, {k: "highlights", n: "Iluminaciones", lo: -1},
                            {k: "shadows", n: "Sombras", lo: -1}, {k: "saturation", n: "Saturación", lo: -1},
                            {k: "temperature", n: "Temperatura", lo: -1}, {k: "sharpness", n: "Nitidez", lo: 0},
                            {k: "angle", n: "Enderezar", lo: -45}]
                    delegate: Column {
                        id: adjust
                        required property var modelData
                        readonly property real current: page.e[modelData.k]
                        width: editor.width
                        readonly property bool degrees: modelData.k === "angle"
                        Item {
                            width: parent.width; height: 28
                            AppText { color: Theme.stageMuted; font.pixelSize: Theme.small; text: adjust.modelData.n
                                      anchors.verticalCenter: parent.verticalCenter }
                            ValueField {
                                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                                value: adjust.degrees ? adjust.current : Math.round(adjust.current * 100)
                                from: adjust.degrees ? -45 : adjust.modelData.lo * 100
                                to: adjust.degrees ? 45 : 100
                                decimals: adjust.degrees ? 1 : 0
                                suffix: adjust.degrees ? "°" : ""
                                Accessible.name: adjust.modelData.n
                                onPicked: x => viewer.commit(adjust.modelData.k, adjust.degrees ? x : x / 100)
                            }
                        }
                        AppSlider {
                            id: slider
                            width: parent.width
                            overMedia: true
                            centered: adjust.modelData.lo < 0
                            from: adjust.modelData.lo
                            to: adjust.modelData.k === "angle" ? 45 : 1
                            Accessible.name: adjust.modelData.n
                            Binding on value { value: adjust.current; when: !slider.pressed; restoreMode: Binding.RestoreNone }
                            onMoved: pressed ? viewer.preview(adjust.modelData.k, value) : viewer.commit(adjust.modelData.k, value)
                            onPressedChanged: if (!pressed) viewer.commit(adjust.modelData.k, value)
                        }
                    }
                }
                AppText { text: "Filtros"; color: Theme.stageText; font.weight: Font.DemiBold }
                Flow {
                    width: parent.width
                    spacing: 6
                    Repeater {
                        model: viewer.filters
                        delegate: AppButton {
                            required property var modelData
                            text: ({none: "Ninguno", sepia: "Sepia", vivid: "Vivo", fade: "Suave", noir: "Noir"})[modelData]
                            overMedia: true
                            implicitHeight: 30
                            variant: page.e.filter === modelData ? "primary" : "secondary"
                            onClicked: viewer.commit("filter", modelData)
                        }
                    }
                    AppButton { text: "Escala de grises"; overMedia: true; implicitHeight: 30
                                variant: page.e.grayscale ? "primary" : "secondary"
                                onClicked: viewer.commit("grayscale", !page.e.grayscale) }
                }
            }
        }

        Column {
            id: saveBar
            visible: page.s.editing
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 20; bottomMargin: 12 }
            spacing: 8
            AppButton { width: parent.width; text: "Guardar copia"; iconName: "save"; variant: "primary"
                        enabled: page.s.dirty; onClicked: viewer.saveCopy("") }
            Row {
                width: parent.width
                spacing: 8
                AppButton { width: (parent.width - 8) / 2; text: "Guardar como…"; overMedia: true; enabled: page.s.dirty
                            onClicked: page.dialogs.pickSave(["JPG (*.jpg)", "PNG (*.png)", "WebP (*.webp)", "TIFF (*.tif)"],
                                                             viewer.suggestedCopyUrl(), url => viewer.saveCopy(url)) }
                AppButton { width: (parent.width - 8) / 2; text: "Descartar"; overMedia: true; enabled: page.s.dirty
                            onClicked: viewer.resetEdits() }
            }
            AppText { width: parent.width; wrapMode: Text.Wrap; color: Theme.stageMuted; font.pixelSize: Theme.small
                    text: "El original nunca se modifica." }
        }
    }

    Shortcut { sequences: [StandardKey.Undo]; enabled: page.s.editing; onActivated: viewer.undo() }
    Shortcut { sequences: [StandardKey.Redo]; enabled: page.s.editing; onActivated: viewer.redo() }
}
