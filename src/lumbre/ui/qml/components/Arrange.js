.pragma library

// The entries in the order the user saved; the ones that order does not mention
// (new in a later version, say) keep their place at the end.
function sorted(entries, order) {
    const saved = Array.from(order || [])
    const place = e => saved.indexOf(e.id) < 0 ? saved.length + entries.indexOf(e) : saved.indexOf(e.id)
    return entries.slice().sort((a, b) => place(a) - place(b))
}

// The ones that are not switched off.
function shown(entries, order, hidden) {
    const off = Array.from(hidden || [])
    return sorted(entries, order).filter(e => off.indexOf(e.id) < 0)
}
