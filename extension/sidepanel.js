const API = "http://localhost:8000";
const $ = (id) => document.getElementById(id);
const LABEL = { supported: "SUPPORTED", partly_supported: "PARTLY SUPPORTED", not_supported: "NOT SUPPORTED", not_covered: "NOT COVERED BY DATA", info: "FIGURE ONLY" };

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
  const ai = n.provider === "gemini" ? "AI parser (Gemini)" : n.provider === "anthropic" ? "AI parser (Claude)" : "AI parser";
  const how = { rules: "rules parser on this laptop", cache: "cached AI parse", llm: ai }[data.parser] || data.parser;
  // What the internet-dependent parts would cost on 2G (~35 kbps), shown so the trade-off is visible.
  const TWO_G = 35000 / 8;  // bytes per second
  const aiBytes = used || (data._textBytes || 0) + 1600;
  const voiceBytes = 48000;  // ~12 s of 32 kbps speech
  const secs = (b) => Math.max(1, Math.round(b / TWO_G));
  const why = n.error ? ` (AI parser ${n.error}, so it fell back to the rules parser)` : "";
  const mode = data.mode === "low_bandwidth" ? "Low-bandwidth mode" : "Full mode";
  const line = `${mode}: checked in ${n.total_ms ?? "?"} ms with the ${how}${why}. Internet used: ${used ? kb(used) : "0 bytes"}.`;
  if (data.mode === "low_bandwidth" || !used) {
    return `${line} On 2G, the AI parser would add ~${kb(aiBytes)} (~${secs(aiBytes)} s) and one ElevenLabs read-out ~${kb(voiceBytes)} (~${secs(voiceBytes)} s).`;
  }
  return `${line} That is ~${secs(used)} s on a 2G connection.`;
}

async function check(text) {
  $("err").hidden = true;
  showNet();  // decide the mode once, at the moment of the check, so the banner and the request agree
  try {
    const res = await fetch(`${API}/check`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, default_place: $("place").value.trim() || null, mode: effectiveMode() }) });
    if (!res.ok) {
      const msg = res.status === 413 ? "That selection is too long. Select one or two paragraphs."
        : `The Cross-Check server had a problem (error ${res.status}). Restart it and try again.`;
      $("out").hidden = true;
      return showErr(msg);
    }
    render(await res.json(), text);
  } catch (e) {
    $("out").hidden = true;
    showErr("Cannot reach the Cross-Check server. Open PowerShell in the Cross-Check\\backend folder and run: python -m uvicorn app.main:app --port 8000 (keep that window open).");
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
  // Prefer a voice installed on this computer: cloud voices need the internet, which defeats the 2G mode.
  const voices = speechSynthesis.getVoices().filter((v) => v.localService && v.lang.startsWith("en"));
  const local = voices.find((v) => v.lang === "en-IN") || voices[0];
  if (local) u.voice = local;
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
      const a = Object.assign(document.createElement("td"), { textContent: String(n.year) });
      const b = Object.assign(document.createElement("td"), { textContent: Number(n.value).toLocaleString("en-IN") });
      tr.append(a, b);
      return tr;
    }));
    el.append(t);
  }
  if (r.quotable) {
    el.append(Object.assign(document.createElement("blockquote"), { textContent: r.quotable }));
    const copy = Object.assign(document.createElement("button"), { className: "copy", textContent: "Copy for story" });
    copy.onclick = async () => {
      // One clean sentence with the full report name, e.g.
      // "Chennai recorded 1,252 road deaths in 2019, according to NCRB, Accidental Deaths & Suicides in India 2019."
      const base = r.quotable.replace(/,?\s*according to [^.]*\.?\s*$/i, "");
      const text = r.citation ? `${base}, according to ${r.citation}.` : r.quotable;
      try {
        await navigator.clipboard.writeText(text);
        copy.textContent = "Copied";
      } catch (e) { copy.textContent = "Select the text above to copy"; }
      setTimeout(() => { copy.textContent = "Copy for story"; }, 2000);
    };
    el.append(copy);
  }
  if (r.source) el.append(Object.assign(document.createElement("p"), { className: "src", textContent: `Source: ${r.source}` }));
  if ((r.caveats || []).length) {
    const ul = document.createElement("ul");
    ul.replaceChildren(...r.caveats.map((c) => Object.assign(document.createElement("li"), { textContent: c })));
    el.append(ul);
  }
  return el;
}

function render(data, text = "") {
  const out = $("out");
  out.hidden = false;
  const results = data.results || [];
  const summary = Object.assign(document.createElement("p"), {
    className: "summary",
    textContent: results.length ? `${results.length} claim${results.length > 1 ? "s" : ""} found`
      : "No claim to check found. Try a place, what was counted, a year and a number, for example: "
        + "\"Chennai recorded 1,252 road deaths in 2019\". Comparing or ranking places is not supported yet.",
  });
  data._textBytes = new Blob([text]).size;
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
    showErr("Chrome only lets the extension read a page right after you open the panel from it. Use right-click > Cross-Check this claim, or paste the text in the box.");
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
