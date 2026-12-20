import time

from dotenv import load_dotenv
from fastapi import FastAPI, Response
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
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class CheckRequest(BaseModel):
    text: str
    default_place: str | None = None  # the journalist's beat, used when the text names no place
    mode: str = "auto"                 # "low_bandwidth" = no internet at all (2G twist)


@app.get("/health")
def health():
    df = load_series()
    return {"ok": True, "rows": len(df), "places": len(known_places())}


@app.post("/check")
def check_claim(req: CheckRequest):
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
    text = spoken_text(req.result)
    audio = None if req.mode == "low_bandwidth" else synthesize(text)
    if audio:
        return Response(content=audio, media_type="audio/mpeg", headers={"X-Voice": "elevenlabs"})
    return Response(status_code=204, headers={"X-Voice": "browser", "X-Script": text.encode("ascii", "ignore").decode()})
