const API = "http://localhost:8000";
const $ = (id) => document.getElementById(id);
const LABEL = { supported: "SUPPORTED", partly_supported: "PARTLY SUPPORTED", not_supported: "NOT SUPPORTED", not_covered: "NOT COVERED BY DATA", info: "DATA" };

async function check(text) {
  $("err").hidden = true;
  try {
    const res = await fetch(`${API}/check`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }) });
    render(await res.json());
  } catch (e) {
    $("out").hidden = true;
    $("err").hidden = false;
    $("err").textContent = "Cannot reach the local backend. Start it: uvicorn app.main:app --port 8000";
  }
}

function render(r) {
  $("out").hidden = false;
  $("badge").textContent = LABEL[r.verdict] || r.verdict;
  $("badge").className = r.verdict;
  $("headline").textContent = r.headline;
  $("nums").replaceChildren(...(r.numbers || []).map((n) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${n.year}</td><td>${n.value.toLocaleString("en-IN")}</td>`;
    return tr;
  }));
  $("quote").textContent = r.quotable || "";
  $("quote").hidden = !r.quotable;
  $("src").textContent = r.source ? `Source: ${r.source}` : "";
  $("cav").replaceChildren(...(r.caveats || []).map((c) => Object.assign(document.createElement("li"), { textContent: c })));
}

$("go").onclick = () => $("claim").value.trim() && check($("claim").value.trim());

async function pickUp() {
  const { claim } = await chrome.storage.session.get("claim");
  if (claim) { $("claim").value = claim; check(claim); }
}
chrome.storage.onChanged.addListener((c, area) => { if (area === "session" && c.claim) pickUp(); });
pickUp();
