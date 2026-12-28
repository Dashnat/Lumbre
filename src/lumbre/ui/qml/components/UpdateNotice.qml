import QtQuick
import QtQuick.Controls.Basic
import "../theme"

// "There is a newer version": offered once it is found, then the download with its progress.
Modal {
    id: box
    readonly property bool busy: updates.status === "downloading" || updates.status === "ready"
    title: busy ? "Actualizando Lumbre" : "Hay una actualización"
    closePolicy: busy ? Popup.NoAutoClose : Popup.CloseOnEscape | Popup.CloseOnPressOutside

    AppText {
        width: parent.width; wrapMode: Text.Wrap; color: Theme.muted; lineHeight: 1.3
        text: box.busy ? "Descargando la versión nueva. Al terminar, Lumbre se cierra y se vuelve a abrir sola."
                       : "Está la versión " + updates.newVersion + " y tienes la " + updates.version
                         + ". Se descargan " + updates.sizeMb + " MB. Tu biblioteca y tus ajustes no se tocan."
    }
    AppText {
        visible: !box.busy && updates.problem !== ""
        width: parent.width; wrapMode: Text.Wrap; color: Theme.danger
        text: updates.problem
    }
    Rectangle {
        visible: box.busy
        width: parent.width; height: 8; radius: 4; color: Theme.raised
        Rectangle { width: parent.width * updates.progress; height: 8; radius: 4; color: Theme.ember }
    }
    Item {
        width: parent.width
        height: choices.height
        AppText { visible: box.busy; anchors.verticalCenter: parent.verticalCenter; color: Theme.muted
                  text: Math.round(updates.progress * 100) + " %" }
        Row {
            id: choices
            anchors.right: parent.right
            spacing: 10
            AppButton { visible: !box.busy; text: "Ahora no"; variant: "quiet"; onClicked: box.close() }
            AppButton { visible: !box.busy; text: "Actualizar"; iconName: "download"; variant: "primary"
                        onClicked: updates.install() }
            AppButton { visible: box.busy; text: "Cancelar"; enabled: updates.status === "downloading"
                        onClicked: { updates.cancel(); box.close() } }
        }
    }
}
