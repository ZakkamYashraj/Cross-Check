const API = "http://localhost:8000";
const $ = (id) => document.getElementById(id);
const LABEL = { supported: "SUPPORTED", partly_supported: "PARTLY SUPPORTED", not_supported: "NOT SUPPORTED", not_covered: "NOT COVERED BY DATA", info: "DATA" };

async function check(text) {
  $("err").hidden = true;
  try {
    const res = await fetch(`${API}/check`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, default_place: $("place").value.trim() || null }) });
    render(await res.json());
  } catch (e) {
    $("out").hidden = true;
    $("err").hidden = false;
    $("err").textContent = "Cannot reach the local backend. Start it: uvicorn app.main:app --port 8000";
  }
}

function card(r) {
  const el = document.createElement("article");
  el.className = "card";
  const badge = Object.assign(document.createElement("span"), { className: `badge ${r.verdict}`, textContent: LABEL[r.verdict] || r.verdict });
  const clause = Object.assign(document.createElement("p"), { className: "clause", textContent: r.clause || "" });
  const h = Object.assign(document.createElement("h2"), { textContent: r.headline });
  el.append(badge, clause, h);
  if ((r.numbers || []).length) {
    const t = document.createElement("table");
    t.replaceChildren(...r.numbers.map((n) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `<td>${n.year}</td><td>${n.value.toLocaleString("en-IN")}</td>`;
      return tr;
    }));
    el.append(t);
  }
  if (r.quotable) el.append(Object.assign(document.createElement("blockquote"), { textContent: r.quotable }));
  if (r.source) el.append(Object.assign(document.createElement("p"), { className: "src", textContent: `Source: ${r.source}` }));
  if ((r.caveats || []).length) {
    const ul = document.createElement("ul");
    ul.replaceChildren(...r.caveats.map((c) => Object.assign(document.createElement("li"), { textContent: c })));
    el.append(ul);
  }
  return el;
}

function render(data) {
  const out = $("out");
  out.hidden = false;
  const results = data.results || [];
  const summary = Object.assign(document.createElement("p"), {
    className: "summary",
    textContent: results.length ? `${results.length} claim${results.length > 1 ? "s" : ""} found` : "No checkable road-accident claim found in this text.",
  });
  out.replaceChildren(summary, ...results.map(card));
}

function showErr(msg) {
  $("err").hidden = false;
  $("err").textContent = msg;
}

$("grab").onclick = async () => {
  $("err").hidden = true;
  try {
    const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => String(window.getSelection() || ""),
    });
    const text = (result || "").trim();
    if (!text) return showErr("Nothing is highlighted on the page. Highlight some text first.");
    $("claim").value = text;
    check(text);
  } catch (e) {
    showErr("Chrome will not let the extension read this page. Copy the text and paste it in the box instead.");
  }
};

chrome.storage.local.get("place").then(({ place }) => { if (place) $("place").value = place; });
$("place").addEventListener("change", () => chrome.storage.local.set({ place: $("place").value.trim() }));

$("go").onclick = () => $("claim").value.trim() && check($("claim").value.trim());

async function pickUp() {
  const { claim } = await chrome.storage.session.get("claim");
  if (claim) { $("claim").value = claim; check(claim); }
}
chrome.storage.onChanged.addListener((c, area) => { if (area === "session" && c.claim) pickUp(); });
pickUp();
