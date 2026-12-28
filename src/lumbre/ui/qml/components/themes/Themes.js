.pragma library

// The looks of the song screen. All drawn here: no pictures taken from anyone.
var list = [
    {id: "classic", name: "Clásico", hint: "El de siempre, con la barra abajo", style: "cine", accent: "amber"},
    {id: "phone", name: "Celular", hint: "Carátula grande sobre su color desenfocado", style: "noche", accent: "amber"},
    {id: "vinyl", name: "Tocadiscos", hint: "El disco gira y la aguja avanza con la canción", style: "cine", accent: "amber"},
    {id: "case", name: "Estuche", hint: "Un CD en su caja, y Chispa escuchando", style: "carbon", accent: "lavender"},
    {id: "bubble", name: "Burbuja", hint: "Claro, con olas y botones de gel", style: "noche", accent: "sky"},
    {id: "candy", name: "Algodón", hint: "Rosa, con corazones y brillitos", style: "noche", accent: "rose"},
    {id: "pocket", name: "Bolsillo", hint: "Un aparatito de teclas grandes", style: "carbon", accent: "mint"},
    {id: "paper", name: "Imprenta", hint: "Papel crema y letra de libro", style: "carbon", accent: "lavender"},
    {id: "moon", name: "Bitácora lunar", hint: "Negro, letra de máquina y lunas", style: "noche", accent: "sky"},
    {id: "cover", name: "Portada", hint: "La carátula llena la pantalla", style: "noche", accent: "lime"}
]

// bg1 and bg2 are what the words are written on; ink and dim must be readable on both.
var looks = {
    classic: {light: false, bg1: "#241a2c", bg2: "#0d1220", ink: "#ffffff", dim: "#b4bdcc", accent: "#ffb547", onAccent: "#1c1304", keys: "flat", bar: "line"},
    phone:   {light: false, bg1: "#2c1f34", bg2: "#0d1220", ink: "#ffffff", dim: "#c3cad8", accent: "#ffb547", onAccent: "#1c1304", keys: "flat", bar: "line"},
    vinyl:   {light: false, bg1: "#4a2c17", bg2: "#241409", ink: "#f8eeda", dim: "#d9c7a8", accent: "#f2b84b", onAccent: "#2a1a08", keys: "metal", bar: "line"},
    case:    {light: false, bg1: "#2b2d34", bg2: "#0f1013", ink: "#ffffff", dim: "#bcc0c9", accent: "#ffffff", onAccent: "#111216", keys: "flat", bar: "line"},
    bubble:  {light: true,  bg1: "#e3e7f6", bg2: "#e3e7f6", ink: "#1f2338", dim: "#474d6b", accent: "#4356c9", onAccent: "#ffffff", keys: "gel", bar: "line"},
    candy:   {light: true,  bg1: "#ffdcec", bg2: "#ffbcd9", ink: "#6d0b3d", dim: "#862254", accent: "#c4175f", onAccent: "#ffffff", keys: "gel", bar: "line"},
    pocket:  {light: false, bg1: "#3a3e66", bg2: "#2b2e4e", ink: "#f0f2ff", dim: "#c9cdec", accent: "#82e6c4", onAccent: "#0c2a20", keys: "chunky", bar: "blocks"},
    paper:   {light: true,  bg1: "#f6f1e4", bg2: "#ebe3cf", ink: "#1f1a3d", dim: "#524d6b", accent: "#5540c2", onAccent: "#ffffff", keys: "flat", bar: "line"},
    moon:    {light: false, bg1: "#000000", bg2: "#0b0b10", ink: "#f2f2f2", dim: "#a9a9b0", accent: "#f2f2f2", onAccent: "#000000", keys: "flat", bar: "moons"},
    cover:   {light: false, bg1: "#26262a", bg2: "#08080a", ink: "#ffffff", dim: "#d6d6dc", accent: "#ffffff", onAccent: "#0a0a0c", keys: "flat", bar: "line"}
}

function palette(id) { return looks[id] || looks.classic }

// "classic" and "phone" have screens of their own; the rest are drawn by ThemedSong
function themed(id) { return id !== "classic" && id !== "phone" && looks[id] !== undefined }
