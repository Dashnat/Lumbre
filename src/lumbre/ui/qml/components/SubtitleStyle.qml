import QtQuick
import "../theme"

// How text subtitles look, chosen over the video they are for.
Column {
    id: root
    readonly property var v: prefs.values
    spacing: 12

    AppText { text: "Estilo"; color: Theme.stageText; font.weight: Font.DemiBold }
    Rectangle { // a sample on a mixed background
        width: parent.width
        height: 74
        radius: 10
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#2b4a6f" }
            GradientStop { position: 1; color: "#b98a52" }
        }
        clip: true
        Rectangle {
            anchors.centerIn: sample
            width: sample.width + 12; height: sample.height + 4; radius: 4
            color: "black"; opacity: root.v.sub_background / 100
        }
        AppText {
            id: sample
            anchors.centerIn: parent
            text: "Hola, así se ve"
            color: root.v.sub_color
            font.family: root.v.sub_font || "sans-serif"
            font.pixelSize: Math.round(19 * Math.min(root.v.sub_scale, 1.8))
            style: root.v.sub_outline > 0 ? Text.Outline : Text.Normal
            styleColor: "black"
        }
    }
    component Setting: Column {
        property string label
        property string key
        property real from
        property real to
        property real step
        property real factor: 1   // what the number shows per stored unit
        property int decimals: 0
        property string suffix
        width: parent.width
        Item {
            width: parent.width; height: 26
            AppText { text: parent.parent.label; color: Theme.stageMuted; font.pixelSize: Theme.small
                      anchors.verticalCenter: parent.verticalCenter }
            ValueField {
                anchors.right: parent.right
                value: prefs.values[parent.parent.key] * parent.parent.factor
                from: parent.parent.from * parent.parent.factor; to: parent.parent.to * parent.parent.factor
                decimals: parent.parent.decimals; suffix: parent.parent.suffix
                Accessible.name: parent.parent.label
                onPicked: x => prefs.set(parent.parent.key, x / parent.parent.factor)
            }
        }
        AppSlider { width: parent.width; overMedia: true; from: parent.from; to: parent.to; stepSize: parent.step
                    value: prefs.values[parent.key]; Accessible.name: parent.label
                    onMoved: prefs.set(parent.key, value) }
    }
    Setting { label: "Tamaño"; key: "sub_scale"; from: 0.5; to: 2.5; step: 0.1; factor: 100; suffix: " %" }
    AppText { text: "Color"; color: Theme.stageMuted; font.pixelSize: Theme.small }
    Row {
        spacing: 10
        Repeater {
            model: [{c: "#FFFFFF", n: "Blanco"}, {c: "#FFE97A", n: "Amarillo"}, {c: "#9BE8FF", n: "Celeste"}, {c: "#B8F7A6", n: "Verde"}]
            delegate: Rectangle {
                required property var modelData
                width: 30; height: 30; radius: 15; color: modelData.c
                border.width: root.v.sub_color === modelData.c ? 4 : 1
                border.color: root.v.sub_color === modelData.c ? Theme.ember : "#66ffffff"
                activeFocusOnTab: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData.n
                Keys.onReturnPressed: prefs.set("sub_color", modelData.c)
                TapHandler { onTapped: prefs.set("sub_color", parent.modelData.c) }
            }
        }
    }
    AppText { text: "Tipografía"; color: Theme.stageMuted; font.pixelSize: Theme.small }
    FontPicker { width: parent.width; value: root.v.sub_font; onPicked: x => prefs.set("sub_font", x) }
    Setting { label: "Posición (100 = abajo)"; key: "sub_position"; from: 10; to: 100; step: 1 }
    Setting { label: "Fondo"; key: "sub_background"; from: 0; to: 100; step: 5; suffix: " %" }
    Setting { label: "Contorno"; key: "sub_outline"; from: 0; to: 6; step: 0.5; decimals: 1 }
}
