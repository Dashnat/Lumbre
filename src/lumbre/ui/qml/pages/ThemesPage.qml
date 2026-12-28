import QtQuick
import QtQuick.Controls.Basic
import "../components"
import "../components/ambients"
import "../components/ambients/Ambients.js" as Ambients
import "../components/themes"
import "../components/themes/Themes.js" as Themes
import "../theme"

// Choose how the app looks: a theme for the whole of it, and one for the song screen.
Flickable {
    id: page
    signal dress(var look)
    readonly property string worn: prefs.values.ambient
    readonly property string chosen: prefs.values.music_look
    readonly property bool hasSong: player.state.active && player.state.kind === "audio"
    // what the previews show: the song you have loaded, or one made up
    readonly property var sample: ({
        title: hasSong ? player.state.title : "Tu canción", artist: hasSong ? player.state.artist : "Artista",
        cover: hasSong ? player.state.cover : "", position: 64, duration: 214, paused: false, speed: 1,
        shuffle: false, repeat: "off", hasNext: true, favorite: true, count: 8, index: 0, volume: 80, muted: false})

    contentWidth: width
    contentHeight: column.height + 60
    clip: true
    ScrollBar.vertical: ScrollBar {}

    // a preview you can choose; `art` is the picture and the name goes under it
    component Choice: AbstractButton {
        id: card
        property bool on: false
        property string name
        property string hint
        default property alias art: holder.data
        property real artHeight: 100
        padding: 0
        height: artHeight + 72
        hoverEnabled: true
        focusPolicy: Qt.TabFocus
        Accessible.role: Accessible.RadioButton
        Accessible.name: "Tema " + name
        Accessible.checked: on
        Keys.onReturnPressed: clicked()
        HoverHandler { cursorShape: Qt.PointingHandCursor }
        background: Rectangle {
            radius: Theme.radiusPanel
            color: card.hovered ? Theme.raised : Theme.surface
            border.width: card.on || card.visualFocus ? 3 : 1
            border.color: card.on || card.visualFocus ? Theme.accent : Theme.line
        }
        contentItem: Item {
            Item { id: holder; x: 8; y: 8; width: parent.width - 16; height: card.artHeight; clip: true
                   enabled: false } // a picture: the card takes the click
            Column {
                x: 14
                y: card.artHeight + 16
                width: parent.width - 28
                spacing: 2
                Row {
                    spacing: 6
                    Icon { visible: card.on; name: "check"; size: 16; color: Theme.accent
                           anchors.verticalCenter: parent.verticalCenter }
                    AppText { text: card.name; font.weight: Font.DemiBold }
                }
                AppText { width: parent.width; height: 34; wrapMode: Text.Wrap; maximumLineCount: 2; color: Theme.muted
                          font.pixelSize: Theme.small; text: card.hint }
            }
        }
    }

    Column {
        id: column
        x: 28
        y: 8
        width: page.width - 56
        spacing: 14

        Heading { text: "Temas"; font.pixelSize: Theme.title }
        Heading { text: "Para toda la app" }
        AppText { width: parent.width; wrapMode: Text.Wrap; color: Theme.muted
                  text: "Cambia los colores y pone un fondo con movimiento. Toca uno para ponértelo; pasa el ratón para verlo moverse." }
        Flow {
            id: rooms
            width: parent.width
            spacing: 16
            readonly property int columns: Math.max(2, Math.floor((width + spacing) / 326))
            readonly property real cell: Math.floor((width - spacing * (columns - 1)) / columns)
            Repeater {
                model: Ambients.list
                delegate: Choice {
                    id: room
                    required property var modelData
                    width: rooms.cell
                    artHeight: Math.round((width - 16) * 0.56)
                    name: modelData.name
                    hint: modelData.hint
                    on: page.worn === modelData.id
                    onClicked: page.dress(modelData)
                    AmbientSketch { anchors.fill: parent; look: room.modelData; live: room.hovered }
                }
            }
        }

        Item { width: 1; height: 8 }
        Heading { text: "Pantalla de las canciones" }
        AppText { width: parent.width; wrapMode: Text.Wrap; color: Theme.muted
                  text: "Cómo se ve cuando suena tu música, con todos sus botones. Los vídeos no cambian." }
        AppButton { visible: page.hasSong; text: "Verlo con mi canción"; iconName: "play"; variant: "primary"
                    onClicked: app.showPlayer() }
        Flow {
            id: shelf
            width: parent.width
            spacing: 16
            readonly property int columns: Math.max(2, Math.floor((width + spacing) / 236))
            readonly property real cell: Math.floor((width - spacing * (columns - 1)) / columns)
            Repeater {
                model: Themes.list
                delegate: Choice {
                    id: card
                    required property var modelData
                    width: shelf.cell
                    artHeight: Math.round((width - 16) * 1.6)
                    name: modelData.name
                    hint: modelData.hint
                    on: page.chosen === modelData.id
                    onClicked: prefs.set("music_look", modelData.id)
                    Loader {
                        width: 450; height: 720
                        scale: parent.width / width
                        transformOrigin: Item.TopLeft
                        sourceComponent: card.modelData.id === "classic" ? classicSketch
                                       : card.modelData.id === "phone" ? phoneSketch : themeSketch
                    }
                    Component { id: themeSketch
                                ThemedSong { look: card.modelData.id; s: page.sample; live: false; topRoom: 0 } }
                    Component { id: phoneSketch
                                PhoneSketch { s: page.sample } }
                    Component { id: classicSketch
                                ClassicSketch { s: page.sample } }
                }
            }
        }
    }
}