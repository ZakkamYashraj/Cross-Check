# Cross-Check

**Highlight a road-accident claim on any news page and get a verdict backed by official Indian government data, with the source and caveats.**

Built for *Blind Build* (The Fable Club, VIT Chennai, 20 Dec 2026).
Brief drawn: **India road accidents** (dataset) · **Local journalist** (user) · **Browser extension** (format).

## The user
A city-beat journalist who needs a story by evening and facts that hold up. Road-safety numbers are quoted everywhere and are often wrong, rounded, or from a different source or year.

## How it works
```
highlight text -> right-click "Cross-Check this claim"
  -> extension side panel -> local FastAPI backend
       1. LLM parses the sentence into a structured claim (place, metric, year, direction, number)
          (rule-based fallback if no API key / no internet)
       2. Code looks the numbers up in the MoRTH / NCRB tables
       3. Code computes the verdict: supported / partly supported / not supported / not covered
  -> panel shows verdict, exact figures, quotable line, source, caveats
```
**The LLM never produces numbers or verdicts.** Numbers come from the tables; if the data cannot answer the claim, the tool says "not covered" instead of guessing.

## Built for slow internet (Snowball twist: 2G)
Numbers and verdicts are computed on the journalist's laptop from local tables, so Cross-Check works on 2G or with no connection at all. Only the optional AI parser and voice use the internet; on a slow link they switch to offline equivalents (rules parser, browser voice). Details: [`docs/twist-and-format.md`](docs/twist-and-format.md).

## Features
- Trend claims ("deaths rose in 2019 vs 2018") and number claims ("1,252 deaths in 2019")
- States, UTs and 50+ cities incl. Chennai; Tamil Nadu series from 1993
- Cross-source warnings (MoRTH vs NCRB vs revised reports disagree)
- Honest limits: no streets/localities, no "this year", data ends 2018-2023 depending on table

## Run it (about 5 minutes)
Needs **Python 3.10 or newer** and Google Chrome. Keep the server window open while you use the extension.

**Windows (PowerShell)**
```powershell
git clone https://github.com/ZakkamYashraj/Cross-Check.git
cd Cross-Check\backend
python -m pip install -r requirements.txt
copy ..\.env.example ..\.env        # optional: ANTHROPIC_API_KEY or GEMINI_API_KEY, ELEVENLABS_API_KEY
python -m uvicorn app.main:app --port 8000
```
**macOS / Linux**
```bash
git clone https://github.com/ZakkamYashraj/Cross-Check.git && cd Cross-Check/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env            # optional: ANTHROPIC_API_KEY or GEMINI_API_KEY, ELEVENLABS_API_KEY
python -m uvicorn app.main:app --port 8000
```
Check it: open http://localhost:8000/health. Run the tests with `python -m pytest`.

Load the extension: open `chrome://extensions` -> turn on **Developer mode** -> **Load unpacked** -> choose the `extension/` folder.
Then highlight a sentence or paragraph on any news page, right-click, **Cross-Check this claim**. Set "Your beat" in the panel (default: Chennai) for articles that say "the city".

## Tech stack
Chrome extension (Manifest V3, side panel) · Python, FastAPI, pandas · Claude (Anthropic) or Gemini (free tier) for claim parsing (optional, time-boxed) · ElevenLabs text-to-speech (optional) · pytest

## Dataset credit and licence
Official statistics from the Ministry of Road Transport & Highways (MoRTH, *Road Accidents in India*) and the National Crime Records Bureau (NCRB, *Accidental Deaths & Suicides in India*), released under the **Government Open Data License - India (GODL-India)**. Tables were supplied by the Blind Build organisers (reshaped from public Kaggle copies); see [`data/DATASET_README.md`](data/DATASET_README.md) for the full source list and column notes. Code is MIT-licensed (see `LICENSE`).

## Insights from the data
Six findings a Chennai journalist could use, computed from the dataset: [`docs/insights.md`](docs/insights.md).

## How the twist and format shaped the design
See [`docs/twist-and-format.md`](docs/twist-and-format.md).

## Limitations
- **Counts, not crashes.** India publishes aggregated tables, so claims about a street, suburb or road (Anna Salai, OMR, Velachery) are answered "not covered", never with the city total.
- **Old city data.** City figures stop at 2019; state accident totals reach 2023. "Last year" claims are explained, not guessed.
- **Two agencies disagree.** MoRTH and NCRB count differently, and MoRTH revised 2019-20 in its 2023 report. Cross-Check uses the figure first published as the main source and shows the others.
- **Breakdowns stop at state level.** Cause, violation, weather and road-user tables exist for states and India only; Chennai claims on those get Tamil Nadu context, clearly labelled.
- **Not checked yet:** comparisons between two places ("Delhi had more deaths than Chennai"), "deaths per 100 accidents" rates, time-of-day claims, and trends that state both endpoints ("fell to 1,100 from 1,260").
- **Official counts are a floor.** Survey-based estimates put road deaths well above the official figures, so a "supported" verdict means "matches the official record", not "the true number".

## Next steps
1. **No Python server:** bundle the tables (about 300 KB compressed) and the verdict code inside the extension, so it installs in one click and works fully offline.
2. **On-device AI parser:** use Chrome's built-in model (Gemini Nano, Prompt API) as an offline replacement for the cloud LLM, keeping the rules parser as the fallback.
3. **Newer and finer data:** add data.gov.in releases for 2021 onwards and push for district-level iRAD/eDAR aggregates, so locality claims stop being "not covered".
4. **More claim types:** two-place comparisons, per-100 fatality rates and time-of-day shares, all computable from tables we already have.
5. **Newsroom output:** Tamil and Telugu read-outs, ClaimReview/JSON export for a newsroom CMS, and an Edge/Firefox build.

## Team
Zakkam Yashraj ([@ZakkamYashraj](https://github.com/ZakkamYashraj)) - solo.

## Demo
![Cross-Check checking a news paragraph](docs/demo.png)

*Full mode: a real DT Next paragraph checked claim by claim. The first card catches the article's 69,064 against the official 67,228.*

![Low-bandwidth mode: verdicts computed on the laptop with no internet](docs/demo-low-bandwidth.png)

*Low-bandwidth mode (the 2G twist): the same checks run entirely on the laptop, with zero bytes of internet.*
