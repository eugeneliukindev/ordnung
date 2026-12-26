// Pygments already marks quotes, variables and whitespace. Only color its plain shell words.
function highlightCommands(code) {
  for (const line of code.children) {
    if (!line.matches("span[id]") || !line.textContent.trim() || line.textContent.trimStart().startsWith("#")) continue

    line.classList.add("cli-line")
    let first = true
    for (const node of [...line.childNodes]) {
      const word = node.textContent.trim()
      if (!word) continue

      if (node.nodeType === Node.TEXT_NODE) {
        const token = document.createElement("span")
        if (first) token.className = "cli-command"
        else if (word.startsWith("-")) token.className = "cli-option"
        else if (word.includes("/") || word.includes(".")) token.className = "cli-path"
        else token.className = "cli-argument"
        node.before(token)
        token.append(node)
      }
      first = false
    }
  }
}

document$.subscribe(() => {
  for (const code of document.querySelectorAll("article pre > code")) {
    const pre = code.parentElement
    if (pre.dataset.enhanced) continue
    pre.dataset.enhanced = "true"

    if (pre.closest(".language-sh, .language-bash")) highlightCommands(code)

    if (!pre.closest("details") && code.textContent.trimEnd().split("\n").length > 32) {
      const toggle = document.createElement("button")
      toggle.type = "button"
      toggle.className = "example-toggle"
      toggle.setAttribute("aria-controls", pre.id)
      function expand(open) {
        pre.classList.toggle("example-closed", !open)
        toggle.setAttribute("aria-expanded", String(open))
        toggle.textContent = open ? "Show fewer lines" : "Show all lines"
      }
      toggle.addEventListener("click", () => expand(toggle.getAttribute("aria-expanded") !== "true"))
      pre.after(toggle)
      expand(Boolean(location.hash && pre.querySelector(":target")))
    }
  }
})

// Only enhance lookup tables. Examples and the site-wide search stay independent.
function enableLookup(lookup) {
  // Reuse table headers as labels when the columns stack on a phone.
  for (const table of lookup.querySelectorAll("table")) {
    const headers = table.tHead.rows[0].cells
    for (const cell of table.querySelectorAll("td")) {
      cell.dataset.label = headers[cell.cellIndex].textContent
    }
  }

  if (!lookup.dataset.filter || lookup.querySelector(".reference-filter")) return

  const controls = document.createElement("div")
  controls.className = "reference-filter"
  const input = document.createElement("input")
  input.type = "search"
  input.placeholder = lookup.dataset.filter
  input.setAttribute("aria-label", input.placeholder)
  const status = document.createElement("output")
  controls.append(input, status)
  lookup.prepend(controls)

  const rows = [...lookup.querySelectorAll("tbody tr")]
  function filter() {
    const query = input.value.trim().toLowerCase()
    let matches = 0
    for (const row of rows) {
      row.hidden = !row.textContent.toLowerCase().includes(query)
      if (!row.hidden) matches++
    }

    // Each heading and its introduction belong to the table that follows them.
    let visible = true
    for (const section of [...lookup.children].reverse()) {
      if (section === controls) break
      if (section.querySelector("tbody")) visible = Boolean(section.querySelector("tbody tr:not([hidden])"))
      section.hidden = !visible
    }
    status.textContent = query ? (matches ? matches + " of " + rows.length : "No matches") : ""
  }

  input.addEventListener("input", filter)
  filter()
}

document$.subscribe(() => {
  for (const lookup of document.querySelectorAll(".reference-lookup")) enableLookup(lookup)
})
