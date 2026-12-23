#!/usr/bin/env python3
"""Makes the recordings in sounds/. Each clip is generated once and kept in RAW; a few are worked out here instead (made). Then all are trimmed, levelled and packed.
   FAL_KEY=... sounds.py RAW [name ...]     naming clips generates those again. Needs ffmpeg, numpy and scipy."""
import sys, os, json, subprocess, urllib.request, concurrent.futures as cf, pathlib
END = ' Realistic close recording, dry, no music, no voices.'
# name: (seconds, loops, words)
CLIPS = {
    'sea': (20, 1, 'Open ocean swell far from land heard from the deck of a ship, long slow waves rolling and hissing, no beach, no birds, no wind.'),
    'storm': (20, 1, 'Heavy storm seas in the open ocean, huge waves breaking and roaring continuously, deep rumble and hissing foam, no thunder, no birds.'),
    'wash': (18, 1, 'Water rushing steadily along the steel side of a moving ship, foamy hiss and slosh, continuous.'),
    'wake': (15, 1, 'White water rapids churning and boiling at close range, dense constant frothing rumble and hiss, unchanging, no waves.'),
    'wind': (20, 1, 'Steady cold wind blowing over an open ship deck at sea, smooth broad airy, no whistling, no water.'),
    'gale': (20, 1, 'Extremely strong storm wind roaring past the corner of a building on a barren icy plateau, deep buffeting, dry air only, absolutely no water.'),
    'rain': (15, 1, 'Steady rain falling on a steel ship deck outdoors, many drops splashing, no thunder, no wind.'),
    'hull': (20, 1, 'Inside the empty cargo hold of an old steel ship, sea water sliding and gurgling past the outside of the hull plates, deep muffled rumble.'),
    'furnace': (15, 1, 'Roaring furnace of a large marine steam boiler, steady deep fire roar with draught, continuous.'),
    'engineroom': (18, 1, 'Ambience of a 1920s ship engine room, hissing steam leaks, hot pipes, low hum of machinery, steady with no rhythm or beat.'),
    'pump': (10, 1, 'Small reciprocating steam feed pump working steadily, soft regular clunk and hiss.'),
    'dynamo': (10, 1, 'Small old steam driven electric dynamo running, steady electrical hum and whirr.'),
    'flag': (10, 1, 'Large cloth flag flapping and snapping in strong wind, close, no other sounds.'),
    'galley': (12, 1, 'A pot of soup gently simmering on a stove, soft steady bubbling, quiet kitchen.'),
    'dogs': (18, 1, 'Several sled dogs resting in a wooden kennel, soft panting, a small whine, light chain rattle, no barking.'),
    'halyard': (10, 1, 'Loose rope and small metal block tapping irregularly against a hollow steel ship mast.'),
    'clock': (8, 1, 'Brass ship wall clock ticking in a silent room, steady, close.'),
    'thump1': (1.5, 0, 'One single deep soft thump of a huge slow marine steam engine piston with a short breath of steam.'),
    'thump2': (1.5, 0, 'One single heavy low mechanical thud of a big steam engine connecting rod turning over, oily, soft.'),
    'thump3': (1.5, 0, 'One single slow steam engine stroke, low muffled boom then short steam exhaust puff.'),
    'clank1': (1, 0, 'One single light metal clack of a steam engine valve gear link, oiled.'),
    'clank2': (1, 0, 'One single dull steel knock of a big engine bearing.'),
    'steel': (9, 0, 'One man in leather boots walking slowly on a solid steel ship deck, evenly spaced single footsteps, dull not ringing.'),
    'planks': (9, 0, 'One man in leather boots walking slowly on solid wooden deck planks, evenly spaced single footsteps.'),
    'lino': (9, 0, 'One man in leather shoes walking slowly on linoleum floor indoors, evenly spaced single soft footsteps.'),
    'snow': (9, 0, 'One man in boots walking slowly on packed snow, evenly spaced single crunching footsteps.'),
    'rungs': (9, 0, 'One man climbing a vertical iron ladder slowly, evenly spaced single boot steps on metal rungs.'),
    'slam1': (5, 0, 'Deep hollow boom of a huge ocean wave striking a steel hull, then a long rush of falling water that fades away.'),
    'slam2': (5, 0, 'A single heavy sea hits the side of a steel ship, low thud, burst of spray and water draining.'),
    'slam3': (4, 0, 'A single medium wave slaps the hull of a ship, thump and splash.'),
    'spray1': (4, 0, 'A sheet of sea spray falls across a steel ship deck, a rush of heavy drops then trickling.'),
    'spray2': (3, 0, 'A burst of sea spray thrown by wind spatters on a deck.'),
    'creak1': (4, 0, 'A single long slow creak of old wooden cabin panelling as a ship rolls.'),
    'creak2': (3, 0, 'A single short dry wooden creak in a ship cabin.'),
    'creak3': (4, 0, 'A single low wooden bulkhead creak and tick, slow.'),
    'groan1': (6, 0, 'A single long deep groan of an old steel ship hull flexing in heavy seas.'),
    'groan2': (5, 0, 'A single low metallic hull stress moan inside a ship hold.'),
    'chain2': (3, 0, 'A cargo boom shackle and block clank once as a ship rolls.'),
    'bark1': (3, 0, 'One husky sled dog barks twice inside a wooden space.'),
    'bark2': (3, 0, 'Two large sled dogs bark at each other briefly, indoors.'),
    'howl': (6, 0, 'One husky sled dog howls long and lonely, indoors.'),
    'bell': (5, 0, 'One single clear stroke of a brass ship bell, long ringing decay.'),
    'bird1': (3, 0, 'A single seabird, a petrel, cries a few times flying past far out at sea.'),
    'bird2': (4, 0, 'A single distant gull calling over open ocean.'),
}
LOOPED = ('sleet', 'fridge', 'roof')
STEPS = ('steel', 'planks', 'lino', 'snow', 'rungs')
RATE = 44100
# Many come out all rumble or all hiss. This tips each one level again: dB an octave about 400 Hz, no more than 16 either way.
TILT = {'furnace': 9, 'galley': 3, 'hull': 7, 'wind': 5, 'gale': 4, 'thump1': 7, 'thump2': 7, 'thump3': 7, 'clank2': 3, 'roof': 2, 'engineroom': -4.5, 'pump': -4.5, 'dynamo': -2, 'clank1': -2.5}


