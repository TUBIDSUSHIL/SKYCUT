# StyleCut

Edit raw talking-head footage in the style of reference videos. You give it references (video links, a YouTube channel, or files), the raw footage, optional separate audio, and the script. It learns the editing style, writes an editing brief and an exact edit plan, and renders the video. **Every step stops for your review and approval.**

```
1 References ──► 2 Style profile ──► 3 Footage & script ──► 4 Brief & plan ──► 5 Render
   links/channel     (you edit + approve)   video, audio, script     (you edit + approve)    MP4
```

## What each step does

| Step | Runs | You get | You control |
|---|---|---|---|
| 1. References | yt-dlp download (≤720p), a frame every 4 s plus one after every scene cut, 3×3 timestamped contact sheets, captions | Contact sheets per video | Add/remove videos, include/exclude each one |
| 2. Style profile | OpenAI vision model reads the sheets → notes per video → one `StyleProfile` | Colours, fonts, zoom style, captions, grade, audio settings, pacing, and the graphic elements with timestamps back to the source | Every field, add/remove elements, raw JSON. Approve to continue |
| 3. Footage & script | Whisper word timings on the raw audio | Transcript | Script, notes (facts and numbers the edit may use), the face point zooms centre on |
| 4. Brief & plan | OpenAI writes an `EditPlan` + a markdown brief; the server validates it (snaps to words, clamps, no overlaps, minimum hold) | Editing brief, timeline, graphics table, camera keys, flags | Every graphic's timing and params, camera keys, captions, brief text; preview any moment as a still; regenerate with instructions. Approve to continue |
| 5. Render | Voice clean-up → graphics (Playwright) → smooth zooms + grade (OpenCV/ffmpeg) → captions + composite | MP4 | Re-render after any change |

Numbers only go on screen if they are in the script, transcript or notes. If a graphic needs data you have not given, the plan flags it instead.

## Quick start (Docker)

```bash
cp .env.example .env        # set OPENAI_API_KEY and SECRET_KEY
docker compose up -d --build
open http://localhost:8000          # landing page
open http://localhost:8000/app      # the app
```

Three containers: `web` (FastAPI + the web app), `worker` (downloads, analysis, transcription, rendering) and `redis` (job queue). Files live in the `data` volume.

### Hosting

Any Linux server with Docker works (4+ CPU cores, 8 GB RAM recommended; rendering is CPU-bound, roughly 3–4 minutes per minute of 1080p on 4 cores). Put it behind a reverse proxy with HTTPS and raise the upload limit, for example Caddy:

```
stylecut.yourdomain.com {
    request_body { max_size 4GB }
    reverse_proxy localhost:8000
}
```

Set `BASE_URL` to the https address (enables secure cookies) and `ALLOW_SIGNUP=false` once your team has accounts. Scale renders with `docker compose up -d --scale worker=2`. For Postgres, set `DATABASE_URL`.

## Local development (no Docker)

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt && playwright install chromium
# needs ffmpeg on PATH, and the Poppins font installed for captions/graphics
LLM_PROVIDER=fake TRANSCRIBE_PROVIDER=fake uvicorn app.main:app --reload
```

Without `REDIS_URL`, jobs run in a background thread inside the web process. `LLM_PROVIDER=fake` and `TRANSCRIBE_PROVIDER=fake` let you click through the whole flow with no API key.

Tests: `pytest -q` (end-to-end flow with the fake model, plus unit tests).

## Render a plan from the command line

```bash
python scripts/render_plan.py examples/c14_plan.json raw.mp4 out.mp4            # full render
python scripts/render_plan.py examples/c14_plan.json raw.mp4 out.mp4 --stills 6,20,33   # preview stills
```

`examples/c14_plan.json` is the one-minute hook edit for Chris Vermeulen's "Buy the S&P 500 and Forget It?" (side chart, two text cards, icon tags, smooth zooms, text-only captions). `examples/session_scripts/` holds the original one-off scripts that edit was first made with; `app/render/` is the same work turned into a reusable engine.

## How it is built

```
app/
  main.py            FastAPI app: / landing, /app web app, /api
  routes/api.py      REST API (auth, projects, references, style, inputs, plan, preview, render, jobs, files)
  schemas.py         StyleProfile and EditPlan: the two documents users review and edit
  db.py              SQLModel tables: User, Project, Reference, Job, Render
  jobs.py, tasks.py  job queue (RQ or thread) and job bodies
  services/
    youtube.py       channel listing + downloads (yt-dlp)
    frames.py        frame sampling, scene detection, contact sheets
    transcribe.py    Whisper word timings; .vtt parsing for references
    llm.py           OpenAI Responses API wrapper (images + JSON), fake provider for tests
    style.py         references → notes → StyleProfile
    planner.py       StyleProfile + transcript + script → EditPlan, then validation
    catalog.py       template catalog fed to the model (read from template headers)
  render/
    pipeline.py      full render + preview stills
    camera.py        eased zooms, side shifts, cuts (sub-pixel warp)
    grade.py         colour grade filter
    audio.py         hum notches, denoise, gate, EQ, de-ess, compression, linear gain to −14 LUFS
    captions.py      word-timed ASS captions (text only or boxed)
    graphics.py      renders HTML templates to PNG frames
    templates/       kinetic_card, side_chart, icon_tags, text_over, big_number, agenda_list, link_pill
web/
  landing/index.html marketing page
  app/               the web app (vanilla JS, no build step)
```

### Add a graphic template

1. Create `app/render/templates/<name>.html`. Start it with an HTML comment describing its params (the model reads this comment), then define `build()` and `render(T)`. Globals available: `P` (params), `TK` (style tokens), `T0`/`T1` (start/end), and helpers in `_base.html`.
2. Add `<name>` to `TEMPLATE_IDS` in `app/schemas.py`.
3. If it covers the whole frame, add it to `OPAQUE` in `app/render/graphics.py`.

### The plan format (`EditPlan`)

```json
{ "duration": 58.23, "fps": 30, "anchor": [960, 420],
  "camera":   [{"t": 0, "z": 1.0, "mode": "center"}, {"t": 4.88, "z": 1.3, "mode": "shift_right"}],
  "graphics": [{"id": "gap_card", "template": "kinetic_card", "start": 19.85, "end": 24.3,
                "params": {"lines": [[{"text": "The", "t": 20.21}]], "source": "Source: ..."}, "hide_captions": true}],
  "captions": {"enabled": true, "style": "text_only", "size": 64},
  "grade": {...}, "audio": {...}, "tokens": {...}, "words": [{"w": "Buy", "s": 0.0, "e": 0.3}],
  "brief_markdown": "...", "flags": ["..."] }
```

Camera keys ease into each other (smootherstep); a mode change or `"cut": true` is a hard cut.

## Known limits

- The OpenAI prompts (`services/style.py`, `services/planner.py`) were built and tested with the fake provider. Run a first real project and tune the prompts and `OPENAI_MODEL` to your results.
- Reference analysis sees sampled stills, not motion. Animation speeds in the profile are estimates; adjust them in step 2.
- Graphics are limited to the seven templates. Effects outside them (B-roll, rotoscoped text behind the speaker, logo animations) are listed in the profile notes but not rendered.
- No Premiere/After Effects project export yet; you get the MP4 plus the plan JSON.
- Files are stored on the server's disk (`DATA_DIR`). S3 storage, teams and billing are not built.
- Only analyse references you have the right to use, and follow YouTube's Terms of Service.
