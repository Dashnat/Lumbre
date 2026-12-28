import QtQuick
import QtQuick.Controls.Basic
import "../theme"

// Choose a typeface by looking at it: every name comes with a subtitle set in it.
AbstractButton {
    id: control
    property string value
    signal picked(string value)
    readonly property var families: [""].concat(Qt.fontFamilies())
    implicitHeight: 36
    focusPolicy: Qt.TabFocus
    hoverEnabled: true
    Accessible.name: "Tipografía de los subtítulos"
    onClicked: list.opened ? list.close() : list.open()
    background: Rectangle { radius: Theme.radiusControl; color: control.hovered ? "#30ffffff" : "#1affffff"
                            border.width: control.visualFocus ? 2 : 0; border.color: Theme.ember }
    contentItem: Item {
        AppText { x: 12; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 40; color: Theme.stageText
                  text: control.value || "Predeterminada"; font.family: control.value || Theme.ui }
        Icon { anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
               name: "chevron-down"; size: 15; color: Theme.stageMuted }
    }
    Popup {
        id: list
        y: control.height + 4
        width: Math.max(control.width, 280)
        height: 320
        padding: 6
        onOpened: fonts.positionViewAtIndex(Math.max(0, control.families.indexOf(control.value)), ListView.Center)
        background: Rectangle { color: "#f2151c28"; radius: 12; border.color: "#33ffffff" }
        contentItem: ListView {
            id: fonts
            clip: true
            model: list.visible ? control.families : null
            spacing: 2
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: AppScrollBar {}
            delegate: ItemDelegate {
                id: option
                required property string modelData
                width: ListView.view.width - 8
                height: 56
                Accessible.name: modelData || "Predeterminada"
                onClicked: { control.picked(modelData); list.close() }
                background: Rectangle { radius: 8; color: control.value === option.modelData ? Theme.accentSoft
                                                          : option.hovered ? "#1affffff" : "#66000000" }
                contentItem: Column {
                    spacing: 1
                    AppText { text: option.modelData || "Predeterminada"; color: Theme.stageMuted; font.pixelSize: 11 }
                    AppText { text: "Así se ven los subtítulos"; color: prefs.values.sub_color
                              font.family: option.modelData || "sans-serif"; font.pixelSize: 19
                              width: parent.width; style: Text.Outline; styleColor: "black" }
                }
            }
        }
    }
}
