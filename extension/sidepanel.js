const API = "http://localhost:8000";
const $ = (id) => document.getElementById(id);
const LABEL = { supported: "SUPPORTED", partly_supported: "PARTLY SUPPORTED", not_supported: "NOT SUPPORTED", not_covered: "NOT COVERED BY DATA", info: "DATA" };

// ---- Snowball twist: slow internet only (2G) ----------------------------------------
// The data and verdict engine run on this laptop. Only the AI parser and the voice use the
// internet, so on a slow link we switch them off and say so, instead of making the journalist wait.
function isSlowNetwork() {
  const c = navigator.connection;
  if (!c) return false;
  return c.saveData || ["slow-2g", "2g", "3g"].includes(c.effectiveType) || (c.downlink && c.downlink < 0.7);
}

function effectiveMode() {
  const m = $("mode").value;
  if (m !== "auto") return m;
  return isSlowNetwork() ? "low_bandwidth" : "full";
}

function showNet() {
  const c = navigator.connection;
  const kind = c ? `${c.effectiveType || "?"}${c.downlink ? `, ~${c.downlink} Mbps` : ""}` : "unknown";
  const low = effectiveMode() === "low_bandwidth";
  $("net").className = "net " + (low ? "low" : "full");
  $("net").textContent = low
    ? `Network: ${kind}. Low-bandwidth mode: claims are checked on this laptop, no internet used.`
    : `Network: ${kind}. Full mode: AI parser and voice may use the internet (4 s limit, then offline).`;
}

function kb(n) { return n < 1024 ? `${n} B` : `${(n / 1024).toFixed(1)} KB`; }

function netLine(data) {
  const n = data.network || {};
  const used = (n.bytes_sent || 0) + (n.bytes_received || 0);
  const how = { rules: "rules parser on this laptop", cache: "cached AI parse", llm: "AI parser" }[data.parser] || data.parser;
  return `Checked in ${n.total_ms ?? "?"} ms with the ${how}. Internet used: ${used ? kb(used) : "0 bytes"}.`;
}

async function check(text) {
  $("err").hidden = true;
  try {
    const res = await fetch(`${API}/check`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, default_place: $("place").value.trim() || null, mode: effectiveMode() }) });
    render(await res.json());
  } catch (e) {
    $("out").hidden = true;
    $("err").hidden = false;
    $("err").textContent = "Cannot reach the local backend. Start it: uvicorn app.main:app --port 8000";
  }
}

let player = null;

async function speak(r, btn) {
  if (player) { player.pause(); player = null; }
  speechSynthesis.cancel();
  btn.textContent = "Loading...";
  try {
    const res = await fetch(`${API}/speak`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ result: r, mode: effectiveMode() }) });
    if (res.status === 200) {
      player = new Audio(URL.createObjectURL(await res.blob()));
      player.onended = () => { btn.textContent = "Listen"; };
      btn.textContent = "Playing (ElevenLabs)";
      await player.play();
      return;
    }
    browserVoice(res.headers.get("X-Script") || `${r.headline}. ${r.quotable || ""}`, btn);
  } catch (e) {
    browserVoice(`${r.headline}. ${r.quotable || ""}`, btn);  // backend unreachable: still read it out
  }
}

function browserVoice(text, btn) {
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "en-IN";
  u.onend = () => { btn.textContent = "Listen"; };
  btn.textContent = "Playing (offline voice)";
  speechSynthesis.speak(u);
}

function card(r) {
  const el = document.createElement("article");
  el.className = "card";
  const badge = Object.assign(document.createElement("span"), { className: `badge ${r.verdict}`, textContent: LABEL[r.verdict] || r.verdict });
  const clause = Object.assign(document.createElement("p"), { className: "clause", textContent: r.clause || "" });
  const h = Object.assign(document.createElement("h2"), { textContent: r.headline });
  const listen = Object.assign(document.createElement("button"), { className: "listen", textContent: "Listen" });
  listen.onclick = () => speak(r, listen);
  el.append(badge, listen, clause, h);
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
  const foot = Object.assign(document.createElement("p"), { className: "netline", textContent: netLine(data) });
  out.replaceChildren(summary, ...results.map(card), foot);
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

chrome.storage.local.get("mode").then(({ mode }) => { if (mode) $("mode").value = mode; showNet(); });
$("mode").addEventListener("change", () => { chrome.storage.local.set({ mode: $("mode").value }); showNet(); });
if (navigator.connection) navigator.connection.addEventListener("change", showNet);
showNet();

$("go").onclick = () => $("claim").value.trim() && check($("claim").value.trim());

async function pickUp() {
  const { claim } = await chrome.storage.session.get("claim");
  if (claim) { $("claim").value = claim; check(claim); }
}
chrome.storage.onChanged.addListener((c, area) => { if (area === "session" && c.claim) pickUp(); });
pickUp();
