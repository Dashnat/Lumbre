import QtQuick
import QtQuick.Controls.Basic
import "../theme"

ToolTip {
    id: tip
    delay: 500
    padding: 8
    scale: Theme.uiScale
    contentItem: AppText { text: tip.text; color: Theme.stageText; font.pixelSize: Theme.small }
    background: Rectangle { color: "#f0222b3a"; radius: 7; border.color: "#33ffffff" }
}