def ask(name, raw):
    f = raw / f'{name}.mp3'
    if f.exists(): return
    s, loop, words = CLIPS[name]
    body = json.dumps({'text': words + END, 'duration_seconds': s, 'loop': bool(loop), 'prompt_influence': .5, 'output_format': 'mp3_44100_192'}).encode()
    q = urllib.request.Request('https://fal.run/fal-ai/elevenlabs/sound-effects/v2', body, {'Authorization': 'Key ' + os.environ['FAL_KEY'], 'Content-Type': 'application/json'})
    with urllib.request.urlopen(q, timeout=170) as r: url = json.load(r)['audio']['url']
    f.write_bytes(urllib.request.urlopen(url, timeout=60).read()); print(name, f'${s * .002:.3f}', flush=True)


def made():
    """The sounds that come out better worked out than recorded: struck metal, steam, and showers of small things."""
    import numpy as np
    from scipy.signal import butter, sosfilt, fftconvolve
    R = np.random.default_rng(7); T = lambda s: np.arange(int(s * RATE)) / RATE
    band = lambda x, lo, hi, o=2: sosfilt(butter(o, [lo, hi], 'band', fs=RATE, output='sos'), x)
    low = lambda x, hi, o=2: sosfilt(butter(o, hi, 'low', fs=RATE, output='sos'), x)
    def ring(x, y, i): i %= len(x); k = min(len(y), len(x) - i); x[i:i + k] += y[:k]; x[:len(y) - k] += y[k:]           # wraps round, so the loop has no seam
    def noise(s): return R.standard_normal(int(s * RATE))
    out = {}
    # The whistle: three stopped pipes blown together, which speak a little flat, with the steam rushing over them.
    t = T(7.2); e = np.clip(t / .35, 0, 1) ** 1.5 * np.clip((6.4 - t) / .7, 0, 1) ** 1.4; w = low(noise(7.2), 7); w /= w.std(); x = 0
    for f, a in [(124, 1), (156, .75), (186, .6)]:
        ph = 6.2832 * np.cumsum(f * (.93 + .07 * np.clip(e, 0, 1) ** .5) * (1 + .0022 * w)) / RATE; x = x + a * (np.sin(ph) + .1 * np.sin(2 * ph) + .42 * np.sin(3 * ph + .4) + .2 * np.sin(5 * ph) + .08 * np.sin(7 * ph))
    out['whistle'] = np.tanh(x * e * .75 * (1 + .06 * w)) + band(noise(7.2), 900, 6500) * np.sqrt(e) * .16
    # Sleet: thousands of hard grains, thickening and thinning with the gusts.
    N = int(14 * RATE); t = np.arange(N) / RATE; g = 1 + .5 * np.sin(6.2832 * t / 7) + .3 * np.sin(6.2832 * t / 14 * 5 + 1); hit = (R.random(N) < .02 * g / 1.8) * R.exponential(1, N) * R.choice([-1, 1], N)
    k = np.exp(-T(.004) / .0006); y = fftconvolve(np.tile(hit, 2), k * R.standard_normal(len(k)))[N:2 * N]; y = band(np.tile(y, 2), 2200, 11000)[N:]; out['sleet'] = y + .3 * band(np.tile(R.standard_normal(N) * g * .04, 2), 3000, 9000)[N:]
    # The refrigerating plant: a slow twin compressor, the belt lap slapping past, and a motor under it.
    N = int(12 * RATE); y = np.zeros(N); d = T(.4)
    for i in range(26):
        at = int((i / 26 * 12 + R.normal(0, .004)) * RATE); ring(y, (np.sin(6.2832 * (58 + 30 * np.exp(-d / .02)) * d) * np.exp(-d / .09) * (1 if i % 2 else .75) + band(R.standard_normal(len(d)), 500, 2600) * np.exp(-d / .05) * .28), at)
        if i % 2: ring(y, band(R.standard_normal(3000), 900, 3500) * np.exp(-T(3000 / RATE)[:3000] / .008) * .35, at + int(.21 * RATE))
    t = np.arange(N) / RATE; out['fridge'] = y + .1 * np.sin(6.2832 * 100 * t) + .05 * np.sin(6.2832 * 200 * t) + band(np.tile(R.standard_normal(N), 2), 150, 900)[N:] * .12
    # The steering engine: a little two-cylinder engine that runs for a moment each time the helm moves.
    t = T(4.2); y = band(noise(4.2), 1500, 7000) * np.clip(t / .1, 0, 1) * np.clip((3.6 - t) / .9, 0, 1) * .16; at = .12; i = 0
    while at < 3.1:
        d = T(.12); c = band(R.standard_normal(len(d)), 260, 2400) * np.exp(-d / .028) + .9 * np.sin(6.2832 * 82 * d) * np.exp(-d / .035) + .4 * np.sin(6.2832 * 1240 * d) * np.exp(-d / .006); k = int(at * RATE); y[k:k + len(d)] += c * R.uniform(.7, 1); i += 1; at += .1 + .11 * np.exp(-at / .25) + .1 * max(0, at - 2.4)
    out['steering'] = y
    return out


