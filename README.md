# SS Gabrielle

A walkable 3D model of the tramp steamer *Gabrielle* from *Beyond the Mountains of Madness*, built from [the Gabrielle blueprint](https://mountainsofmadness.org/keeper-journal/2020/7/23/the-gabrielle-blueprint) on mountainsofmadness.org (`blueprint.ai` here).

![The Gabrielle under way in morning light, trailing smoke](screenshots/morning.jpg)

![Side section in blueprint mode, showing the holds, engine room and deckhouse](screenshots/side-section.jpg)

<table>
<tr>
<td width="50%"><img src="screenshots/gale.jpg" alt="The ship riding a heavy sea in a gale"><br>A gale</td>
<td width="50%"><img src="screenshots/blizzard.jpg" alt="Snow driving across the decks, seen from above the stern"><br>A blizzard</td>
</tr>
<tr>
<td width="50%"><img src="screenshots/aurora.jpg" alt="The ship at night under a green aurora"><br>Aurora at night</td>
<td width="50%"><img src="screenshots/wheelhouse.jpg" alt="The ship's wheel, engine telegraph and windows over the bow"><br>The wheelhouse</td>
</tr>
<tr>
<td width="50%"><img src="screenshots/radio.jpg" alt="Radio sets and switchboards in a small cabin"><br>The radio room</td>
<td width="50%"><img src="screenshots/engine-room.jpg" alt="Red valve wheels, a ladder and the telegraph beside the engine"><br>The engine room</td>
</tr>
<tr>
<td width="50%"><img src="screenshots/dogs.jpg" alt="Sled dogs in stacked wooden kennels in the hold"><br>The expedition's dogs</td>
<td width="50%"><img src="screenshots/model.jpg" alt="A clean model of the ship on a stand in a boardroom by a fire"><br>The Model view</td>
</tr>
</table>

## Look at her

The viewer loads files with `fetch`, so it needs a small web server:

```bash
python3 -m http.server 8000
```

Then open http://localhost:8000. It downloads three.js from a CDN.

`gabrielle.blend` opens in Blender, and `gabrielle.glb` opens in most 3D programs, as long as the `textures/` folder is next to it.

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
| `headroom.py` | Raises the ceilings to working height, last of all |
| `drive.py`, `drive.js` | Engine, shaft and screw, and their movement |
| `rigging.py`, `wires.js` | Wires and flags, and their physics |
| `sea.js`, `sea-common.js`, `water.js`, `weather.js` | Sea, sky and weather |
| `stand.js` | The Model view: clean paint, the boardroom and its fire, lens blur and glow |
| `room.py`, `room_skins.py`, `room_light.py` | Build the boardroom into `room/`: furniture, surfaces and baked light. Run `room_skins.py`, then `room.py 512` |
| `bake.py`, `light.js`, `light.webp`, `light.json` | Bounced light |
| `fine.js` | Close-up detail: wood grain, brush marks and weave, within a few metres of the eye |
| `walk.js`, `viewer.js`, `index.html` | Walking, cameras, blueprint plans and side sections and the page |
| `materials.py`, `textures/` | Materials. `textures/raw` holds the AI-generated originals; `process.py` turns them into the images used |

`textures/generate.py` makes new originals through OpenRouter, which costs money. It reads the key from the file named in `OPENROUTER_KEY_FILE`.

## Sound

`bake.py` works out how lamplight and daylight bounce through every room and stores it in `light.webp`; run it again after `make.py` (`python bake.py 320`, needs `embreex`). `light.js` looks each surface up in it, and scales the daylight by the hour, sun and clouds. It also hangs the cargo lamps in holds 1 and 3. With the weather on "Let it change", a day passes in 24 minutes.

`sound.js` makes everything you hear, from the clips in `sounds/`. Rays from the ear measure the space around it: that sets the echo, how much weather gets in and whether you are in the lee. The crank angle strikes the engine, the bow booms when it meets a wave, and the rigging sings at the pitch its thickness gives it in that wind. Sound starts at the first click, and M or the corner button turns it off.

`FAL_KEY=... python sounds.py RAW` generates the clips once into RAW, then levels and packs them. The bell's ring, the steam whistle, the sleet, the refrigerating plant and the steering engine are worked out in code.

## Hosting

`./deploy.sh` builds `site/` and uploads it to Cloudflare Workers Static Assets with Wrangler (`./deploy.sh --dry-run` only checks it). Anyone with the address can open it; search engines are asked to stay away. The ship goes up gzipped, because Cloudflare takes no file over 25 MB.

## Where the model leaves the drawing

She is taken to be close to a Liberty ship, so these follow Liberty practice:

- **Boat deck:** open rails all round, with chained gaps at the boats. The drawing shows none.
- **Boom cradles:** each pair of cargo booms lies lashed in a portable frame across its hatch. The drawing has them lowered, with nothing under their ends.
- **Mushroom ventilators:** the drawing has two small unnamed circles right in front of the two aft doors on the boat deck, and two larger ones further forward. They are taken for ventilators, and the aft pair stands clear of the doors here.
- **Wing stairs:** rails on the open side and round each stairwell. The drawing shows none.
- **Expedition flag:** the 1933 Starkweather-Moore emblem on white. The drawing shows no flag and the book describes none.
- **Shaft:** level. The drawing has it climbing about six feet from the engine to the screw. The screw is lower, the engine higher, with a raised starting platform.
- **Lifeboats:** 23 feet, enough for the 25 people each is listed for. Drawn under 15.
- **Headroom:** 8 feet from deck to deck in the deckhouse, about 7.5 in the forecastle and aftcastle. Drawn at 6.6 to 6.9, and under 6.
- **Tween deck hatches:** as long as the main hatches above, and flush. Drawn a third shorter.
- **Tween deck plan and bow:** the plan is moved 3.5 feet forward to match the others, and the holds are narrowed at the bow to fit under the deck.

Kept as drawn: the 45-foot beam (a Liberty has 57) and the 432-foot length by the scale bar (the table says 440).
