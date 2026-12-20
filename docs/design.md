# Design plan (Round 1)

**User:** local journalist on deadline who needs facts that hold up.
**Core idea:** check a claim in place, on the page, against official tables.

## Principles
1. LLM parses; code computes. No model-generated numbers.
2. Say "not covered" rather than bluff.
3. Show the source and any disagreement between sources.

## Components
- `extension/`: context-menu + side panel (Manifest V3)
- `backend/app/parser.py`: claim -> structured JSON (LLM with rule fallback)
- `backend/app/data.py`: all CSVs -> one tidy series table (place, year, metric, value, source)
- `backend/app/verdict.py`: deterministic verdict engine

## Hardest challenge
Data is aggregated counts only; journalists make specific claims. The engine must decide whether the dataset can answer at all.

## Next
- Insight view: Chennai by junction type / time of day
- Voice read-out of verdicts (ElevenLabs), with text fallback
- Twist handling (revealed 12:30)
