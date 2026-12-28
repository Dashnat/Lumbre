import QtQuick
import "../theme"

Image {
    property string name
    property color color: Theme.text
    property int size: 20
    width: size
    height: size
    sourceSize: Qt.size(Math.ceil(size * 2 * Theme.uiScale), Math.ceil(size * 2 * Theme.uiScale))
    source: name ? "image://icon/" + name + "/" + String(color).slice(1) : ""
}