def water(load):
    """Sea against a steel side. Recorded water is small water: it runs on and trickles like a gutter. Played slower it gains the weight of a sea, and each
    piece is shaped to rush and draw off, with the trickling end left out and a little of the plates' own boom put under it."""
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    R = np.random.default_rng(11); T = lambda s: np.arange(int(s * RATE)) / RATE; out = {}
    slow = lambda x, k: np.interp(np.arange(int(len(x) / k)) * k, np.arange(len(x)), x)
    unit = lambda x: x / np.sqrt((x * x).mean())
    def dark(x, f, slope): q = np.maximum(np.fft.rfftfreq(len(x), 1 / RATE), 10); return np.fft.irfft(np.fft.rfft(x) * 10 ** (-slope * np.maximum(np.log2(q / f), 0) / 20), len(x))
    def around(x, n):                                        # a loop of n samples from a longer or shorter one, with no seam
        lap = int(1.5 * RATE); y = np.tile(x, 3)[:n + lap]; k = np.linspace(0, np.pi / 2, lap); y[:lap] = y[:lap] * np.sin(k) + y[n:n + lap] * np.cos(k); return y[:n]
    # Along her side: one swell after another leans on the plates and draws off. No two alike, and it wraps round.
    N = int(26 * RATE); t = np.arange(N) / RATE; rush = np.full(N, .24); draw = np.full(N, .2); at = 0.
    while at < 24.6:
        a, up, off = R.uniform(.5, 1), R.uniform(.8, 1.4), R.uniform(1.3, 2.3); d = (t - at) % 26; k = np.clip((26 - d) / 2, 0, 1)
        rush += np.where(d < up, np.sin(np.pi / 2 * np.minimum(d / up, 1)) ** 2, np.exp(-(d - up) / off)) * a * k; d = (d - .6) % 26; draw += np.where(d < up, (d / up) ** 2, np.exp(-(d - up) / (off * 1.3))) * a * .7 * k; at += R.uniform(2.3, 4.4)
    out['wash'] = around(unit(dark(slow(load('wash'), .56), 350, 3.2)), N) * rush + .55 * around(unit(dark(slow(load('sea'), .8), 700, 2.5)), N) * draw
    # Open water, calm and wild, slowed the same way; in a storm the big seas come past one by one.
    N = int(26 * RATE); t = np.arange(N) / RATE; big = np.full(N, .45); at = 1.
    while at < 23: d = (t - at) % 26; a = R.uniform(.5, 1); big += a * np.where(d < 2.2, np.sin(np.pi / 4.4 * np.minimum(d, 2.2)) ** 2, np.exp(-(d - 2.2) / 2.2)) * np.clip((26 - d) / 3, 0, 1); at += R.uniform(4.5, 7.5)
    out['storm'] = around(unit(dark(slow(load('storm'), .6), 450, 2.6)), N) * big; out['sea'] = around(unit(dark(slow(load('sea'), .74), 700, 1.5)), N)
    # A sea striking her: the blow, water heaping up the side, and one long breath as it falls back.
    for n, k, s, f, hold, fall in [('slam1', .66, 4.4, 41, .5, .85), ('slam2', .70, 3.6, 50, .4, .65), ('slam3', .74, 2.8, 62, .3, .5)]:
        x = slow(load(n), k); e = np.sqrt(np.convolve(x * x, np.ones(2205) / 2205, 'same')); i = max(0, int(np.argmax(e > .35 * e.max())) - int(.05 * RATE)); t = T(s); m = len(t); y = np.zeros(m); x = x[i:i + m]; y[:len(x)] = x
        y = dark(y, 500, 2.2) * np.exp(-np.maximum(t - hold, 0) / fall); y /= np.abs(y).max()
        out[n] = (y + .28 * np.sin(6.2832 * np.cumsum(f * (1 + .25 * np.exp(-t / .06))) / RATE) * np.minimum(t / .04, 1) * np.exp(-t / .28)) * np.clip((s - t) / .8, 0, 1)
    # Spray over the rail: the sheet landing, without the dripping after it.
    for n, k, s, hold, fall in [('spray1', .72, 3.0, .45, .5), ('spray2', .8, 2.2, .3, .38)]:
        x = slow(load(n), k); e = np.sqrt(np.convolve(x * x, np.ones(2205) / 2205, 'same')); i = max(0, int(np.argmax(e > .3 * e.max())) - int(.12 * RATE)); t = T(s); m = len(t); y = np.zeros(m); x = x[i:i + m]; y[:len(x)] = x
        out[n] = dark(y, 1200, 2) * np.minimum(t / .1, 1) * np.exp(-np.maximum(t - hold, 0) / fall) * np.clip((s - t) / .8, 0, 1)
    return out


