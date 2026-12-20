# How the twist and format shaped the design

## Format: browser extension
A city journalist verifies numbers while reading other outlets' reports or drafting their own story in the browser. A separate dashboard or chatbot means leaving the page, searching, and copying numbers back. An extension puts the check where the claim already is:

- **Select, right-click, verdict.** No retyping; the exact wording of the claim is what gets checked.
- **Side panel, not a pop-up.** The article stays visible next to the verdict, so the journalist can compare line by line.
- **Paragraph-level checking.** News text packs several figures into one paragraph, so the panel splits it and gives one card per claim.
- **"Your beat" setting.** Local reporting says "the city" rather than naming it; the panel remembers the journalist's city instead of guessing all-India.
- **Local backend.** Data and verdict logic run on the journalist's own machine; the API key never sits in extension code.

## Snowball twist
**Twist drawn: "Slow internet only. Must work on 2G-level speeds."**

### Why this twist is personal
This project was built and demoed from a train, on a patchy mobile connection. That is the same situation as a reporter filing from a bus, a district court, or a hospital corridor in Tamil Nadu: the story is due, and the signal is not. Cross-Check had to give a trustworthy answer in that moment, not after the network came back.

### The decision
A journalist on deadline cannot wait 30 seconds for a verdict on a weak mobile connection. So we split the product by what needs the internet:

| Step | Needs internet? | On 2G |
|---|---|---|
| Reading the highlighted text (extension) | No | Works |
| Looking up MoRTH / NCRB numbers (local CSVs) | No | Works |
| Computing the verdict (deterministic code) | No | Works |
| Turning text into structured claims (LLM) | Yes | Replaced by the local rules parser |
| Reading the verdict aloud (ElevenLabs) | Yes | Replaced by the browser's offline voice |

The facts never depended on the network. Only the two "nice to have" layers did, and both have an offline twin.

### What we built because of it
- **Connection mode in the panel: Auto / Low bandwidth / Full.** Auto reads Chrome's `navigator.connection` (effective type, downlink, data saver) and switches to low-bandwidth mode on 2G or 3G. The panel says which mode is on and why.
- **Low-bandwidth mode uses zero bytes of internet.** Claims are parsed by rules and checked against local tables. A test enforces this.
- **Time-boxed AI.** In full mode the LLM call has a 4-second limit and no retries. If it is slow or fails, the check falls back to rules and the backend stays offline for 2 minutes, so the next claim does not wait again.
- **Small requests.** The LLM prompt lists only the place names found in the text (not all 90), and the reply is capped at 700 tokens.
- **Caching.** A text the AI has already parsed is answered from a local cache; a verdict already spoken is replayed from disk.
- **Lighter voice.** ElevenLabs audio is requested at 32 kbps mono (about a quarter of the default size). In low-bandwidth mode the browser voice is used instead.
- **No remote assets.** The extension loads no fonts, scripts or images from the web.
- **Visible cost.** Every check ends with a line such as "Checked in 58 ms with the rules parser on this laptop. Internet used: 0 bytes."

### What changed since Round 1
Round 1 already kept data and verdicts local. The twist turned that into an explicit design rule: the internet may improve the answer, but it is never required for one. We added the connection modes, the time limit and back-off, the cache, the trimmed prompt, the low-bitrate voice, and the per-check internet counter.

### How to demo it
In the side panel, open Chrome DevTools (right-click the panel, Inspect), go to **Network**, choose a slow throttling preset, and set Connection mode to Auto, or simply pick **Low bandwidth**. Check a paragraph: verdicts appear instantly and the footer shows 0 bytes of internet used.
