import QtQuick

// Lumbre's own little listener: a flame with a face and headphones. It nods while music plays.
Item {
    id: chispa
    property bool dancing: false
    width: 96
    height: 96

    Item {
        anchors.fill: parent
        transformOrigin: Item.Bottom
        SequentialAnimation on rotation {
            running: chispa.dancing
            loops: Animation.Infinite
            NumberAnimation { to: 9; duration: 330; easing.type: Easing.InOutSine }
            NumberAnimation { to: -9; duration: 660; easing.type: Easing.InOutSine }
            NumberAnimation { to: 0; duration: 330; easing.type: Easing.InOutSine }
        }
        Canvas {
            anchors.fill: parent
            onPaint: {
                const c = getContext("2d")
                c.reset()
                function flame(x, y, w, h) { // tip at the top, round at the bottom
                    c.beginPath()
                    c.moveTo(x + w * 0.56, y)
                    c.bezierCurveTo(x + w * 0.52, y + h * 0.26, x + w, y + h * 0.34, x + w, y + h * 0.66)
                    c.bezierCurveTo(x + w, y + h * 0.88, x + w * 0.78, y + h, x + w * 0.5, y + h)
                    c.bezierCurveTo(x + w * 0.22, y + h, x, y + h * 0.88, x, y + h * 0.66)
                    c.bezierCurveTo(x, y + h * 0.42, x + w * 0.2, y + h * 0.38, x + w * 0.24, y + h * 0.2)
                    c.bezierCurveTo(x + w * 0.38, y + h * 0.28, x + w * 0.52, y + h * 0.2, x + w * 0.56, y)
                    c.closePath()
                }
                function dot(x, y, rx, ry, ink) {
                    c.save()
                    c.translate(x, y)
                    c.scale(rx, ry)
                    c.beginPath()
                    c.arc(0, 0, 1, 0, 2 * Math.PI)
                    c.restore()
                    c.fillStyle = ink
                    c.fill()
                }
                const outer = c.createLinearGradient(0, 6, 0, 92)
                outer.addColorStop(0, "#e8434c"); outer.addColorStop(1, "#ff8a2b")
                c.fillStyle = outer
                flame(14, 6, 68, 86); c.fill()
                c.lineWidth = 2; c.strokeStyle = "#5a1a12"; c.stroke()
                const inner = c.createLinearGradient(0, 36, 0, 90)
                inner.addColorStop(0, "#ffb23e"); inner.addColorStop(1, "#ffe27a")
                c.fillStyle = inner
                flame(26, 34, 44, 56); c.fill()

                for (const x of [39, 57]) dot(x, 65, 4, 5, "#2a130c")        // eyes
                for (const x of [40.5, 58.5]) dot(x, 63, 1.5, 1.5, "#ffffff")
                for (const x of [31, 65]) dot(x, 73, 4, 2.5, "rgba(232,67,76,0.5)") // cheeks
                c.strokeStyle = "#2a130c"; c.lineWidth = 2.4; c.lineCap = "round" // smile
                c.beginPath(); c.arc(48, 72, 6, 0.2 * Math.PI, 0.8 * Math.PI); c.stroke()

                c.strokeStyle = "#f4f4f6"; c.lineWidth = 6 // the band of the headphones
                c.beginPath(); c.arc(48, 58, 37, Math.PI, 2 * Math.PI); c.stroke()
                for (const x of [3, 77]) { // the cups
                    c.fillStyle = "#f4f4f6"; c.strokeStyle = "#1b1c21"; c.lineWidth = 2
                    c.beginPath(); c.roundedRect(x, 48, 16, 30, 8, 8); c.fill(); c.stroke()
                }
            }
        }
    }
}
