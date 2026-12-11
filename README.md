# Drone Sentinel — Agentic AI Security Analyst

A prototype autonomous drone security analyst built in Python and Streamlit. **Drone Sentinel** ingests simulated drone telemetry and frame observations, parses objects and activities using Google Gemini (with a deterministic keyword fallback), indexes every frame in SQLite, evaluates real-time security and safety alert rules, and provides an interactive command-center dashboard with natural-language Q&A.

---

## Feature Specification

### Value to a Property Owner
A docked patrol drone generates continuous visual observations and flight telemetry across multiple perimeter zones. Instead of requiring a human operator to manually watch feeds or scrub logs, Drone Sentinel:
- **Summarizes patrol activity automatically** into plain-language intelligence briefs.
- **Detects and escalates threats immediately** (fire/smoke emergencies, unauthorized access to restricted areas, night-time loitering, low-altitude flight anomalies, and repeat vehicle entries).
- **Makes historical footage searchable** by object, color, location, and timestamp, and answers follow-up questions directly from indexed evidence.

### Key Requirements Implemented
1. **Telemetry & Frame Processing**: Processes timestamped drone frames (`timestamp`, `zone`, `altitude`, `observation`) from a simulated patrol feed ([data.py](data.py)) as well as live user-submitted frames via the dashboard.
2. **Semantic Extraction with Graceful Fallback**: Uses Gemini (`gemini-flash-latest` by default) to extract structured JSON (`category`, `kind`, `color`, `model`, `plate`, `activity`, `emergency`) and automatically falls back to regex-based `keyword_parse` when no API key is configured or an API call fails.
3. **Frame-by-Frame Indexing & Rule-Based Alerting**: Indexes frames, extracted objects, and deduplicated alerts in SQLite (`Monitor` in [core.py](core.py)) and enables structured search plus record-grounded Q&A (`Monitor.ask`).

---

## Architecture & Data Pipeline

```mermaid
flowchart LR
    A["Simulated Feed (data.py)\n+ Live Frame Form (app.py)"] --> B["Monitor.add()"]
    B --> C{"parse()\nGEMINI_API_KEY set?"}
    C -- Yes --> D["Gemini REST API\nStructured JSON Extraction"]
    C -- No / Error --> E["keyword_parse()\nRegex Fallback"]
    D --> F["SQLite Index (core.py)\nframes | objects | alerts"]
    E --> F
    F --> G["Deterministic Alert Rules\nDeduplicated via Monitor.raised"]
    F --> H["Monitor.search() & Monitor.summary()"]
    F --> I["Monitor.ask()\nLLM Tool Selection -> SQLite -> Grounded Answer"]
    G --> J["Streamlit Command Dashboard (app.py)"]
    H --> J
    I --> J
```

### Key Design Choices ([core.py](core.py))
- **Code-Driven Alert Rules over Parser Output**: An LLM (or keyword fallback) extracts structured scene facts, while deterministic Python and SQLite rules decide alert triggers, severities, and deduplication:
  - `Fire or emergency` (`CRITICAL`): Triggered when `emergency` is true (`fire`, `smoke`, or injury).
  - `Restricted area` (`HIGH`): Triggered when a `person` is detected in `Storage Area` or `Server Room`.
  - `Night loitering` (`HIGH`): Triggered when a `person` (tracked by `(color, zone)`) remains present across frames (`<= 300 s` gap) for `>= 120 s` between `22:00` and `05:00`.
  - `Low altitude` (`WARNING`): Triggered when `altitude < 10` m.
  - `Repeat entry` (`INFO`): Triggered when an identified vehicle enters more than once (`activity == "entering"`).
- **Conservative Vehicle Identity Matching**: Vehicles are matched only by license `plate` (`plate <id>`), or—when no plate is visible—by `color` + `model` explicitly tagged as `(probable)` (e.g., `blue ford f150 (probable)`). Generic sightings without a model (such as `white van` or `silver sedan`) are left unidentified (`None`) to avoid false repeat-entry alerts.
- **Record-Grounded Assistant (`Monitor.ask`)**: The LLM selects a query tool (`search` or `alerts`) and filter arguments, Python executes the SQLite query, and the final answer is generated strictly from the retrieved rows.

