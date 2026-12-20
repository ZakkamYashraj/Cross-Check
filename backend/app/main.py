from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv()

from .data import known_places, load_series  # noqa: E402
from .parser import parse_claims  # noqa: E402
from .verdict import check  # noqa: E402

app = FastAPI(title="Cross-Check API")
# Local-only tool: the extension calls this from a chrome-extension:// origin.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class CheckRequest(BaseModel):
    text: str
    default_place: str | None = None  # the journalist's beat, used when the text names no place


@app.get("/health")
def health():
    df = load_series()
    return {"ok": True, "rows": len(df), "places": len(known_places())}


@app.post("/check")
def check_claim(req: CheckRequest):
    claims, parser_used = parse_claims(req.text, req.default_place)
    results = []
    for claim in claims:
        r = check(claim)
        r["clause"] = claim.get("clause", "")
        if claim.get("place_assumed"):
            note = f"Place not named in the text; assumed {claim['place']} (your default place)."
            if note not in r["caveats"]:
                r["caveats"] = [note] + r["caveats"]
        results.append(r)
    return {"parser": parser_used, "results": results}