def pack(raw, out):
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    out.mkdir(exist_ok=True); info = {}
    def load(n):
        p = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(raw / f'{n}.mp3'), '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'], capture_output=True, check=True)
        return sosfiltfilt(butter(2, 28, 'high', fs=RATE, output='sos'), np.frombuffer(p.stdout, np.float32).astype(float))
    def env(x, ms=10): k = int(RATE * ms / 1000); return np.sqrt(np.convolve(x * x, np.ones(k) / k, 'same'))
    def fade(x, a=.004, b=.05):
        x = x.copy(); i, j = int(a * RATE), int(b * RATE); x[:i] *= np.linspace(0, 1, i); x[-j:] *= np.linspace(1, 0, j) ** 2; return x
    def save(n, x, rate):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', '-', '-c:a', 'libmp3lame', '-b:a', f'{rate}k', '-map_metadata', '-1', str(out / f'{n}.mp3')], input=x.astype(np.float32).tobytes(), check=True)
    for f in out.glob('*.mp3'): f.unlink()
    todo = [(n, load(n), c[1]) for n, c in CLIPS.items() if (raw / f'{n}.mp3').exists()] + [(n, x, n in LOOPED) for n, x in made().items()]
    sea = water(load); todo = [(n, sea.get(n, x), loop) for n, x, loop in todo]
    todo.append(('roof', sosfiltfilt(butter(1, 520, 'low', fs=RATE, output='sos'), load('rain')), 1))          # the same rain, heard through the deckhead
    for n, x, loop in todo:
        if n in TILT:
            q = np.fft.rfftfreq(len(x), 1 / RATE); x = np.fft.irfft(np.fft.rfft(x) * 10 ** (np.clip(TILT[n] * np.log2(np.maximum(q, 20) / 400), -16, 16) / 20) * np.where(q > 9000, np.exp(-(q - 9000) / 4000), 1), len(x))
        if n == 'bell':                                      # the stroke is right but the ring stops short, so its own notes are carried on
            i = int(np.argmax(np.abs(x))); w = x[i + int(.06 * RATE):i + int(.56 * RATE)]; F = np.abs(np.fft.rfft(w * np.hanning(len(w)), 1 << 18)); q = np.fft.rfftfreq(1 << 18, 1 / RATE); F[(q < 250) | (q > 9000)] = 0; t = np.arange(int(5.5 * RATE)) / RATE; ring = 0; top = F.max(); got = []
            while len(got) < 9 and F.max() > top * .02: j = int(F.argmax()); got.append((round(q[j]), round(F[j] / top, 2))); ring = ring + F[j] / top * np.sin(6.2832 * q[j] * t + j) * np.exp(-t / min(2.4, 1500 / q[j])); F[abs(q - q[j]) < 45] = 0
            print('bell', got); ring *= np.sqrt((w * w).mean()) / np.sqrt((ring[:len(w)] ** 2).mean()) * np.clip(t / .12, 0, 1); y = np.zeros(i + len(t)); y[:len(x)] += x[:len(y)]; y[i:] += ring * .8; x = y
        if loop:
            x = x / np.sqrt((x * x).mean()) * .1
            if np.abs(x).max() > .9: x = np.tanh(x / .7) * .7
            save(n, x, 80); info[n] = {'loop': 1}
        elif n in STEPS:                                     # cut the walk into single steps, laid end to end half a second apart
            e = env(x, 12); hop = int(.25 * RATE); at = []
            for i in np.argsort(-e[:len(e) - hop]):
                if e[i] < e.max() * .22 or len(at) >= 8: break
                if all(abs(i - j) > hop for j in at): at.append(i)
            slot = int(.5 * RATE); y = []
            for i in sorted(at):
                a = max(0, i - int(.05 * RATE)); c = fade(x[a:a + int(.42 * RATE)], .008, .12); c = c / np.sqrt((c ** 2).mean()) * .11; c *= min(1, .9 / np.abs(c).max()); y.append(np.pad(c, (0, slot - len(c))))
            save(n, np.concatenate(y), 80); info[n] = {'n': len(y), 'slot': .5}
        else:
            e = env(x); on = np.where(e > e.max() * .03)[0]; x = fade(x[max(0, on[0] - 200):on[-1] + 1], .003, min(.3, len(x) / RATE / 4)); save(n, x / np.abs(x).max() * .85, 80); info[n] = {'s': round(len(x) / RATE, 2)}
    (out / 'sounds.json').write_text(json.dumps(info, separators=(',', ':'))); print(len(info), 'clips,', sum(f.stat().st_size for f in out.iterdir()) // 1024, 'KB'); print({k: v for k, v in info.items() if 'loop' not in v})


if __name__ == '__main__':
    raw = pathlib.Path(sys.argv[1]); raw.mkdir(parents=True, exist_ok=True)
    for n in sys.argv[2:]: (raw / f'{n}.mp3').unlink(missing_ok=True)
    def one(n):
        try: ask(n, raw)
        except Exception as e: print('FAILED', n, e, getattr(e, 'read', lambda: b'')()[:200])
    with cf.ThreadPoolExecutor(6) as ex: list(ex.map(one, CLIPS))
    pack(raw, pathlib.Path(__file__).parent / 'sounds')
