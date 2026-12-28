import QtQuick
import "../theme"

Column {
    id: root
    property string iconName
    property string title
    property string body
    default property alias actions: buttons.data
    spacing: 12
    width: Math.min(420, parent ? parent.width - 48 : 420)

    Icon { name: root.iconName; size: 44; color: Theme.muted; anchors.horizontalCenter: parent.horizontalCenter }
    Heading { text: root.title; width: parent.width; horizontalAlignment: Text.AlignHCenter
              wrapMode: Text.Wrap; font.pixelSize: 22 }
    AppText { text: root.body; visible: text !== ""; width: parent.width; color: Theme.muted
            horizontalAlignment: Text.AlignHCenter; wrapMode: Text.Wrap; lineHeight: 1.3 }
    Row { id: buttons; spacing: 10; anchors.horizontalCenter: parent.horizontalCenter }
}
