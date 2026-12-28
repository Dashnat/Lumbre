import QtQuick
import "../../theme"
import ".."

// The picture part of each look, 440 wide and 390 tall. `coverArt` is where the cover is.
Item {
    id: art
    property string look
    property var s
    property var pal
    property bool live: true
    readonly property Item coverArt: scene.item ? scene.item.coverArt : null
    width: 440
    height: 390

    readonly property bool moving: live && !s.paused && Theme.animated
    readonly property real fraction: s.duration > 0 ? Math.max(0, Math.min(1, s.position / s.duration)) : 0
    readonly property string track: s.count > 0 ? "Pista " + (s.index + 1) + " de " + s.count : "Sonando"

    Loader {
        id: scene
        anchors.fill: parent
        sourceComponent: ({vinyl: vinyl, case: jewel, bubble: bubble, candy: candy, pocket: pocket,
                           paper: paper, moon: moon, cover: full})[art.look] || plain
    }

    Component {
        id: plain
        Item {
            readonly property Item coverArt: picture
            Cover { id: picture; anchors.centerIn: parent; width: art.look === "phone" ? 360 : 300; height: width
                    source: art.s.cover; radius: 24 }
        }
    }

    // ----- a turntable: wood, a record and an arm that walks in with the song ---------
    Component {
        id: vinyl
        Item {
            readonly property Item coverArt: record
            Rectangle {
                x: 12; y: 8; width: 416; height: 372; radius: 22
                gradient: Gradient {
                    GradientStop { position: 0; color: "#7a4a26" }
                    GradientStop { position: 1; color: "#4d2c14" }
                }
                border.color: "#a8703f"
                Repeater { // grain
                    model: 11
                    delegate: Rectangle {
                        required property int index
                        x: 8 + (index * 37) % 60; y: 22 + index * 31
                        width: parent.width - 16 - (index * 53) % 130; height: index % 3 === 0 ? 2 : 1
                        color: "#2b1406"; opacity: 0.35
                    }
                }
            }
            Rectangle { x: 34; y: 30; width: 328; height: 328; radius: 164; color: "#b9bcc2" }
            Rectangle { x: 38; y: 34; width: 320; height: 320; radius: 160; color: "#2a2b2f" }
            Disc { id: record; x: 46; y: 42; width: 304; source: art.s.cover; turning: art.live; paused: art.s.paused }
            // the arm: rests outside, and comes in as the song goes by
            Rectangle { x: 372; y: 30; width: 46; height: 46; radius: 23; color: "#c9ccd2"; border.color: "#7d8088" }
            Item {
                x: 395; y: 53
                rotation: art.s.paused ? 2 : 17 + art.fraction * 20
                Behavior on rotation { enabled: art.live && Theme.animated; NumberAnimation { duration: 600; easing.type: Easing.InOutCubic } }
                Rectangle { x: -3; y: 0; width: 6; height: 196; radius: 3; color: "#dfe2e8" }
                Rectangle { x: -10; y: 190; width: 20; height: 34; radius: 5; color: "#2b2c31"; border.color: "#8a8d95" }
                Rectangle { x: -11; y: -30; width: 22; height: 30; radius: 6; color: "#8a8d95" }
                Rectangle { x: -11; y: -11; width: 22; height: 22; radius: 11; color: "#eef0f4" }
            }
            Rectangle { x: 388; y: 338; width: 14; height: 14; radius: 7
                        color: art.s.paused ? "#6b3a20" : "#ffb547"; border.color: "#2b1406" }
        }
    }

    // ----- a CD in its jewel case, with Chispa on top --------------------------------
    Component {
        id: jewel
        Item {
            readonly property Item coverArt: cd
            Rectangle { x: 45; y: 46; width: 350; height: 328; radius: 14; color: "#24ffffff"; border.color: "#7cffffff" }
            Rectangle { x: 53; y: 52; width: 26; height: 316; radius: 4; color: "#1effffff" }
            Repeater { // the ridges of the hinge
                model: 14
                delegate: Rectangle { required property int index; x: 56; y: 72 + index * 20; width: 20; height: 2; color: "#40ffffff" }
            }
            Disc { id: cd; x: 90; y: 62; width: 296; vinyl: false; source: art.s.cover; turning: art.live; paused: art.s.paused }
            Rectangle { x: 45; y: 46; width: 350; height: 328; radius: 14
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: "#22ffffff" }
                            GradientStop { position: 0.45; color: "#00ffffff" }
                        } }
            Chispa { x: 22; y: 0; dancing: art.moving }
        }
    }

    // ----- gel: the cover ends in a wave ---------------------------------------------
    Component {
        id: bubble
        Item {
            readonly property Item coverArt: picture
            Cover { id: picture; x: 10; width: 420; height: 380; radius: 34; source: art.s.cover }
            Canvas { // the wave that takes the bottom of the picture
                y: 300; width: 440; height: 92
                onPaint: {
                    const c = getContext("2d")
                    c.reset()
                    c.fillStyle = art.pal.bg1
                    c.beginPath()
                    c.moveTo(0, 52)
                    c.bezierCurveTo(90, 4, 150, 90, 240, 56)
                    c.bezierCurveTo(320, 24, 380, 34, 440, 16)
                    c.lineTo(440, 92); c.lineTo(0, 92); c.closePath()
                    c.fill()
                }
            }
            Repeater { // bubbles going up
                model: [{x: 40, y: 34, d: 26}, {x: 372, y: 56, d: 40}, {x: 350, y: 122, d: 16}, {x: 58, y: 262, d: 20}]
                delegate: Rectangle {
                    id: ball
                    required property var modelData
                    required property int index
                    x: modelData.x; y: modelData.y; width: modelData.d; height: width; radius: width / 2
                    color: "#30ffffff"; border.color: "#b0ffffff"
                    Rectangle { x: parent.width * 0.22; y: x; width: parent.width * 0.22; height: width; radius: width / 2; color: "#d0ffffff" }
                    SequentialAnimation on y {
                        running: art.moving
                        loops: Animation.Infinite
                        NumberAnimation { to: ball.modelData.y - 12; duration: 1600 + ball.index * 300; easing.type: Easing.InOutSine }
                        NumberAnimation { to: ball.modelData.y; duration: 1600 + ball.index * 300; easing.type: Easing.InOutSine }
                    }
                }
            }
        }
    }

    // ----- cotton candy ---------------------------------------------------------------
    Component {
        id: candy
        Item {
            readonly property Item coverArt: picture
            Rectangle { x: 54; y: 30; width: 332; height: 332; radius: 34; color: "#ffffff"; border.width: 4; border.color: "#f0589a" }
            Cover { id: picture; x: 70; y: 46; width: 300; height: 300; radius: 22; source: art.s.cover }
            Repeater {
                model: [{x: 22, y: 26, d: 40}, {x: 376, y: 8, d: 30}, {x: 392, y: 300, d: 38}, {x: 16, y: 318, d: 26}, {x: 208, y: 4, d: 34}]
                delegate: Icon {
                    id: heart
                    required property var modelData
                    required property int index
                    x: modelData.x; y: modelData.y; size: modelData.d
                    name: "heart-filled"; color: index % 2 ? "#ff7eb6" : "#e0307c"
                    rotation: index % 2 ? 14 : -14
                    SequentialAnimation on scale {
                        running: art.moving
                        loops: Animation.Infinite
                        PauseAnimation { duration: heart.index * 180 }
                        NumberAnimation { to: 1.18; duration: 260; easing.type: Easing.OutCubic }
                        NumberAnimation { to: 1; duration: 340 }
                        PauseAnimation { duration: 900 - heart.index * 180 }
                    }
                }
            }
            Repeater { // sparkles
                model: [{x: 32, y: 150}, {x: 404, y: 172}, {x: 112, y: 366}, {x: 318, y: 372}, {x: 8, y: 92}]
                delegate: Text {
                    required property var modelData
                    x: modelData.x; y: modelData.y; text: "✦"; color: "#ffffff"; font.pixelSize: 24
                }
            }
        }
    }

    // ----- a pocket player ------------------------------------------------------------
    Component {
        id: pocket
        Item {
            readonly property Item coverArt: picture
            Rectangle { x: 26; y: 22; width: 388; height: 358; radius: 22; color: "#14151f"; border.width: 6; border.color: "#1f2139" }
            Row {
                x: 46; y: 36; width: 348
                Text { width: parent.width / 2; text: art.track; color: "#82e6c4"; font.family: "Consolas"; font.pixelSize: 13 }
                Text { width: parent.width / 2; horizontalAlignment: Text.AlignRight; color: "#82e6c4"
                       font.family: "Consolas"; font.pixelSize: 13
                       text: (art.s.paused ? "❚❚ " : "▶ ") + art.s.speed + "x" }
            }
            Cover { id: picture; x: 68; y: 60; width: 304; height: 304; radius: 8; source: art.s.cover }
            Repeater { // speaker holes
                model: 24
                delegate: Rectangle { required property int index
                                      x: (index < 12 ? 6 : 420) + (index % 3) * 6; y: 150 + Math.floor((index % 12) / 3) * 8
                                      width: 3; height: 3; radius: 2; color: "#14151f" }
            }
        }
    }

    // ----- a printed page -------------------------------------------------------------
    Component {
        id: paper
        Item {
            readonly property Item coverArt: picture
            Text { width: parent.width; y: 6; horizontalAlignment: Text.AlignHCenter; text: "SONANDO AHORA"
                   color: art.pal.accent; font.pixelSize: 13; font.bold: true; font.letterSpacing: 4 }
            Rectangle { x: 40; y: 32; width: 360; height: 2; color: art.pal.ink }
            Rectangle { x: 40; y: 37; width: 360; height: 1; color: art.pal.ink }
            Rectangle { x: 66; y: 62; width: 320; height: 320; radius: 6; color: "#1a1f1a3d" }
            Cover { id: picture; x: 60; y: 52; width: 320; height: 320; radius: 6; source: art.s.cover }
        }
    }

    // ----- the moon log ---------------------------------------------------------------
    Component {
        id: moon
        Item {
            readonly property Item coverArt: picture
            Text { x: 26; y: 16; text: "SONANDO · BITÁCORA"; color: art.pal.dim; font.family: "Consolas"
                   font.pixelSize: 14; font.letterSpacing: 3 }
            Cover { id: picture; x: 26; y: 56; width: 230; height: 230; radius: 4; source: art.s.cover }
            Column {
                x: 274; y: 56; width: 140; spacing: 12
                Text { text: "ALMANAQUE"; color: art.pal.dim; font.family: "Consolas"; font.pixelSize: 13; font.letterSpacing: 2 }
                Repeater {
                    model: [{k: "PISTA", v: String(art.s.index + 1)},
                            {k: "COLA", v: String(art.s.count)},
                            {k: "ESTADO", v: art.s.paused ? "PAUSA" : "SUENA"},
                            {k: "REPITE", v: art.s.repeat === "one" ? "UNA" : art.s.repeat === "all" ? "TODO" : "NO"},
                            {k: "MEZCLA", v: art.s.shuffle ? "SÍ" : "NO"},
                            {k: "PASO", v: art.s.speed + "X"}]
                    delegate: Item {
                        required property var modelData
                        width: 140; height: 18
                        Text { text: modelData.k; color: art.pal.dim; font.family: "Consolas"; font.pixelSize: 13 }
                        Text { anchors.right: parent.right; text: modelData.v; color: art.pal.ink
                               font.family: "Consolas"; font.pixelSize: 13 }
                    }
                }
            }
            Canvas {
                x: 26; y: 320; width: 388; height: 24
                onPaint: {
                    const c = getContext("2d")
                    c.reset()
                    c.strokeStyle = art.pal.ink
                    c.lineWidth = 1.5
                    c.beginPath()
                    for (let x = 0; x <= 388; x += 2) c.lineTo(x, 12 + Math.sin(x / 9) * 5)
                    c.stroke()
                }
            }
        }
    }

    // ----- the cover, edge to edge ----------------------------------------------------
    Component {
        id: full
        Item {
            readonly property Item coverArt: picture
            Cover { id: picture; x: 0; y: 0; width: 440; height: 390; radius: 20; source: art.s.cover }
            Rectangle {
                y: 250; width: 440; height: 140; radius: 20
                gradient: Gradient {
                    GradientStop { position: 0; color: "#00000000" }
                    GradientStop { position: 1; color: "#a0000000" }
                }
            }
            Text { x: 20; y: 356; text: art.track; color: "white"; font.pixelSize: 13; font.bold: true }
        }
    }
}
