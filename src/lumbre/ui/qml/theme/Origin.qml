pragma Singleton
import QtQuick

// Where the thing just opened was on screen, so that it can grow out of there.
QtObject {
    property Item item: null
    property string picture: ""
    property real time: 0
    function aim(from, source) { item = from; picture = source; time = Date.now() }
    // only a click of a moment ago counts: files also arrive by dialog, drop or keyboard
    function fresh() { return item !== null && Date.now() - time < 600 }
}
