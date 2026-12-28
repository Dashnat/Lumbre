pragma Singleton
import QtQuick

// Lumbre: a projection booth at night (ink blue) lit by a tungsten lamp (amber).
// That is the default. The user can swap the whole style and, apart from it, the accent.
QtObject {
    property string mode: "system"
    property string style: "cine"
    property string accentName: "amber"
    property bool animated: true
    // True once the window is up: only then does a change of colours fade.
    property bool settled: false
    // Set by the window. Popups live outside the scaled interface and apply it themselves.
    property real uiScale: 1
    readonly property bool dark: mode === "dark"
        || (mode === "system" && Qt.styleHints.colorScheme !== Qt.ColorScheme.Light)

    // Each style is a neutral base, its own corners, and nothing else: one accent does
    // the pointing and red is kept for what destroys. radius: media, control, panel.
    readonly property var styles: ({
        cine: {
            name: "Sala de cine", hint: "Azul tinta y esquinas suaves", radius: [8, 10, 16],
            dark: {bg: "#131924", side: "#0f141d", surface: "#1a2231", raised: "#232d3f", line: "#2e3a4f",
                   text: "#eaf0f7", muted: "#9aa8bf"},
            light: {bg: "#eef1f5", side: "#e4e9f0", surface: "#ffffff", raised: "#dfe5ed", line: "#d0d8e3",
                    text: "#17202e", muted: "#526078"}
        },
        carbon: {
            name: "Carbón", hint: "Gris neutro y esquinas rectas", radius: [3, 5, 8],
            dark: {bg: "#161616", side: "#101010", surface: "#1f1f1f", raised: "#2a2a2a", line: "#393939",
                   text: "#efefef", muted: "#a8a8a8"},
            light: {bg: "#f1f1ef", side: "#e7e7e4", surface: "#ffffff", raised: "#e3e3e0", line: "#d2d2ce",
                    text: "#1b1b1b", muted: "#55554f"}
        },
        noche: {
            name: "Celular", hint: "Negro puro o blanco, muy redondeado", radius: [14, 18, 22],
            dark: {bg: "#000000", side: "#08080a", surface: "#141417", raised: "#222227", line: "#2e2e34",
                   text: "#f5f5f7", muted: "#a5a5ae"},
            light: {bg: "#ffffff", side: "#f4f4f7", surface: "#f6f6f9", raised: "#e9e9ef", line: "#dcdce3",
                    text: "#111114", muted: "#55555f"}
        }
    })
    // fill: buttons and bars; ink: what is written on the fill; onLight: the same colour
    // darkened until it can be read on a light background.
    readonly property var accents: ({
        amber: {name: "Ámbar", fill: "#ffb547", ink: "#1c1304", onLight: "#955000"},
        mint: {name: "Menta", fill: "#5fd8a5", ink: "#062015", onLight: "#0b6b47"},
        sky: {name: "Cielo", fill: "#6cc4ff", ink: "#04182a", onLight: "#0a5f96"},
        lavender: {name: "Lavanda", fill: "#b9a2ff", ink: "#170d33", onLight: "#5b3fc4"},
        rose: {name: "Rosa", fill: "#ff94c2", ink: "#2e0718", onLight: "#a81c5f"},
        lime: {name: "Lima", fill: "#bfe05a", ink: "#161c02", onLight: "#4d6600"}
    })
    readonly property var look: styles[style] || styles.cine
    readonly property var tones: dark ? look.dark : look.light
    readonly property var tint: accents[accentName] || accents.amber

    property color bg: tones.bg
    property color side: tones.side
    property color surface: tones.surface
    property color raised: tones.raised
    property color line: tones.line
    property color text: tones.text
    // over the scene of a theme the grey writing leans towards the main one, to stay readable
    property bool scenic: false
    property color muted: scenic ? Qt.tint(tones.muted, Qt.alpha(tones.text, 0.6)) : tones.muted
    property color accentFill: tint.fill
    property color accent: dark ? tint.fill : tint.onLight
    readonly property color accentInk: tint.ink
    readonly property color accentHover: Qt.lighter(accentFill, 1.09)
    readonly property color accentPress: Qt.darker(accentFill, 1.11)
    readonly property color accentSoft: Qt.alpha(accentFill, dark ? 0.18 : 0.16)
    readonly property color ember: accentFill
    readonly property color hover: dark ? "#14ffffff" : "#10172030"
    readonly property color pressed: dark ? "#24ffffff" : "#1c172030"
    readonly property color danger: dark ? "#ff8a80" : "#b3261e"

    readonly property bool fading: settled && animated
    Behavior on bg { enabled: fading; ColorAnimation { duration: 260 } }
    Behavior on side { enabled: fading; ColorAnimation { duration: 260 } }
    Behavior on surface { enabled: fading; ColorAnimation { duration: 260 } }
    Behavior on raised { enabled: fading; ColorAnimation { duration: 260 } }
    Behavior on line { enabled: fading; ColorAnimation { duration: 260 } }
    Behavior on text { enabled: fading; ColorAnimation { duration: 260 } }
    Behavior on muted { enabled: fading; ColorAnimation { duration: 260 } }
    Behavior on accentFill { enabled: fading; ColorAnimation { duration: 260 } }
    Behavior on accent { enabled: fading; ColorAnimation { duration: 260 } }

    // over video and photographs, independent of the theme
    readonly property color stage: "#06080c"
    readonly property color stageText: "#f4f7fb"
    readonly property color stageMuted: "#b3bdcc"
    readonly property color glass: "#e6151c28"

    readonly property string ui: "Figtree"
    readonly property string display: "Bricolage Grotesque"
    readonly property int small: 12
    readonly property int body: 14
    readonly property int heading: 18
    readonly property int title: 30

    readonly property int radiusMedia: look.radius[0]
    readonly property int radiusControl: look.radius[1]
    readonly property int radiusPanel: look.radius[2]
    readonly property int fast: animated ? 110 : 0
    readonly property int slow: animated ? 220 : 0
}
