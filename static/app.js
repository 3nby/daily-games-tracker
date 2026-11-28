// dailies frontend. no framework, its like 150 lines it doesnt need one

var games = []
var day = ""
var editing = false
var editId = null

var $ = function (id) { return document.getElementById(id) }

async function api(method, path, body) {
  var o = { method: method, headers: {} }
  if (body !== undefined) {
    o.headers["Content-Type"] = "application/json"
    o.body = JSON.stringify(body)
  }
  // relative path so it still works if you ever serve it under a subpath
  var r = await fetch("api" + path, o)
  var j = await r.json().catch(function () { return {} })
  if (!r.ok) throw new Error(j.error || ("http " + r.status))
  return j
}

async function load() {
  var j = await api("GET", "/games")
  games = j.games
  day = j.today
  render()
}

function el(tag, cls, txt) {
  var e = document.createElement(tag)
  if (cls) e.className = cls
  if (txt !== undefined) e.textContent = txt
  return e
}

function render() {
  var d = new Date(day + "T12:00:00")
  $("date").textContent = d.toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })

  var done = games.filter(function (x) { return x.played }).length
  $("count").textContent = done + "/" + games.length + (done === games.length && games.length ? " 🎉" : "")
  $("fill").style.width = (games.length ? (done / games.length) * 100 : 0) + "%"

  var ul = $("list")
  ul.innerHTML = ""
  $("empty").classList.toggle("hidden", games.length > 0)

  games.forEach(function (x) {
    var li = el("li", x.played ? "done" : "")
    li.dataset.id = x.id
    li.draggable = editing

    li.appendChild(el("span", "handle", "⋮⋮"))

    var cb = el("input")
    cb.type = "checkbox"
    cb.checked = x.played
    cb.title = "Played today"
    cb.onchange = function () { setPlayed(x, cb.checked) }
    li.appendChild(cb)

    li.appendChild(el("span", "emoji", x.emoji || "🎮"))

    var a = el("a", "name", x.name)
    a.href = x.url
    a.target = "_blank"
    a.rel = "noopener"
    // opening it counts as played, uncheck if you bail
    a.onclick = function (e) {
      if (editing) { e.preventDefault(); return }
      if (!x.played) setPlayed(x, true)
    }
    li.appendChild(a)

    if (x.streak > 0) {
      li.appendChild(el("span", "streak" + (x.streak >= 7 ? " hot" : ""), "🔥 " + x.streak))
    }

    var acts = el("span", "acts")
    var eb = el("button", "icon", "✎")
    eb.title = "Edit"
    eb.onclick = function () { startEdit(x) }
    var db = el("button", "icon del", "✕")
    db.title = "Remove"
    db.onclick = function () { remove(x) }
    acts.appendChild(eb)
    acts.appendChild(db)
    li.appendChild(acts)

    ul.appendChild(li)
  })
}

async function setPlayed(x, v) {
  x.played = v
  render() // optimistic, prob fine
  try {
    await api("POST", "/games/" + x.id + "/play", { played: v })
  } catch (err) {
    alert("couldnt save: " + err.message)
  }
  load() // refresh streaks
}

async function remove(x) {
  if (!confirm("Remove " + x.name + "? Its play history goes too.")) return
  await api("DELETE", "/games/" + x.id)
  if (editId === x.id) resetForm()
  load()
}

function startEdit(x) {
  editId = x.id
  $("fEmoji").value = x.emoji
  $("fName").value = x.name
  $("fUrl").value = x.url
  $("formTitle").textContent = "Edit " + x.name
  $("fSubmit").textContent = "Save"
  $("fCancel").classList.remove("hidden")
  $("fName").focus()
}

function resetForm() {
  editId = null
  $("form").reset()
  $("formTitle").textContent = "Add a game"
  $("fSubmit").textContent = "Add"
  $("fCancel").classList.add("hidden")
}

$("form").onsubmit = async function (e) {
  e.preventDefault()
  var body = { emoji: $("fEmoji").value, name: $("fName").value, url: $("fUrl").value }
  try {
    if (editId) await api("PATCH", "/games/" + editId, body)
    else await api("POST", "/games", body)
    resetForm()
    load()
  } catch (err) {
    alert(err.message)
  }
}
$("fCancel").onclick = resetForm

$("editBtn").onclick = function () {
  editing = !editing
  document.body.classList.toggle("editing", editing)
  $("editBtn").classList.toggle("on", editing)
  $("editBtn").textContent = editing ? "Done" : "Edit"
  $("form").classList.toggle("hidden", !editing)
  if (!editing) resetForm()
  render()
}

// drag to reorder (edit mode only)
var dragEl = null
$("list").addEventListener("dragstart", function (e) {
  dragEl = e.target.closest("li")
  if (dragEl) dragEl.classList.add("dragging")
})
$("list").addEventListener("dragover", function (e) {
  e.preventDefault()
  var over = e.target.closest("li")
  if (!dragEl || !over || over === dragEl) return
  var box = over.getBoundingClientRect()
  var after = e.clientY > box.top + box.height / 2
  over.parentNode.insertBefore(dragEl, after ? over.nextSibling : over)
})
$("list").addEventListener("dragend", async function () {
  if (!dragEl) return
  dragEl.classList.remove("dragging")
  dragEl = null
  var ids = Array.from($("list").children).map(function (li) { return Number(li.dataset.id) })
  // console.log("new order " + ids.join(","))
  await api("POST", "/order", { ids: ids })
  load()
})

// tab left open overnight -> refetch so the day rolls over
document.addEventListener("visibilitychange", function () {
  if (!document.hidden) load()
})
setInterval(load, 5 * 60 * 1000)

load()
