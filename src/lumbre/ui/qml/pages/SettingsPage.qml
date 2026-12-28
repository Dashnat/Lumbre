import QtQuick
import QtQuick.Controls.Basic
import "../components"
import "../components/Arrange.js" as Arrange
import "../components/Sections.js" as Sections
import "../theme"

Flickable {
    id: page
    property var dialogs
    property string capturing: ""
    property string shortcutError: ""
    readonly property var v: prefs.values
    // Languages by name; the value is what the player looks for inside the file.
    readonly property var languages: [
        {label: "Sin preferencia", value: ""}, {label: "Español", value: "spa,es"}, {label: "Inglés", value: "eng,en"},
        {label: "Portugués", value: "por,pt"}, {label: "Francés", value: "fre,fra,fr"}, {label: "Alemán", value: "ger,deu,de"},
        {label: "Italiano", value: "ita,it"}, {label: "Japonés", value: "jpn,ja"}, {label: "Coreano", value: "kor,ko"},
        {label: "Chino", value: "chi,zho,zh"}, {label: "Ruso", value: "rus,ru"}, {label: "Árabe", value: "ara,ar"},
        {label: "Hindi", value: "hin,hi"}]
    function languageChoices(current) {
        return languages.some(l => l.value === current) ? languages
               : languages.concat([{label: "Otro (" + current + ")", value: current}])
    }
    contentWidth: width
    contentHeight: column.height + 60
    clip: true
    ScrollBar.vertical: AppScrollBar {}

    component EqualizerChoice: AppCombo {
        property string kind
        readonly property string current: String(page.v["eq_" + kind])
        readonly property string preset: player.eqPresets.find(n => String(player.eqValues[n]) === current) || ""
        width: 220
        model: (preset === "" ? [{label: "Personalizado", value: ""}] : [])
               .concat(player.eqPresets.map(n => ({label: n, value: n})))
        value: preset
        onPicked: x => player.setSharedEqualizer(kind, x)
    }
    function keyName(keys) { // as printed on a Spanish keyboard
        const names = {Space: "Espacio", Right: "→", Left: "←", Up: "↑", Down: "↓", Backspace: "Retroceso",
                       Return: "Intro", Del: "Supr", Ins: "Insert", PgUp: "Re Pág", PgDown: "Av Pág",
                       Home: "Inicio", End: "Fin", Shift: "Mayús"}
        return keys.split("+").map(k => names[k] || k).join("+") || "+"
    }
    component Section: Column {
        property string title
        width: parent.width
        spacing: 14
        Heading { text: title }
    }
    component Line: Item {
        property string label
        property string hint
        default property alias control: holder.data
        property bool ruled: false // a thin line under each entry of a long list
        width: parent.width
        height: Math.max(holder.height, texts.height) + (ruled ? 10 : 0)
        Rectangle { visible: parent.ruled; anchors.bottom: parent.bottom; anchors.bottomMargin: -7
                    width: parent.width; height: 1; color: Theme.line }
        Column {
            id: texts
            width: parent.width - holder.width - 20
            anchors.verticalCenter: parent.verticalCenter
            AppText { width: parent.width; text: parent.parent.label; wrapMode: Text.Wrap }
            AppText { width: parent.width; text: parent.parent.hint; visible: text !== ""; color: Theme.muted
                    font.pixelSize: Theme.small; wrapMode: Text.Wrap }
        }
        Item {
            id: holder
            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            width: childrenRect.width
            height: childrenRect.height
        }
    }

    Column {
        id: column
        x: 28
        y: 4
        width: Math.min(page.width - 56, 720)
        spacing: 40

        Heading { text: "Configuración"; font.pixelSize: Theme.title }

        Section {
            title: "Apariencia"
            Line { label: "Tema"; hint: "Claro, oscuro o el que tenga Windows."
                Segmented { options: [{label: "Sistema", value: "system"}, {label: "Oscuro", value: "dark"}, {label: "Claro", value: "light"}]
                            value: page.v.theme; onPicked: x => prefs.set("theme", x) } }
            Line { label: "Tamaño de la interfaz"
                AppCombo { model: [{label: "90 %", value: 0.9}, {label: "100 %", value: 1.0}, {label: "115 %", value: 1.15},
                                   {label: "130 %", value: 1.3}, {label: "150 %", value: 1.5}]
                           value: page.v.ui_scale; onPicked: x => prefs.set("ui_scale", x) } }
            AppText { text: "Estilo" }
            StylePicker { width: parent.width; value: page.v.style; onPicked: x => prefs.set("style", x) }
            Line { label: "Color"; hint: "El de los botones y lo que está elegido. El rojo se guarda para borrar."
                AccentPicker { value: page.v.accent; onPicked: x => prefs.set("accent", x) } }
            Line { label: "Pantalla de las canciones"; hint: "“Tipo celular” pone la carátula grande y los botones al centro. En “Temas” hay más, con vista previa."
                Segmented { options: [{label: "Clásica", value: "classic"}, {label: "Tipo celular", value: "phone"}]
                            value: page.v.music_look; onPicked: x => prefs.set("music_look", x) } }
            AppButton { text: "Ver todos los temas"; iconName: "disc-3"; onClicked: app.navigate("themes") }
            AppSwitch { text: "Animaciones"; checked: page.v.animations; onToggled: prefs.set("animations", checked) }
        }

        Section {
            title: "Qué se ve y en qué orden"
            AppText { width: parent.width; wrapMode: Text.Wrap; color: Theme.muted; font.pixelSize: Theme.small
                      text: "Apaga lo que no uses y ordénalo con las flechas. Ocultar no borra nada; los bloques sin archivos no aparecen aunque estén encendidos." }
            Item {
                width: parent.width
                height: two.height
                Grid {
                    id: two
                    width: parent.width
                    columns: width > 560 ? 2 : 1
                    columnSpacing: 36
                    rowSpacing: 20
                    readonly property real half: columns === 2 ? (width - columnSpacing) / 2 : width
                    Column {
                        width: two.half
                        spacing: 8
                        AppText { text: "Inicio"; font.weight: Font.DemiBold }
                        OrderList {
                            width: parent.width
                            entries: Arrange.sorted(Sections.home, page.v.home_order)
                            hidden: page.v.home_hidden
                            onReordered: ids => prefs.set("home_order", ids)
                            onToggled: ids => prefs.set("home_hidden", ids)
                        }
                    }
                    Column {
                        width: two.half
                        spacing: 8
                        AppText { text: "Menú de la izquierda"; font.weight: Font.DemiBold }
                        OrderList {
                            width: parent.width
                            entries: Arrange.sorted(Sections.nav, page.v.nav_order)
                            hidden: page.v.nav_hidden
                            onReordered: ids => prefs.set("nav_order", ids)
                            onToggled: ids => prefs.set("nav_hidden", ids)
                        }
                    }
                }
            }
            AppButton {
                text: "Volver al aspecto original"; iconName: "rotate-ccw"
                onClicked: page.dialogs.confirm("¿Volver al aspecto original?",
                    "Se restablecen los temas, el estilo, el color y lo que se ve y en qué orden. Tu biblioteca no se toca.",
                    "Restablecer aspecto", () => {
                        for (const key of ["theme", "style", "accent", "music_look", "ambient", "animations", "home_order",
                                           "home_hidden", "nav_order", "nav_hidden"])
                            prefs.reset(key)
                    })
            }
        }

        Section {
            title: "Reproducción"
            AppSwitch { text: "Continuar los vídeos donde los dejé"; checked: page.v.resume; onToggled: prefs.set("resume", checked) }
            AppSwitch { width: parent.width; text: "Seguir reproduciendo el vídeo al volver atrás"
                        checked: page.v.keep_playing_on_back; onToggled: prefs.set("keep_playing_on_back", checked) }
            Line { label: "Cuando termina un vídeo"
                AppCombo { width: 280
                           model: [{label: "Pasar al siguiente y reproducir", value: "play"},
                                   {label: "Pasar al siguiente en pausa", value: "next_paused"},
                                   {label: "No hacer nada", value: "stop"}]
                           value: page.v.end_action; onPicked: x => prefs.set("end_action", x) } }
            Line { label: "Salto con las flechas"
                AppCombo { model: [5, 10, 15, 30, 60].map(s => ({label: s + " segundos", value: s}))
                           value: page.v.seek_step; onPicked: x => prefs.set("seek_step", x) } }
            Line { label: "Decodificación por hardware"; hint: "“Automática” usa la tarjeta gráfica cuando es seguro hacerlo."
                AppCombo { model: [{label: "Automática", value: "auto-safe"}, {label: "Desactivada", value: "no"}]
                           value: page.v.hwdec; onPicked: x => prefs.set("hwdec", x) } }
            Line { label: "Escalado de vídeo"; hint: "Los métodos más finos exigen más a la gráfica."
                AppCombo { model: [{label: "Bilineal (rápido)", value: "bilinear"}, {label: "Spline36", value: "spline36"},
                                   {label: "EWA Lanczos (nítido)", value: "ewa_lanczossharp"}]
                           value: page.v.scaler; onPicked: x => prefs.set("scaler", x) } }
            Line { label: "Idioma de audio preferido"; hint: "Se elige solo cuando el archivo lo trae."
                AppCombo { width: 220; model: page.languageChoices(page.v.audio_language)
                           value: page.v.audio_language; onPicked: x => prefs.set("audio_language", x) } }
            Line { label: "Idioma de subtítulos preferido"
                AppCombo { width: 220; model: page.languageChoices(page.v.subtitle_language)
                           value: page.v.subtitle_language; onPicked: x => prefs.set("subtitle_language", x) } }
            AppText { width: parent.width; color: Theme.muted; font.pixelSize: Theme.small; wrapMode: Text.Wrap
                      text: "El estilo de los subtítulos se cambia dentro del vídeo (botón de subtítulos), y las opciones de la presentación de fotos al pulsar su botón." }
        }

        Section {
            title: "Audio"
            Line { label: "Canales"; hint: "El sonido multicanal depende de tu equipo."
                AppCombo { model: [{label: "Automático", value: "auto-safe"}, {label: "Estéreo", value: "stereo"}]
                           value: page.v.audio_channels; onPicked: x => prefs.set("audio_channels", x) } }
            Line { label: "Salida de audio"; hint: "La lista aparece después de abrir un vídeo."
                AppCombo { width: 260
                           model: [{label: "Predeterminada", value: "auto"}].concat(
                               player.state.audioDevices.filter(d => d.name !== "auto").map(d => ({label: d.label, value: d.name})))
                           value: page.v.audio_device; onPicked: x => prefs.set("audio_device", x) } }
            AppSwitch { text: "Normalizar el volumen en todos los archivos (iguala pasajes suaves y fuertes)"
                        checked: page.v.normalize_all; onToggled: prefs.set("normalize_all", checked) }
            AppSwitch { width: parent.width; text: "Usar el mismo ecualizador para toda la música"
                        checked: page.v.eq_shared_audio; onToggled: prefs.set("eq_shared_audio", checked) }
            Line { label: "Ecualizador de la música"; visible: page.v.eq_shared_audio
                EqualizerChoice { kind: "audio" } }
            AppSwitch { width: parent.width; text: "Usar el mismo ecualizador para todos los vídeos"
                        checked: page.v.eq_shared_video; onToggled: prefs.set("eq_shared_video", checked) }
            Line { label: "Ecualizador de los vídeos"; visible: page.v.eq_shared_video
                EqualizerChoice { kind: "video" } }
            AppText { width: parent.width; wrapMode: Text.Wrap; color: Theme.muted; font.pixelSize: Theme.small
                      text: "Apagado, cada archivo guarda su ecualizador. Si al encenderlo tienes abierto uno con ecualizador puesto, ese pasa a ser el de todos. La velocidad y la sincronía siempre se quedan en cada archivo." }
        }

        Section {
            title: "Biblioteca"
            Repeater {
                model: library.folders
                delegate: Line {
                    required property var modelData
                    ruled: true
                    label: modelData.path
                    hint: modelData.available ? modelData.count + " archivos" : "No disponible ahora mismo"
                    AppButton { text: "Quitar"; iconName: "x"; variant: "danger"
                        onClicked: {
                            const id = modelData.id
                            page.dialogs.confirm("¿Quitar la carpeta de la biblioteca?", modelData.path + "\n\nNo se borra ningún archivo del disco.",
                                                 "Quitar carpeta", () => library.removeFolder(id))
                        } }
                }
            }
            AppButton { text: "Añadir carpeta"; iconName: "folder-plus"; onClicked: page.dialogs.pickFolder(dir => library.addFolder(dir)) }
            AppSwitch { text: "Vigilar las carpetas y actualizar al haber cambios"; checked: page.v.watch_folders
                        onToggled: prefs.set("watch_folders", checked) }
            AppSwitch { text: "Preparar miniaturas en segundo plano"; checked: page.v.thumbnail_background
                        onToggled: prefs.set("thumbnail_background", checked) }
        }

        Section {
            title: "Actualizaciones"
            Line {
                label: "Tienes la versión " + updates.version
                hint: !updates.supported ? "Esta copia se ejecuta desde el código y no se actualiza sola."
                    : updates.status === "checking" ? "Buscando…"
                    : updates.status === "available" ? (updates.problem || "Hay una nueva: la versión " + updates.newVersion + ".")
                    : updates.status === "current" ? (updates.problem || "Estás al día.")
                    : updates.status === "error" ? updates.problem
                    : "Lumbre pregunta en internet cuál es la última versión. No envía nada tuyo."
                AppButton {
                    text: updates.status === "available" ? "Actualizar" : "Buscar ahora"
                    iconName: updates.status === "available" ? "download" : "refresh-cw"
                    enabled: updates.supported && updates.status !== "checking"
                    onClicked: updates.status === "available" ? updates.offer() : updates.check()
                }
            }
            AppSwitch { text: "Buscar actualizaciones al abrir Lumbre"; checked: page.v.check_updates
                        onToggled: prefs.set("check_updates", checked) }
        }

        Section {
            title: "Atajos de teclado"
            AppText { width: parent.width; wrapMode: Text.Wrap; color: page.shortcutError ? Theme.danger : Theme.muted
                    text: page.shortcutError || "Pulsa un atajo para cambiarlo y teclea la combinación nueva. Esc cancela." }
            Repeater {
                model: prefs.shortcutList
                delegate: Line {
                    required property var modelData
                    ruled: true
                    label: modelData.name
                    AppButton {
                        id: capture
                        implicitWidth: 150
                        text: page.capturing === modelData.action ? "Pulsa teclas…" : page.keyName(modelData.keys)
                        variant: page.capturing === modelData.action ? "primary" : "secondary"
                        onClicked: { page.capturing = modelData.action; page.shortcutError = ""; forceActiveFocus() }
                        onActiveFocusChanged: if (!activeFocus && page.capturing === modelData.action) page.capturing = ""
                        Keys.onShortcutOverride: event => event.accepted = page.capturing === modelData.action
                        Keys.onPressed: event => {
                            if (page.capturing !== modelData.action) return
                            event.accepted = true
                            if (event.key === Qt.Key_Escape) { page.capturing = ""; return }
                            const keys = prefs.keySequence(event.key, event.modifiers, event.text)
                            if (!keys) return
                            // a new shortcut rebuilds this list, destroying this button
                            const view = page
                            const action = modelData.action
                            view.capturing = ""
                            view.shortcutError = prefs.setShortcut(action, keys)
                        }
                    }
                }
            }
            AppButton { text: "Restablecer atajos"; iconName: "rotate-ccw"; onClicked: prefs.resetShortcuts() }
        }
    }
}
