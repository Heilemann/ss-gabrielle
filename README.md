# SS Gabrielle

A walkable 3D model of the tramp steamer *Gabrielle* from *Beyond the Mountains of Madness*, built from her blueprint (`blueprint.ai`).

## Look at her

The viewer loads files with `fetch`, so it needs a small web server:

```bash
python3 -m http.server 8000
```

Then open http://localhost:8000. It downloads three.js from a CDN.

`gabrielle.blend` opens in Blender, and `gabrielle.glb` opens in most 3D programs.

## Build her

```bash
pip install -r requirements.txt
```

```bash
python make.py
```

That writes `gabrielle.glb`, `nav.json` (cameras, lamps, stairs, ladders) and `labels.json`. To refresh the Blender file:

```bash
blender -b -P to_blend.py -- gabrielle.glb gabrielle.blend
```

## What is where

| File | What it makes |
|---|---|
| `build.py` | Hull, decks, masts and fittings, from the blueprint |
| `exterior.py`, `interior.py` | Deck and hull details; rooms and the flying bridge |
| `below.py`, `cargo.py` | Engine room and holds; the expedition's stores, aeroplanes and dogs |
| `drive.py`, `drive.js` | Engine, shaft and screw, and their movement |
| `rigging.py`, `wires.js` | Wires and flags, and their physics |
| `sea.js`, `sea-common.js`, `water.js`, `weather.js` | Sea, sky and weather |
| `walk.js`, `viewer.js`, `index.html` | Walking, cameras, blueprint plans and side sections and the page |
| `materials.py`, `textures/` | Materials. `textures/raw` holds the AI-generated originals; `process.py` turns them into the images used |

`textures/generate.py` makes new originals through OpenRouter, which costs money. It reads the key from the file named in `OPENROUTER_KEY_FILE`.
