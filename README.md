# MinYue

Language-to-music product layer for **Chinese traditional instruments** (民乐).

Built around [ACE-Step](https://github.com/ace-step/ACE-Step) as the generation backend. This repo is the domain product: captions, datasets, listening lab, and a GarageBand-style playable band — not a full ACE-Step fork.

> **Suggested GitHub rename:** `minyue-band` → **`minyue`** (Settings → General → Repository name).

## What’s included

| Piece | Path | Role |
|-------|------|------|
| Vocab + captions | `minyue/` | 15 instruments, prompt builders, lab catalog |
| Dataset specs | `datasets/ich_music/` | Schema, seed metadata, eval prompts |
| Generate CLI | `scripts/generate.py` | Text → music via ACE-Step API |
| Listening lab | `lab/` + `scripts/lab_server.py` | Single-instrument listen UI (`:8765`) |
| Playable band | `band/` + `scripts/band_server.py` | Touch instruments UI (`:8766`) |

## Requirements

- Python 3.11+
- A running **ACE-Step 1.5** API server for generation (default `http://127.0.0.1:8001`)
- Modern browser for lab / band

## Quick start (Windows PowerShell)

```powershell
cd F:\commercial\minyue-band

# Text → music (ACE-Step API must be up)
python scripts\generate.py --instruments guzheng --genre traditional_instrumental --dry-run
python scripts\generate.py --instruments guzheng --genre traditional_instrumental

# Listening lab
python scripts\lab_server.py
# http://127.0.0.1:8765

# Playable band
python -u scripts\band_fetch_samples.py
python scripts\band_server.py
# http://127.0.0.1:8766
```

Validate seed metadata:

```powershell
python scripts\validate_dataset.py --root .\datasets\ich_music\seed
```

## Layout

```text
minyue/                 # Python package (import minyue)
datasets/ich_music/     # schema, seeds, eval prompts
lab/                    # listen-only web UI
band/                   # playable instruments web UI
scripts/
  generate.py
  lab_server.py
  band_server.py
  band_fetch_samples.py
  band_make_preview_samples.py
  validate_dataset.py
output/generate/        # generated audio (local, gitignored)
```

## ACE-Step relationship

- **This repo:** product UX + ICH vocabulary + datasets + band samples tooling  
- **ACE-Step:** model weights, training, `/release_task` API  

Point generation at your API with `--api-url`, and optionally set `ICH_DIT_CHECKPOINT` / `MINYUE_OUTPUT_DIR`.

## License

Code: MIT. Band audio samples stay under upstream licenses (typically CC0) after `band_fetch_samples.py`; they are not committed to git.
