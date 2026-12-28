import QtQuick
import "../theme"

// Everything about the slideshow, asked where it starts.
Modal {
    id: box
    property bool running: false
    signal start()
    title: "Presentación"
    readonly property var v: prefs.values

    component Line: Item {
        property string label
        default property alias control: holder.data
        width: parent.width
        height: Math.max(36, holder.height)
        AppText { anchors.verticalCenter: parent.verticalCenter; text: parent.label }
        Item { id: holder; anchors { right: parent.right; verticalCenter: parent.verticalCenter }
               width: childrenRect.width; height: childrenRect.height }
    }

    Line {
        label: "Cambiar de foto cada"
        Row {
            spacing: 6
            Segmented { options: [3, 4, 5, 10].map(s => ({label: s + " s", value: s}))
                        value: box.v.slideshow_interval; onPicked: x => prefs.set("slideshow_interval", x) }
            ValueField { overMedia: false; from: 1; to: 3600; suffix: " s"; value: box.v.slideshow_interval
                         height: 36; width: 72; Accessible.name: "Segundos por foto"
                         onPicked: x => prefs.set("slideshow_interval", Math.round(x)) }
        }
    }
    Line { label: "Orden aleatorio"
           AppSwitch { checked: box.v.slideshow_shuffle; Accessible.name: "Orden aleatorio"
                       onToggled: prefs.set("slideshow_shuffle", checked) } }
    Line { label: "Volver a empezar al terminar"
           AppSwitch { checked: box.v.slideshow_loop; Accessible.name: "Volver a empezar al terminar"
                       onToggled: prefs.set("slideshow_loop", checked) } }
    Line { label: "Las fotos"
           Segmented { options: [{label: "Enteras", value: false}, {label: "Llenan la pantalla", value: true}]
                       value: box.v.slideshow_fill; onPicked: x => prefs.set("slideshow_fill", x) } }
    Line { label: "Transición"
           Segmented { options: [{label: "Fundido", value: "fade"}, {label: "Ninguna", value: "none"}]
                       value: box.v.slideshow_transition; onPicked: x => prefs.set("slideshow_transition", x) } }
    Line { label: "A pantalla completa"
           AppSwitch { checked: box.v.slideshow_fullscreen; Accessible.name: "A pantalla completa"
                       onToggled: prefs.set("slideshow_fullscreen", checked) } }
    Row {
        anchors.right: parent.right
        spacing: 10
        AppButton { text: "Cancelar"; onClicked: box.close() }
        AppButton { text: box.running ? "Seguir" : "Empezar"; iconName: "play"; variant: "primary"
                    onClicked: { box.close(); box.start() } }
    }
}
