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
copy ..\.env.example ..\.env        # optional: ANTHROPIC_API_KEY, ELEVENLABS_API_KEY
python -m uvicorn app.main:app --port 8000
```
**macOS / Linux**
```bash
git clone https://github.com/ZakkamYashraj/Cross-Check.git && cd Cross-Check/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env            # optional: ANTHROPIC_API_KEY, ELEVENLABS_API_KEY
python -m uvicorn app.main:app --port 8000
```
Check it: open http://localhost:8000/health. Run the tests with `python -m pytest`.

Load the extension: open `chrome://extensions` -> turn on **Developer mode** -> **Load unpacked** -> choose the `extension/` folder.
Then highlight a sentence or paragraph on any news page, right-click, **Cross-Check this claim**. Set "Your beat" in the panel (default: Chennai) for articles that say "the city".

## Tech stack
Chrome extension (Manifest V3, side panel) · Python, FastAPI, pandas · Anthropic API for claim parsing (optional, time-boxed) · ElevenLabs text-to-speech (optional) · pytest

## Dataset credit and licence
Official statistics from the Ministry of Road Transport & Highways (MoRTH, *Road Accidents in India*) and the National Crime Records Bureau (NCRB, *Accidental Deaths & Suicides in India*), released under the **Government Open Data License - India (GODL-India)**. Tables were supplied by the Blind Build organisers (reshaped from public Kaggle copies); see [`data/DATASET_README.md`](data/DATASET_README.md) for the full source list and column notes. Code is MIT-licensed (see `LICENSE`).

## Insights from the data
Six findings a Chennai journalist could use, computed from the dataset: [`docs/insights.md`](docs/insights.md).

## How the twist and format shaped the design
See [`docs/twist-and-format.md`](docs/twist-and-format.md).

## Limitations
India publishes counts, not individual crashes, so claims about specific roads, areas or recent months cannot be verified. Some years differ between sources; the tool shows both.

## Team
Zakkam Yashraj ([@ZakkamYashraj](https://github.com/ZakkamYashraj)) - solo.

## Demo
![Cross-Check checking a news paragraph](docs/demo.png)
