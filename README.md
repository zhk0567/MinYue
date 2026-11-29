# MinYue Band

GarageBand-style playable virtual instruments for Chinese traditional music.

Single-instrument touch piano UI in the browser (mouse / computer keyboard / MIDI), with open-source or CC0 samples when available. Missing instruments stay as empty slots.

## Features

- 15 traditional instruments in the browser list
- Ready: guzheng, erhu, xiao (approx), suona (approx)
- Empty slots for the rest until CC0 samples are available
- Tone.js sampler engine with sustain (Space) and Web MIDI
- Local static server (default `127.0.0.1:8766`)

## Quick start (Windows PowerShell)

```powershell
cd F:\commercial\minyue-band

# 1) Fetch CC0 samples (requires network; uses GitHub API mirrors)
python -u scripts\fetch_samples.py

# Offline fallback (synthetic preview tones, not authentic samples):
# python -u scripts\make_preview_samples.py

# 2) Start server
python scripts\server.py
```

Open [http://127.0.0.1:8766](http://127.0.0.1:8766), click **启用音频**, then play.

## Layout

```
minyue-band/
  index.html                 # UI
  instruments_manifest.json  # 15 instruments (ready|empty)
  instruments.py             # shared vocabulary
  static/                    # Tone.js + app/engine/css
  samples/                   # downloaded audio (gitignored)
  scripts/
    server.py
    fetch_samples.py
    make_preview_samples.py
```

## Sample sources

| Instrument | Source | License | Notes |
|------------|--------|---------|-------|
| erhu | [sfzinstruments/aliexpress-erhu](https://github.com/sfzinstruments/aliexpress-erhu) | CC0 | Real erhu |
| guzheng | [XSXB-Band-Samples](https://github.com/sparklecatta-lang/XSXB-Band-Samples) | CC0 | Real guzheng-oriented |
| xiao | XSXB-Band `xiao` | CC0 | Approximate (recorder-shaped) |
| suona | XSXB-Band `suona-oboe` | CC0 | Approximate (oboe-shaped) |

Audio files are **not** stored in git. Re-run `fetch_samples.py` after clone.

## Requirements

- Python 3.11+ (stdlib only for server / fetch / preview)
- Modern browser with Web Audio

## License

Code in this repository is MIT. Instrument sample libraries remain under their upstream licenses (typically CC0); see each `samples/*/LICENSE` after fetch.
