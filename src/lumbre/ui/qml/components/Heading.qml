import QtQuick
import "../theme"

Text {
    color: Theme.text
    font.family: Theme.display
    font.pixelSize: Theme.heading
    font.weight: Font.DemiBold
    elide: Text.ElideRight
    textFormat: Text.PlainText
    Accessible.role: Accessible.Heading
}
