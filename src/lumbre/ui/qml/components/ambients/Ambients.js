.pragma library

// Themes for the whole app: a scene behind the pages, plus the colours that go with it.
// The scenes are drawn in Scene.qml; no picture files.
var list = [
    {id: "none", name: "Lumbre clásico", hint: "El de siempre, sin fondo", theme: "system", style: "cine", accent: "amber"},
    {id: "aurora", name: "Aurora boreal", hint: "Cielo nocturno con auroras que se mecen", theme: "dark", style: "noche", accent: "mint"},
    {id: "synthwave", name: "Atardecer synthwave", hint: "Sol de rayas y suelo de neón", theme: "dark", style: "noche", accent: "rose"},
    {id: "jade", name: "Bosque jade", hint: "Bosque con luciérnagas y hojas que caen", theme: "dark", style: "carbon", accent: "lime"},
    {id: "nebula", name: "Nebulosa violeta", hint: "Una galaxia que gira despacio", theme: "dark", style: "noche", accent: "lavender"},
    {id: "solaris", name: "Luz de día", hint: "Claro y cálido, con su sol", theme: "light", style: "cine", accent: "amber"}
]

function find(id) { return list.find(a => a.id === id) || list[0] }

// light scenes are read with the light colours; the rest with the dark ones
function isLight(id) { return find(id).theme === "light" }
