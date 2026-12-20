from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv()

from .data import known_places, load_series  # noqa: E402
from .parser import parse_claim  # noqa: E402
from .verdict import check  # noqa: E402

app = FastAPI(title="Cross-Check API")
# Local-only tool: the extension calls this from a chrome-extension:// origin.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class CheckRequest(BaseModel):
    text: str


@app.get("/health")
def health():
    df = load_series()
    return {"ok": True, "rows": len(df), "places": len(known_places())}


@app.post("/check")
def check_claim(req: CheckRequest):
    claim, parser_used = parse_claim(req.text)
    result = check(claim)
    result["parser"] = parser_used
    return result
