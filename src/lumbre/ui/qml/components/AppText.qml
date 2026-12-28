import QtQuick
import "../theme"

Text {
    color: Theme.text
    font.family: Theme.ui
    font.pixelSize: Theme.body
    elide: Text.ElideRight
    textFormat: Text.PlainText // file names are data, never markup
}
