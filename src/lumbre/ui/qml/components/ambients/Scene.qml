import QtQuick
import QtQuick.Window
import "../../theme"

// The moving picture of a theme. Big shapes are painted once and then only moved; the
// clock runs at 25 frames a second, and stops when it is not seen or animations are off.
Item {
    id: scene
    property string kind: "none"
    property bool live: true
    property real t: 0
    property real glow: 1     // how bright the sun and the galaxy are: less when text goes over them
    clip: true

    Timer {
        interval: 40
        repeat: true
        running: scene.live && scene.visible && Theme.animated && scene.kind !== "none"
                 && scene.Window.visibility !== Window.Minimized
        onTriggered: scene.t += 0.04
    }

    // the same "random" every time
    function seed(i, salt) { const v = Math.sin(i * 127.1 + salt * 311.7) * 43758.5453; return v - Math.floor(v) }

    Loader {
        anchors.fill: parent
        sourceComponent: ({aurora: aurora, synthwave: synthwave, jade: jade, nebula: nebula,
                           solaris: solaris})[scene.kind] || null
    }

    component Sky: Rectangle {
        property color high
        property color mid
        property color low
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0; color: high }
            GradientStop { position: 0.55; color: mid }
            GradientStop { position: 1; color: low }
        }
    }

    Component {
        id: aurora
        Item {
            id: night
            Sky { high: "#071226"; mid: "#0d2a3d"; low: "#0a1524" }
            Repeater {
                model: 80
                delegate: Rectangle {
                    required property int index
                    x: scene.seed(index, 1) * night.width
                    y: scene.seed(index, 2) * night.height * 0.8
                    width: index % 9 === 0 ? 3 : 1.6; height: width; radius: width / 2
                    color: "#dffcff"
                    opacity: 0.35 + 0.45 * Math.abs(Math.sin(scene.t * (0.4 + scene.seed(index, 3)) + index))
                }
            }
            Repeater { // the ribbons
                model: [{ink: "57,230,176", y: 0.34, long: 0.40, wave: 0.0062},
                        {ink: "63,188,255", y: 0.18, long: 0.30, wave: 0.0048},
                        {ink: "150,110,255", y: 0.48, long: 0.34, wave: 0.0079}]
                delegate: Canvas {
                    required property var modelData
                    required property int index
                    width: night.width + 240
                    height: night.height
                    x: -120 + Math.sin(scene.t * 0.22 + index * 2) * 100
                    y: Math.sin(scene.t * 0.31 + index) * 14
                    opacity: 0.62 + 0.3 * Math.sin(scene.t * 0.45 + index * 2.4)
                    onPaint: {
                        const c = getContext("2d")
                        c.reset()
                        for (let px = 0; px < width; px += 5) {
                            const top = height * (modelData.y + 0.09 * Math.sin(px * modelData.wave + index * 2)
                                                  + 0.04 * Math.sin(px * modelData.wave * 3.1))
                            const long = height * modelData.long * (0.65 + 0.35 * Math.sin(px * 0.031 + index))
                            const fade = c.createLinearGradient(0, top, 0, top + long)
                            fade.addColorStop(0, "rgba(" + modelData.ink + ",0)")
                            fade.addColorStop(0.72, "rgba(" + modelData.ink + ",0.55)")
                            fade.addColorStop(1, "rgba(" + modelData.ink + ",0)")
                            c.fillStyle = fade
                            c.fillRect(px, top, 5.5, long)
                        }
                    }
                }
            }
        }
    }

    Component {
        id: synthwave
        Item {
            id: dusk
            readonly property real horizon: Math.round(height * 0.62)
            Rectangle {
                width: parent.width; height: dusk.horizon
                gradient: Gradient {
                    GradientStop { position: 0; color: "#170a38" }
                    GradientStop { position: 0.6; color: "#5b1a6b" }
                    GradientStop { position: 1; color: "#e0487f" }
                }
            }
            Canvas { // sun and mountains
                width: parent.width; height: dusk.horizon
                onPaint: {
                    const c = getContext("2d")
                    c.reset()
                    const r = Math.min(width * 0.15, height * 0.3)
                    const cx = width * 0.62, cy = height - r * 0.72
                    const fire = c.createLinearGradient(0, cy - r, 0, cy + r)
                    fire.addColorStop(0, "#ffe66b"); fire.addColorStop(0.55, "#ff9e45"); fire.addColorStop(1, "#ff3d81")
                    c.fillStyle = fire
                    c.globalAlpha = scene.glow
                    c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.fill()
                    for (let i = 0; i < 6; i++) // the stripes
                        c.clearRect(cx - r, cy + r * 0.02 + i * r * 0.13, r * 2, 2 + i * 1.6)
                    c.globalAlpha = 1
                    c.fillStyle = "#2a0f4a"
                    c.strokeStyle = "#b64dff"
                    c.lineWidth = 1.5
                    for (const from of [0, width * 0.72]) {
                        c.beginPath()
                        c.moveTo(from - 20, height)
                        const span = width * 0.32
                        for (let i = 0; i <= 8; i++)
                            c.lineTo(from + span * i / 8, height - (i % 2 ? 0.34 : 0.12) * height * (1 - Math.abs(i - 4) / 7))
                        c.lineTo(from + span + 20, height)
                        c.closePath(); c.fill(); c.stroke()
                    }
                }
            }
            Rectangle { y: dusk.horizon; width: parent.width; height: parent.height - y; color: "#130828" }
            Canvas { // lines going away
                y: dusk.horizon; width: parent.width; height: parent.height - dusk.horizon
                onPaint: {
                    const c = getContext("2d")
                    c.reset()
                    c.strokeStyle = "rgba(210,80,255,0.55)"
                    c.lineWidth = 1.2
                    for (let i = -12; i <= 12; i++) {
                        c.beginPath()
                        c.moveTo(width / 2 + i * width * 0.018, 0)
                        c.lineTo(width / 2 + i * width * 0.16, height)
                        c.stroke()
                    }
                }
            }
            Repeater { // and lines coming closer
                model: 11
                delegate: Rectangle {
                    required property int index
                    readonly property real near: ((index + scene.t * 0.7) % 11) / 11
                    y: dusk.horizon + near * near * (dusk.height - dusk.horizon)
                    width: dusk.width; height: 1 + near * 1.5
                    color: "#d250ff"; opacity: 0.25 + near * 0.55
                }
            }
            Rectangle { y: dusk.horizon - 1; width: parent.width; height: 2; color: "#ff6fb1" }
        }
    }

    Component {
        id: jade
        Item {
            id: wood
            Sky { high: "#12352b"; mid: "#1d5543"; low: "#08170f" }
            Repeater { // light through the leaves
                model: 4
                delegate: Rectangle {
                    required property int index
                    x: wood.width * (0.18 + index * 0.21); y: -wood.height * 0.2
                    width: 40 + index * 18; height: wood.height * 1.3
                    rotation: 18
                    opacity: 0.5 + 0.5 * Math.sin(scene.t * 0.5 + index * 1.7)
                    gradient: Gradient {
                        GradientStop { position: 0; color: "#38d8ffc0" }
                        GradientStop { position: 1; color: "#00d8ffc0" }
                    }
                }
            }
            Canvas { // trunks and canopy
                anchors.fill: parent
                onPaint: {
                    const c = getContext("2d")
                    c.reset()
                    for (const layer of [{n: 11, ink: "rgba(9,44,32,0.55)", w: 14, salt: 5},
                                         {n: 7, ink: "rgba(4,22,15,0.92)", w: 30, salt: 9}]) {
                        c.fillStyle = layer.ink
                        for (let i = 0; i < layer.n; i++) {
                            const x = width * (i + scene.seed(i, layer.salt)) / layer.n
                            const w = layer.w * (0.5 + scene.seed(i, layer.salt + 1))
                            c.beginPath()
                            c.moveTo(x - w, height)
                            c.quadraticCurveTo(x - w * 0.25, height * 0.6, x - w * 0.35, 0)
                            c.lineTo(x + w * 0.35, 0)
                            c.quadraticCurveTo(x + w * 0.25, height * 0.6, x + w, height)
                            c.fill()
                        }
                    }
                    for (let i = 0; i < 90; i++) { // leaves overhead
                        const x = scene.seed(i, 11) * width, y = scene.seed(i, 12) * height * 0.2 - 20
                        c.fillStyle = i % 3 ? "rgba(6,36,24,0.95)" : "rgba(28,92,62,0.8)"
                        c.beginPath()
                        c.ellipse(x - 30, y, 60 + scene.seed(i, 13) * 50, 26 + scene.seed(i, 14) * 22)
                        c.fill()
                    }
                    c.fillStyle = "rgba(5,26,17,0.95)" // ferns below
                    for (let i = 0; i < 60; i++) {
                        const x = scene.seed(i, 21) * width
                        c.beginPath()
                        c.moveTo(x - 26, height)
                        c.quadraticCurveTo(x - 6, height - 30 - scene.seed(i, 22) * 70, x + 30, height - 20 - scene.seed(i, 23) * 40)
                        c.quadraticCurveTo(x + 4, height - 18, x + 12, height)
                        c.fill()
                    }
                }
            }
            Repeater { // fireflies
                model: 26
                delegate: Item {
                    required property int index
                    x: scene.seed(index, 31) * wood.width + Math.sin(scene.t * (0.3 + scene.seed(index, 33)) + index) * 34
                    y: (0.2 + scene.seed(index, 32) * 0.75) * wood.height + Math.cos(scene.t * 0.4 + index * 2) * 22
                    opacity: 0.25 + 0.75 * Math.abs(Math.sin(scene.t * (0.5 + scene.seed(index, 34)) + index))
                    Rectangle { x: -6; y: -6; width: 12; height: 12; radius: 6; color: "#30d9ff8a" }
                    Rectangle { x: -2; y: -2; width: 4; height: 4; radius: 2; color: "#eaffb0" }
                }
            }
            Repeater { // falling leaves
                model: 9
                delegate: Rectangle {
                    required property int index
                    readonly property real fall: (scene.seed(index, 41) + scene.t * (0.02 + 0.015 * scene.seed(index, 42))) % 1
                    x: scene.seed(index, 43) * wood.width + Math.sin(scene.t * 0.8 + index) * 40
                    y: fall * (wood.height + 40) - 20
                    width: 16; height: 8; radius: 4
                    rotation: Math.sin(scene.t * 1.3 + index) * 60
                    color: index % 3 ? "#7fd873" : "#c9d85a"
                    opacity: 0.85
                }
            }
        }
    }

    Component {
        id: nebula
        Item {
            id: space
            Sky { high: "#0b0a22"; mid: "#1b1145"; low: "#0a0a1c" }
            Canvas { // the clouds
                anchors.fill: parent
                onPaint: {
                    const c = getContext("2d")
                    c.reset()
                    for (const cloud of [[0.58, 0.34, 0.42, "170,90,255"], [0.74, 0.22, 0.26, "255,90,200"],
                                         [0.38, 0.5, 0.3, "70,110,255"], [0.16, 0.2, 0.22, "120,60,220"]]) {
                        const x = width * cloud[0], y = height * cloud[1], r = width * cloud[2]
                        const soft = c.createRadialGradient(x, y, 0, x, y, r)
                        soft.addColorStop(0, "rgba(" + cloud[3] + ",0.42)")
                        soft.addColorStop(1, "rgba(" + cloud[3] + ",0)")
                        c.fillStyle = soft
                        c.fillRect(0, 0, width, height)
                    }
                }
            }
            Item { // the galaxy, seen at a slant
                x: space.width * 0.6; y: space.height * 0.34
                rotation: -18
                transform: Scale { yScale: 0.45 }
                Canvas {
                    id: galaxy
                    readonly property real size: Math.round(Math.min(space.width * 0.62, space.height * 1.3))
                    x: -size / 2; y: -size / 2; width: size; height: size
                    rotation: scene.t * 2 % 360
                    opacity: scene.glow
                    onPaint: {
                        const c = getContext("2d")
                        c.reset()
                        const mid = width / 2
                        const core = c.createRadialGradient(mid, mid, 0, mid, mid, mid * 0.45)
                        core.addColorStop(0, "rgba(255,236,255,0.95)")
                        core.addColorStop(0.25, "rgba(214,150,255,0.55)")
                        core.addColorStop(1, "rgba(150,90,255,0)")
                        c.fillStyle = core
                        c.fillRect(0, 0, width, height)
                        for (let i = 0; i < 1300; i++) {
                            const far = Math.pow(scene.seed(i, 51), 0.8)
                            const turn = (i % 3) * Math.PI * 2 / 3 + far * 5.2 + (scene.seed(i, 52) - 0.5) * 0.9
                            const dot = 0.7 + scene.seed(i, 53) * 1.8
                            c.fillStyle = i % 4 === 0 ? "rgba(255,170,235,0.8)" : "rgba(196,190,255,0.7)"
                            c.fillRect(mid + Math.cos(turn) * far * mid * 0.96, mid + Math.sin(turn) * far * mid * 0.96, dot, dot)
                        }
                    }
                }
            }
            Repeater {
                model: 90
                delegate: Rectangle {
                    required property int index
                    x: scene.seed(index, 61) * space.width
                    y: scene.seed(index, 62) * space.height
                    width: index % 11 === 0 ? 3 : 1.5; height: width; radius: width / 2
                    color: index % 5 ? "#ffffff" : "#d9c2ff"
                    opacity: 0.3 + 0.6 * Math.abs(Math.sin(scene.t * (0.3 + scene.seed(index, 63)) + index))
                }
            }
        }
    }

    Component {
        id: solaris
        Item {
            id: day
            Sky { high: "#fff7e8"; mid: "#ffeccc"; low: "#fbf3e6" }
            Item {
                x: day.width * 0.76; y: day.height * 0.24
                Repeater {
                    model: 4
                    delegate: Rectangle {
                        required property int index
                        readonly property real size: Math.min(day.width, day.height) * (0.26 + index * 0.17)
                                                     * (1 + 0.025 * Math.sin(scene.t * 0.9 - index * 0.8))
                        x: -size / 2; y: -size / 2; width: size; height: size; radius: size / 2
                        color: index === 0 ? "#ffb347" : "#22ff9f2e"
                        antialiasing: true
                    }
                }
            }
            Canvas { // soft hills
                anchors.fill: parent
                onPaint: {
                    const c = getContext("2d")
                    c.reset()
                    for (const hill of [[0.62, "rgba(255,190,120,0.35)", 0.004], [0.74, "rgba(255,168,96,0.30)", 0.006]]) {
                        c.fillStyle = hill[1]
                        c.beginPath()
                        c.moveTo(0, height)
                        for (let x = 0; x <= width + 8; x += 8)
                            c.lineTo(x, height * hill[0] + Math.sin(x * hill[2] + hill[0] * 9) * height * 0.07)
                        c.lineTo(width, height)
                        c.fill()
                    }
                }
            }
            Repeater { // motes in the light
                model: 22
                delegate: Rectangle {
                    required property int index
                    readonly property real rise: (scene.seed(index, 71) + scene.t * 0.012) % 1
                    x: scene.seed(index, 72) * day.width + Math.sin(scene.t * 0.5 + index) * 20
                    y: (1 - rise) * day.height
                    width: 3 + scene.seed(index, 73) * 5; height: width; radius: width / 2
                    color: "#ffb347"; opacity: 0.4
                }
            }
        }
    }
}