---

## Dashboard Modules ([app.py](app.py))

- **Overview**: Automated patrol brief (`Monitor.summary()`), KPI cards (frames processed, people detected, vehicles detected, active alerts), parser telemetry (`AI-parsed frames`), recent activity timeline, and Altair object/zone analytics.
- **Live Surveillance**: Tactical frame HUD preview with frame stepper, altitude & zone-anchored sector telemetry readout, sector waypoint overlay, extracted object table, and live frame ingestion form.
- **Object Tracking**: People and vehicle records, entry vs. exit counts, identity tracking (`plate` vs. `probable`), multi-facet filtering, and full appearance history.
- **Security Alerts**: Priority triage (`High` for `CRITICAL`/`HIGH`, `Medium` for `WARNING`, `Low` for `INFO`), filtering by tier/zone/rule, trigger reasons, recommended actions, and linked frame context.
- **Frame Explorer**: Filter indexed frames by object type, color, zone, time range, and observation text using `Monitor.search()`.
- **AI Security Assistant**: Chat interface (`st.chat_message` / `st.chat_input`) with quick investigation prompts, displaying tool calls and supporting SQLite rows alongside every answer.

---

## Project Structure

| File | Purpose |
| --- | --- |
| `app.py` | Redesigned Streamlit command-center dashboard (6-view UI + custom dark theme CSS) |
| `core.py` | `Monitor` SQLite indexer, Gemini/keyword `parse()`, alert rules, `search()`, `summary()`, `ask()` |
| `data.py` | 15 simulated patrol frames (`FRAMES`) spanning `2026-12-11 09:00` to `2026-12-12 00:10` |
| `eval.py` | Benchmark comparing `keyword_parse` vs. Gemini `llm` parsing across 6 test cases |
| `tests.py` | 6 unit tests covering logging, entry counts, alert rules, night loitering, and Q&A |
| `requirements.txt` | Runtime dependencies (`streamlit`, `pandas`) |
| `.streamlit/config.toml` | Dark navy/cyan Streamlit theme configuration |

---

## Local Setup & Usage

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set your Gemini API key** *(optional—without it, the app runs in keyword fallback mode and `AI-parsed frames` will be `0`)*:
   ```powershell
   # PowerShell
   $env:GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
   ```
   ```bash
   # macOS / Linux
   export GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
   ```
   *(Optional)* Override the model with `GEMINI_MODEL` (defaults to `gemini-flash-latest`).

3. **Run the dashboard:**
   ```bash
   streamlit run app.py
   ```

4. **Run the keyword-vs-LLM experiment:**
   ```bash
   python eval.py
   ```

5. **Run tests:**
   ```bash
   pytest tests.py
   ```
   *(If `pytest` is not installed, run the test functions directly with Python:)*
   ```bash
   python -c "import tests; [getattr(tests, f)() for f in dir(tests) if f.startswith('test_')]; print('All tests passed')"
   ```

---

## Deployment (Streamlit Community Cloud)

1. Push this repository to GitHub (never commit `.streamlit/secrets.toml` or `.env`).
2. Go to [share.streamlit.io](https://share.streamlit.io) and create a new app pointing to your repository, branch `main`, and main file `app.py`.
3. Under **Advanced settings → Secrets**, add:
   ```toml
   GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
   ```
4. Deploy and confirm **AI-parsed frames** on the Overview dashboard is greater than `0`.

---

## Scalability & Future Extensions

- **Vision-Language Ingestion**: Replace text-simulated frames with live RTSP/video keyframes sent directly to a multimodal VLM for captioning and structured object extraction.
- **Persistent Storage & Vector Search**: Swap in-memory SQLite (`:memory:`) for PostgreSQL/SQLite-on-disk plus vector embeddings for semantic similarity search across long multi-day patrols.
- **Live MAVLink / Drone SDK Telemetry**: Stream real GPS coordinates, heading, battery state, and gimbal orientation directly from drone telemetry APIs.
