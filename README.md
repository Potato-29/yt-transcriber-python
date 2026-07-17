# YouTube → Instagram Reel Pipeline

Take an existing YouTube video, pull its transcript, use AI to distill the key
points, generate a vertical reel (voiceover + captions + visuals), and
optionally auto-post it to Instagram.

Built to run on **free** services:

| Stage | Tool | Cost |
|-------|------|------|
| Pick a random video from a channel | `yt-dlp` | free |
| Transcript | YouTube captions → Groq **Whisper** fallback | free tier |
| Key points → reel script | Groq **LLM** (`llama-3.3-70b`) | free tier |
| Voiceover | `edge-tts` | free, no key |
| Backgrounds | video thumbnail / gradient, or **Pollinations** AI images | free |
| Video assembly | `moviepy` + bundled `ffmpeg` | free, local |
| Auto-post | `instagrapi` (optional, off by default) | free |

---

## Quick start

```bash
# 1. Install deps (uv recommended; pip also works)
uv sync                      # or: pip install -r requirements.txt

# 2. Configure
cp .env.example .env
#   -> put your free Groq key in GROQ_API_KEY (https://console.groq.com/keys)
#   -> set YOUTUBE_CHANNEL to the channel you want to pull from

# 3. See it work offline (no network / keys needed) — renders a sample reel
uv run python -m app.pipeline --demo
#   -> outputs/why-the-ocean-is-salty.mp4  + .txt caption

# 4. Real run: random video from your channel
uv run python -m app.pipeline --channel @veritasium

# 5. A specific video
uv run python -m app.pipeline --video https://youtu.be/dQw4w9WgXcQ

# 6. Publish to Instagram (after setting IG creds in .env — use a burner acct)
uv run python -m app.pipeline --channel @veritasium --post
```

The finished reel (`.mp4`) and its caption + hashtags (`.txt`) land in
`outputs/`. Nothing is posted unless you pass `--post`.

---

## How it works

```
pick video ──> transcript ──> highlights ──> voiceover ──> captions ──> compose ──> [post]
 yt-dlp        captions/       Groq LLM       edge-tts      word         moviepy      instagrapi
               Whisper                                      timings
```

Each stage is an independent module under `app/`:

| File | Responsibility |
|------|----------------|
| `app/config.py` | All settings, loaded from `.env` |
| `app/youtube.py` | Random video pick + transcript (captions → Whisper) |
| `app/highlights.py` | Groq LLM → structured `ReelScript` (JSON) |
| `app/tts.py` | edge-tts voiceover + word timings (silent fallback if offline) |
| `app/captions.py` | Group word timings into on-screen caption lines |
| `app/images.py` | Backgrounds: thumbnail/gradient or Pollinations AI |
| `app/video.py` | Compose the 1080×1920 reel with moviepy |
| `app/instagram.py` | Optional auto-post via instagrapi |
| `app/pipeline.py` | Orchestrator + CLI (`python -m app.pipeline`) |
| `app/api.py` | FastAPI trigger endpoints (for n8n / cron) |

## Trigger it from n8n or cron

Run the API server and have n8n's **HTTP Request** node (or a cron job) call it:

```bash
uv run uvicorn app.api:app --host 0.0.0.0 --port 5000
# POST /run         {"channel": "@veritasium", "post": false}
# POST /transcript  {"video": "dQw4w9WgXcQ"}
# GET  /health
```

Your original n8n idea maps cleanly onto this: a **Schedule** node → **HTTP
Request** to `POST /run` gives you the "randomly grab a video and produce a
reel on a timer" workflow, with all the heavy media work handled in Python.

## Configuration knobs (`.env`)

- `GROQ_API_KEY` – required for real transcripts + highlights.
- `YOUTUBE_CHANNEL` – default channel (`@handle`, URL, or channel id).
- `BACKGROUND_MODE` – `thumbnail` (default, always works) or `pollinations`.
- `TTS_VOICE` – any edge-tts voice (e.g. `en-US-GuyNeural`).
- `INSTAGRAM_USERNAME` / `INSTAGRAM_PASSWORD` – only needed for `--post`.

## Notes & caveats

- **Transcripts:** YouTube sometimes blocks caption/audio fetches from
  datacenter IPs. Running from your own machine is the reliable path. When
  captions aren't available the pipeline downloads audio and uses Groq Whisper.
- **Instagram:** `instagrapi` is an *unofficial* private-API client. It works
  well for a personal MVP but Instagram doesn't sanction it — use a dedicated
  account, not your main. A saved session is cached in `outputs/ig_session.json`
  to avoid repeated logins.
- **Offline demo:** `--demo` uses a bundled script and, if edge-tts can't be
  reached, a silent voiceover — so it always produces a valid video to inspect.
- **Copyright:** you're repurposing someone else's content. Keep clips short,
  add real commentary, and credit the source. Your responsibility, not the
  code's.

## Roadmap (post-MVP)

- Ken Burns / motion backgrounds (kept static in the MVP for fast, reliable
  renders).
- B-roll from the source video, or free stock (Pexels) backgrounds.
- Music bed + intro/outro branding.
- Dedupe: remember which videos were already turned into reels.
- Official Instagram Graph API path for a ToS-safe posting option.

## Tests

```bash
uv run python -m pytest -q
```
