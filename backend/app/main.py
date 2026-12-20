import time

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from pydantic import BaseModel

load_dotenv()

from .data import known_places, load_series  # noqa: E402
from .parser import parse_claims  # noqa: E402
from .verdict import check  # noqa: E402
from .voice import spoken_text, synthesize  # noqa: E402

app = FastAPI(title="Cross-Check API")
# Local-only tool: the extension calls this from a chrome-extension:// origin.
app.add_middleware(GZipMiddleware, minimum_size=500)
# Only the Chrome extension (and local tools) may call this backend. A random website the journalist
# visits cannot use it, so it cannot burn the ElevenLabs credits or flood the machine.
app.add_middleware(CORSMiddleware, allow_origin_regex=r"^chrome-extension://[a-p]{32}$",
                   allow_methods=["POST", "GET"], allow_headers=["Content-Type"], expose_headers=["X-Voice", "X-Script"])
MAX_TEXT = 20_000  # characters; about 8 pages of news copy


class CheckRequest(BaseModel):
    text: str
    default_place: str | None = None  # the journalist's beat, used when the text names no place
    mode: str = "auto"                 # "low_bandwidth" = no internet at all (2G twist)


@app.get("/health")
def health():
    df = load_series()
    return {"ok": True, "rows": len(df), "places": len(known_places())}


@app.middleware("http")
async def block_websites(request: Request, call_next):
    origin = request.headers.get("origin", "")
    if origin and not origin.startswith("chrome-extension://"):
        return Response("Only the Cross-Check extension may use this server.", status_code=403)
    return await call_next(request)


@app.post("/check")
def check_claim(req: CheckRequest):
    if len(req.text) > MAX_TEXT:
        raise HTTPException(413, f"Text too long: select at most {MAX_TEXT:,} characters.")
    if req.mode not in ("auto", "full", "low_bandwidth"):
        req.mode = "low_bandwidth"
    t0 = time.time()
    claims, parser_used, net = parse_claims(req.text, req.default_place, req.mode)
    results = []
    for claim in claims:
        r = check(claim)
        r["clause"] = claim.get("clause", "")
        if claim.get("place_assumed"):
            note = f"Place not named in the text; assumed {claim['place']} (your default place)."
            if note not in r["caveats"]:
                r["caveats"] = [note] + r["caveats"]
        results.append(r)
    net["total_ms"] = int((time.time() - t0) * 1000)
    return {"parser": parser_used, "mode": req.mode, "network": net, "results": results}


class SpeakRequest(BaseModel):
    result: dict
    mode: str = "auto"


@app.post("/speak")
def speak(req: SpeakRequest):
    """MP3 from ElevenLabs. 204 + the script in a header means: use the browser's own voice instead."""
    r = req.result
    clean = {k: str(r.get(k) or "") for k in ("verdict", "headline", "quotable", "source")}
    cav = r.get("caveats")
    clean["caveats"] = [str(c) for c in cav if c is not None][:3] if isinstance(cav, list) else []
    text = spoken_text(clean)
    audio = None if req.mode == "low_bandwidth" else synthesize(text)
    if audio:
        return Response(content=audio, media_type="audio/mpeg", headers={"X-Voice": "elevenlabs"})
    return Response(status_code=204, headers={"X-Voice": "browser", "X-Script": " ".join(text.encode("ascii", "ignore").decode().split())[:900]})
