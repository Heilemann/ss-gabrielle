"""Paints the ship's material sheets with Nano Banana Pro through OpenRouter. Skips any sheet already in raw/.
Run:  OPENROUTER_KEY_FILE=path/to/.env.local python generate.py [name ...]"""
import base64, concurrent.futures as cf, json, os, re, sys, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = HERE + '/raw/'
key = re.search(r'^OPENROUTER_KEY=["\']?([^"\'\n]+)', open(os.environ['OPENROUTER_KEY_FILE']).read(), re.M).group(1).strip()
FLAT = ('Seamless tileable material texture for a 3D model, square. Photographed perfectly flat and straight-on, orthographic, filling the frame edge to edge. '
        'Even shadowless overcast light, no vignette, no perspective, no highlights, no text, no border. Photorealistic, early 1930s cargo steamship. ')
SHEET = 'Square texture sheet for a 3D model, photographed perfectly flat and straight-on, even shadowless light, photorealistic, authentic 1933 period detail. '
S = {
 'hull_black': FLAT + 'Riveted steel hull plating painted black: three horizontal strakes of lapped plates with double rows of small round rivets along each seam and staggered vertical butts. Salt-dulled paint, faint rust weeping from some rivets.',
 'hull_red': FLAT + 'Underwater steel hull plating in red-oxide anti-fouling paint: three horizontal lapped riveted strakes, dull brick red, patchy, salt scale and slight green-brown staining.',
 'house_white': FLAT + 'Ship superstructure steel plating with thick many-times-repainted white gloss paint, slightly cream, brush marks, lines of small rivets at the plate laps, a few tiny rust spots. Clean and maintained.',
 'steel_grey': FLAT + 'Steel plate painted mid grey, brushed-on marine paint, small chips and rust specks, no rivets, fine even texture.',
 'plate_deck': FLAT + 'Steel deck plating painted dull red-brown, riveted laps in a large rectangular grid, scuffed and worn by boots and cargo, streaks of bare steel.',
 'planks': FLAT + 'Weather deck of narrow Oregon pine planks running horizontally left to right, about sixteen planks tall, black pitch-caulked seams, staggered butt joints, wooden dowel plugs, silvery-tan holystoned wood.',
 'tarpaulin': FLAT + 'Heavy tarred canvas hatch tarpaulin, dark olive-brown, stretched flat over boards whose edges faintly show, creases, salt stains, one stitched seam.',
 'boards': FLAT + 'Rough-sawn thick pine hatch boards running horizontally left to right, eight boards tall, iron-bound ends worn, dirty, footmarks and splinters.',
 'mahogany': FLAT + 'Varnished dark mahogany wall panelling of a captain\'s cabin: two rows of two rectangular recessed panels with simple bolection mouldings, rich red-brown, aged varnish.',
 'varnish': FLAT + 'Plain varnished oak furniture wood, straight vertical grain, medium brown, slight wear, no joints.',
 'lino': FLAT + 'Worn marbled linoleum floor in 12-inch squares, dark brown and dull cream checkerboard, eight squares by eight squares, waxed, scuffed.',
 'tile': FLAT + 'Small white hexagonal ceramic floor tiles with grey grout, slightly stained, a few chipped, washroom of the 1920s.',
 'engine_green': FLAT + 'Cast iron marine steam engine casing, thick dark green machinery enamel, oil film, small chips, grime.',
 'lagging': FLAT + 'Boiler lagging: painted canvas over insulation, off-white gone yellow-grey, riveted sheet-metal straps running horizontally every quarter of the height, soot and oil stains.',
 'soot_steel': FLAT + 'Black heat-dulled steel plate of a ship funnel, matte black paint, soot, fine vertical streaks of rust and salt, horizontal riveted seam.',
 'wool': FLAT + 'Coarse grey wool ship\'s blanket, flat, tightly woven, two muted navy stripes running horizontally across the middle.',
 'canvas': FLAT + 'Undyed heavy cotton duck canvas, off-white, visible weave, light soiling.',
 'crates': SHEET + 'A 2 by 2 grid of four different square wooden packing-case faces, each filling its quarter exactly with no gap: battened pine boards with nails and rope handles, black stencilled lettering. Top left reads "STARKWEATHER-MOORE EXPEDITION 1933". Top right reads "PEMMICAN 50 LBS". Bottom left reads "FRAGILE INSTRUMENTS THIS SIDE UP". Bottom right reads "KEEP DRY NEW YORK - ROSS SEA". Lettering crisp and correctly spelled.',
 'chart': SHEET + 'An early 1930s printed nautical chart of the Ross Sea and Ross Ice Shelf, Antarctica, filling the frame: cream paper, fine black engraved soundings and coastline, large blank unexplored interior, compass roses, latitude and longitude grid, a pencilled ship\'s track coming down from New Zealand, fold creases. Title cartouche reads "ROSS SEA".',
 'dials': SHEET + 'A 2 by 2 grid of four round ship\'s instruments, each a full circle exactly filling its quarter, on black. Top left: brass-rimmed ship\'s clock with white Roman-numeral dial. Top right: engine order telegraph dial, brass and white enamel, sectors FULL, HALF, SLOW, STOP, STAND BY, SLOW, HALF, FULL, with AHEAD and ASTERN. Bottom left: magnetic compass card, black and white 32-point rose with degrees. Bottom right: steam pressure gauge with brass rim, white dial 0 to 300 and a black needle.',
 'radio': SHEET + 'The front panel of a 1932 marine radio transmitter and receiver rack filling the frame edge to edge: black crackle-finish and bakelite panels in three tiers, round ammeters and voltmeters, large tuning knobs with engraved scales, knife switches, small indicator lamps, brass screws.',
 'papers': SHEET + 'A 2 by 2 grid of four period paper items, each exactly filling its quarter with no gap. Top left: a 1933 wall calendar page reading "SEPTEMBER 1933". Top right: a typed watch bill notice headed "S.S. GABRIELLE" and "WATCH BILL". Bottom left: a framed black-and-white photograph of a cargo steamship at sea. Bottom right: a lifeboat stations notice headed "BOAT STATIONS".',
}
def one(n):
    out = RAW + n + '.png'
    if os.path.exists(out): return n, 0, 'kept'
    body = {'model': 'google/gemini-3-pro-image', 'modalities': ['image', 'text'], 'messages': [{'role': 'user', 'content': S[n]}], 'image_config': {'aspect_ratio': '1:1', 'image_size': '1K'}, 'usage': {'include': True}}
    r = urllib.request.Request('https://openrouter.ai/api/v1/chat/completions', json.dumps(body).encode(), {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    try: d = json.load(urllib.request.urlopen(r, timeout=180))
    except urllib.error.HTTPError as e: return n, 0, f'HTTP {e.code} ' + e.read().decode()[:300]
    c = d.get('usage', {}).get('cost', 0) or 0; im = (d['choices'][0]['message'].get('images') or [None])[0]
    if not im: return n, c, 'no image: ' + str(d['choices'][0]['message'].get('content'))[:200]
    open(out, 'wb').write(base64.b64decode(im['image_url']['url'].split(',', 1)[1])); return n, c, 'made'
want = sys.argv[1:] or list(S); tot = 0
first = one(want[0]); print(*first, flush=True); tot += first[1]
if first[2] not in ('made', 'kept'): sys.exit(1)
with cf.ThreadPoolExecutor(7) as ex:
    for r in ex.map(one, want[1:]): print(*r, flush=True); tot += r[1]
print('total $%.2f' % tot)
