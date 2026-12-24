"""The boardroom's surfaces, all worked out in code. python room_skins.py writes them to room/.  Needs numpy and pillow."""
import os, numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = f'{HERE}/room'; rng = np.random.default_rng(11)

def noise(h, w, sy, sx, seed=None):
    """Seamless noise, -1 to 1 or so, whose grain is about sy by sx pixels."""
    r = np.random.default_rng(seed) if seed is not None else rng; fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None]
    n = np.fft.irfft2(np.fft.rfft2(r.normal(size=(h, w))) * np.exp(-2 * ((fy * sy) ** 2 + (fx * sx) ** 2) * 4), (h, w)); return n / n.std() / 2
def mix(a, b, t): return a + (b - a) * np.clip(t, 0, 1)[..., None]
def step(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def rgb(s): return np.array([int(s[i:i + 2], 16) for i in (0, 2, 4)]) / 255.
def warp(a, dy, dx=0):
    h, w = a.shape[:2]; y, x = np.mgrid[:h, :w]; y = y + dy; x = x + dx; y0 = np.floor(y).astype(int); x0 = np.floor(x).astype(int); fy, fx = y - y0, x - x0
    if a.ndim == 3: fy, fx = fy[..., None], fx[..., None]
    g = lambda j, i: a[j % h, i % w]; return (g(y0, x0) * (1 - fx) + g(y0, x0 + 1) * fx) * (1 - fy) + (g(y0 + 1, x0) * (1 - fx) + g(y0 + 1, x0 + 1) * fx) * fy
def save(name, color=None, height=None, deep=1., rough=None):
    if color is not None: Image.fromarray(np.uint8(np.clip(color, 0, 1) * 255 + .5)).save(f'{OUT}/{name}.webp', quality=86, method=6)
    if height is not None:
        gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * deep; gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * deep; n = np.stack([-gx, gy, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
        Image.fromarray(np.uint8(np.clip(n * .5 + .5, 0, 1) * 255 + .5)).save(f'{OUT}/{name}_n.webp', quality=82, method=6)
    if rough is not None: r = np.uint8(np.clip(rough, 0, 1) * 255); Image.fromarray(np.stack([r * 0 + 255, r, r * 0], -1)).save(f'{OUT}/{name}_r.webp', quality=80, method=6)

def timber(n, dark, mid, pale, figure=1., seed=1):
    """Polished timber, grain running across the picture: growth bands, fine fibres, open pores and the slow shimmer of the figure."""
    s = seed * 100; bend = noise(n, n, 90, 420, s) * 12 + noise(n, n, 30, 180, s + 1) * 3
    band = warp(noise(n, n, 15, 900, s + 2) + .6 * noise(n, n, 5, 700, s + 3), bend); fine = warp(noise(n, n, 1.3, 130, s + 4), bend); shim = noise(n, n, 60, 26, s + 5) * .6 + noise(n, n, 120, 70, s + 6) * .4
    c = mix(rgb(dark), rgb(mid), step(-1, .5, band)); c = mix(c, rgb(pale), step(.1, 1.3, band + shim * .7 * figure) * .75); c *= (1 + .16 * fine + .12 * shim * figure)[..., None]
    pore = step(.80, 1.15, warp(noise(n, n, .8, 16, s + 7), bend) + .15 * band); c *= (1 - .55 * pore)[..., None]; return c, -pore + .12 * fine, pore

def woods():
    c, h, p = timber(1024, '2e160d', '4c2616', '6b3a22', .45, 1); save('mahogany', c, h, .5, .30 + .25 * p + .06 * noise(1024, 1024, 40, 60, 5))
    c, h, p = timber(1024, '1e120b', '41291a', '65442b', .8, 2); save('walnut', c, h, .7, .42 + .25 * p + .06 * noise(1024, 1024, 40, 60, 6))

def parquet():
    q, n = 64, 5; N = q * 4 * n; y, x = np.mgrid[:N, :N]; i, j = x // q, y // q; k = (i - j) % (2 * n); flat = k < n; along = np.where(flat, k, 2 * n - 1 - k)
    a0, b0 = np.where(flat, i - k, i), np.where(flat, j, j - along); m = 4 * n; idn = (a0 % m) * 97 + (b0 % m) * 13 + flat * 7919; R = np.random.default_rng(4).random((20000, 4))[idn]
    u = np.where(flat, k * q + x % q, along * q + y % q); v = np.where(flat, y % q, x % q); c0, h0, p0 = timber(1024, '2a180d', '5a371f', '86582f', .7, 3); s = lambda t: t[(v + (R[..., 0] * 1024).astype(int)) % 1024, (u + (R[..., 1] * 1024).astype(int)) % 1024]
    c = s(c0) * (.72 + .5 * R[..., 2])[..., None]; e = np.minimum(np.minimum(v, q - 1 - v), np.minimum(u, n * q - 1 - u)); gap = 1 - step(0, 1.8, e); c *= (1 - .8 * gap)[..., None]; worn = noise(N, N, 60, 60, 41); save('parquet', c, s(h0) * .4 - gap * 2 + step(0, 6, e) * .5 + (R[..., 3] - .5) * .2, .5, .34 + .1 * worn + .3 * gap + .15 * s(p0))

def damask():
    """Wallpaper: a woven pattern of leaves in two greens of nearly one colour, the pattern a little shinier than the ground."""
    W, H = 768, 1152; k = 2; im = Image.new('L', (W * k, H * k), 0); d = ImageDraw.Draw(im)
    def leaf(x, y, a, l, w, v=255, c=None):
        c = mid[0]
        t = np.linspace(0, 1, 24); s = np.sin(np.pi * t ** .8) * w / 2; bend = .18 * l * np.sin(np.pi * t)
        for side in (1, -1):
            px = np.r_[t * l, (t * l)[::-1]]; py = np.r_[s + bend, (-s + bend)[::-1]]; X = c + side * (x - c + px * np.cos(a) - py * np.sin(a)); Y = y - (px * np.sin(a) + py * np.cos(a))
            for ox in (-W, 0, W):
                for oy in (-H, 0, H): d.polygon([((p + ox) * k, (q + oy) * k) for p, q in zip(X, Y)], fill=v)
    mid = [0]
    def motif(cx, cy):
        mid[0] = cx
        for a, l, w in ((1.55, 200, 62), (1.15, 175, 52), (.78, 150, 46), (.38, 128, 40), (0, 104, 34), (-.4, 84, 26), (-.85, 66, 22)): leaf(cx + 6, cy, a, l, w)
        for a, l, w in ((1.55, 120, 24), (1.12, 105, 18), (.76, 90, 16), (.36, 74, 13), (0, 58, 10)): leaf(cx + 8, cy, a, l, w, 0)
        for a, l, w in ((1.5, 88, 22), (1.0, 70, 18), (.5, 52, 15)): leaf(cx + 3, cy + 150, a, l, w)
        for i in range(9):                                                 # the ogee that frames it
            t = i / 9; X = 168 * np.sin(np.pi * t) ** .8; Y = 235 - t * 470; leaf(cx + X, cy - 45 + Y, 2.2 - 1.5 * t, 58, 17)
        for r, v in ((20, 255), (12, 0), (6, 255)): d.ellipse([(cx - r) * k, (cy + 24 - r) * k, (cx + r) * k, (cy + 24 + r) * k], fill=v)
    motif(W / 4, H / 4); motif(W * 3 / 4, H * 3 / 4)
    m = np.asarray(im.filter(ImageFilter.GaussianBlur(1.2)).resize((W, H), Image.LANCZOS)) / 255.; weave = noise(H, W, .7, 9, 51) * .5 + noise(H, W, 9, .7, 52) * .5; age = noise(H, W, 160, 120, 53)
    c = mix(rgb('1c2f27'), rgb('38513f'), m * .85 + .05 * weave) * (1 + .09 * weave + .08 * age)[..., None]; save('damask', c, m * 1.2 + weave * .25, .5, .86 - .34 * m + .05 * weave)

def rug():
    W, H = 2048, 1280; k = 1; im = Image.new('RGB', (W, H)); d = ImageDraw.Draw(im); C = dict(r='6b2119', w='4a1712', n='18222e', b='2f4150', g='a8854c', i='c9b48a', d='26150f', o='3d4a34')
    def rect(i, f): d.rectangle([i, i, W - 1 - i, H - 1 - i], fill='#' + C[f])
    def flower(x, y, r, a='i', b='r', c='g', p=8):
        for q in range(p): t = q * 2 * np.pi / p; X, Y = x + np.cos(t) * r * .62, y + np.sin(t) * r * .62; d.ellipse([X - r * .36, Y - r * .36, X + r * .36, Y + r * .36], fill='#' + C[a])
        d.ellipse([x - r * .5, y - r * .5, x + r * .5, y + r * .5], fill='#' + C[b]); d.ellipse([x - r * .24, y - r * .24, x + r * .24, y + r * .24], fill='#' + C[c])
    def vine(P, f, w=5): d.line([tuple(p) for p in P], fill='#' + C[f], width=w, joint='curve')
    def sprig(x, y, a, l, f):
        X, Y = x + np.cos(a) * l, y + np.sin(a) * l; nx, ny = -np.sin(a) * l * .28, np.cos(a) * l * .28; mx, my = (x + X) / 2, (y + Y) / 2; d.polygon([(x, y), (mx + nx, my + ny), (X, Y), (mx - nx, my - ny)], fill='#' + C[f])
    rect(0, 'd'); rect(14, 'n'); rect(24, 'g'); rect(30, 'w'); rect(70, 'g'); rect(76, 'n'); rect(226, 'g'); rect(232, 'w'); rect(270, 'g'); rect(276, 'r')
    for i in (50, 251):                                                      # narrow borders: a running row of small flowers
        for x in np.linspace(i, W - i, round((W - 2 * i) / 44) + 1):
            for y in (i, H - i): flower(x, y, 13, 'g', 'n', 'i', 6)
        for y in np.linspace(i, H - i, round((H - 2 * i) / 44) + 1):
            for x in (i, W - i): flower(x, y, 13, 'g', 'n', 'i', 6)
    m = 151
    for (n, at) in ((14, lambda t, o: (m + t * (W - 2 * m), m + o)), (14, lambda t, o: (m + t * (W - 2 * m), H - m - o)), (8, lambda t, o: (m + o, m + t * (H - 2 * m))), (8, lambda t, o: (W - m - o, m + t * (H - 2 * m)))):      # main border: a vine with large flowers
        t = np.linspace(0, 1, 60 * n); vine([at(q, 38 * np.sin(q * n * np.pi)) for q in t], 'g', 5)
        for j in range(n + 1): flower(*at(j / n, 0), 37 if j % 2 else 30, 'i' if j % 2 else 'g', 'r', 'n', 8)
        for j in range(n):
            x, y = at((j + .5) / n, 34 * (1 if j % 2 == 0 else -1)); flower(x, y, 17, 'r', 'i', 'n', 6)
            for a in range(4): sprig(x, y, a * np.pi / 2 + .8, 40, 'o' if a % 2 else 'b')
    cx, cy = W / 2, H / 2; lo = 290
    for gx in range(13):                                                     # the field: a lattice of flowers and leaves
        for gy in range(8):
            x, y = lo + 24 + gx * (W - 2 * lo - 48) / 12, lo + 24 + gy * (H - 2 * lo - 48) / 7; odd = (gx + gy) % 2
            for a in range(4): sprig(x, y, a * np.pi / 2 + np.pi / 4 * odd, 50, 'o' if odd else 'b')
            flower(x, y, 20 if odd else 26, 'g' if odd else 'i', 'n' if odd else 'w', 'g', 7)
    def med(r, f, lob=16, amp=.06):
        t = np.linspace(0, 2 * np.pi, 361); q = r * (1 + amp * np.abs(np.sin(t * lob / 2))); d.polygon([(cx + 1.55 * a * np.cos(b), cy + a * np.sin(b)) for a, b in zip(q, t)], fill='#' + C[f])
    for r, f in ((292, 'g'), (284, 'n'), (222, 'g'), (215, 'w'), (140, 'g'), (134, 'n'), (78, 'g'), (73, 'r')): med(r, f)
    for n, r, z, a in ((22, 253, 21, 'i'), (18, 178, 25, 'g'), (12, 106, 20, 'i')):
        for q in range(n): t = q * 2 * np.pi / n; x, y = cx + 1.55 * r * np.cos(t), cy + r * np.sin(t); [sprig(x, y, t + s, 36, 'b' if n != 18 else 'o') for s in (1.57, -1.57)]; flower(x, y, z, a, 'r', 'g', 7)
    flower(cx, cy, 58, 'i', 'n', 'g', 12)
    for sx in (1, -1):
        for sy in (1, -1):                                                    # corner pieces
            for r, f in ((330, 'g'), (322, 'n'), (240, 'g'), (234, 'w')): X, Y = (276 if sx > 0 else W - 276), (276 if sy > 0 else H - 276); t = np.linspace(0, np.pi / 2, 40); q = r * (1 + .05 * np.abs(np.sin(t * 8))); d.polygon([(X, Y)] + [(X + sx * 1.3 * a * np.cos(b), Y + sy * a * np.sin(b)) for a, b in zip(q, t)], fill='#' + C[f])
            for q in range(6): t = (q + .5) * np.pi / 12; flower(X + sx * 1.3 * 282 * np.cos(t), Y + sy * 282 * np.sin(t), 22, 'i' if q % 2 else 'g', 'r', 'g', 7)
            for q in range(3): t = (q + .5) * np.pi / 6; flower(X + sx * 1.3 * 150 * np.cos(t), Y + sy * 150 * np.sin(t), 28, 'g', 'n', 'i', 8)
    a = (np.asarray(im.filter(ImageFilter.GaussianBlur(1))) / 255.) ** 1.; a = a[::2, ::2].repeat(2, 0).repeat(2, 1) * .5 + a * .5                      # knots
    y, x = np.mgrid[:H, :W]; knot = np.sin(x * np.pi / 2) * .5 + np.sin(y * np.pi / 3) * .5; pile = noise(H, W, 1.2, 1.2, 61); wear = noise(H, W, 130, 170, 62); abrash = noise(H, W, 14, 1600, 63)
    a = a * (1 + .10 * abrash + .10 * pile + .07 * knot)[..., None]; a = mix(a, rgb('6e5a45'), step(.5, 1.6, wear) * .35); save('rug', a, knot * .5 + pile * .5, .35)

def hides():
    n = 1024; y, x = np.mgrid[:n, :n]; P = np.random.default_rng(7).random((2600, 2)) * n; best = np.full((n, n), 1e9); nxt = best.copy()          # the pebbled grain of leather
    for px, py in P:
        r = 42; xs, ys = np.arange(int(px) - r, int(px) + r), np.arange(int(py) - r, int(py) + r); D = np.hypot(xs[None] - px, ys[:, None] - py); I = np.ix_(ys % n, xs % n); b, s = best[I], nxt[I]; nxt[I] = np.where(D < b, b, np.minimum(s, D)); best[I] = np.minimum(b, D)
    edge = step(0, 7, nxt - best); wear = noise(n, n, 110, 110, 71); mot = noise(n, n, 18, 18, 72); c = mix(rgb('260f0a'), rgb('4e2015'), .45 + .4 * mot + .3 * wear); c = mix(c, rgb('7d4427'), step(.5, 1.7, wear) * .5) * (.78 + .22 * edge)[..., None]; save('leather', c, edge + .1 * mot, .9, .40 + .12 * mot + .2 * (1 - edge) - .08 * wear)
    f = noise(512, 512, 1.1, 1.1, 73); z = noise(512, 512, 70, 24, 74); save('velvet', mix(rgb('3a100e'), rgb('5c1c17'), .5 + .35 * z + .12 * f), f, .5)
    f = noise(512, 512, .8, 6, 75) + noise(512, 512, 6, .8, 76); save('silk', mix(rgb('c9a66a'), rgb('e6cc96'), .5 + .3 * f), f, .3)

def stones():
    n = 1024; w = noise(n, n, 120, 120, 81) * 90 + noise(n, n, 40, 40, 82) * 26; v = np.zeros((n, n))
    for s, a, t in ((90, 1, .05), (45, .6, .07), (22, .35, .09)): v = np.maximum(v, a * (1 - step(0, t, np.abs(warp(noise(n, n, s, s * 1.8, s), w * .4, w * .3)))))
    c = mix(rgb('0f1713'), rgb('24362c'), .5 + .5 * noise(n, n, 60, 60, 83)); c = mix(c, rgb('9fae9a'), v * .75); save('marble', c, v * .1, .2)
    W, H = 512, 384; y, x = np.mgrid[:H, :W]; r = y // 48; X = (x + (r % 2) * 64) % W; b = X // 128; R = np.random.default_rng(8).random((8, 4))[r, b]; e = np.minimum(np.minimum(X % 128, 127 - X % 128), np.minimum(y % 48, 47 - y % 48)) + noise(H, W, 5, 5, 84); m = step(2, 6, e); soot = noise(H, W, 60, 60, 85); g = noise(H, W, 2, 2, 86)
    c = mix(rgb('3a332c'), mix(rgb('4a2216'), rgb('7a3b22'), R), m) * (.62 + .2 * soot + .12 * g)[..., None]; save('brick', c, m + .3 * g, 1.2)
    f = noise(512, 512, 26, 26, 87) * .6 + noise(512, 512, 5, 5, 88) * .3; save('plaster', mix(rgb('b0a88f'), rgb('beb69e'), .5 + .35 * f), f, .25)

def spines():
    """Sixteen by two book spines: cloth and leather, raised bands, gilt lines and a lettering panel."""
    W, H = 2048, 1024; im = Image.new('RGB', (W, H)); d = ImageDraw.Draw(im); q = np.random.default_rng(9); cols = '4a1d16 5a2a1c 1d3026 233a2e 1b2536 24324a 5b4020 6e5330 33211a 2a2320 54262a 3d3a2c 6a5a3c 1f2a2a 4d331f 2e1c22'.split(); bump = Image.new('L', (W, H), 90); e = ImageDraw.Draw(bump)
    for i in range(32):
        x, y = i % 16 * 128, i // 16 * 512; d.rectangle([x, y, x + 127, y + 511], fill='#' + cols[q.integers(16)]); gold = ['#b08a45', '#c29a50', '#8d7040', '#cbb27a'][q.integers(4)]; style = q.integers(4); bands = [70, 170, 290, 400] if style < 3 else [40, 460]
        for b in bands:
            if style < 2: e.rectangle([x, y + b - 7, x + 127, y + b + 7], fill=220); d.rectangle([x, y + b - 7, x + 127, y + b + 7], fill=tuple(int(c * 1.12) for c in im.getpixel((x + 4, y + 4))))
            for o in ((-12, 12) if style < 2 else (-3, 3)): d.line([x, y + b + o, x + 127, y + b + o], fill=gold, width=3)
        if style != 1: d.rectangle([x + 6, y + 88, x + 121, y + 152], fill=['#1a1210', '#5a1c14', '#1c2a20', '#2a2018'][q.integers(4)], outline=gold, width=2)
        for r in range(q.integers(2, 4)): w = q.integers(40, 92); yy = y + 100 + r * 17; t = x + 64 - w // 2; [d.rectangle([t + s, yy, t + s + q.integers(5, 9), yy + 8], fill=gold) for s in range(0, w, 11)]
        if style in (0, 2): X, Y = x + 64, y + 235; d.polygon([(X, Y - 22), (X + 13, Y), (X, Y + 22), (X - 13, Y)], outline=gold); d.ellipse([X - 4, Y - 4, X + 4, Y + 4], fill=gold)
        w = q.integers(30, 60); d.rectangle([x + 64 - w // 2, y + 440, x + 64 + w // 2, y + 446], fill=gold)
    a = np.asarray(im) / 255.; g = noise(H, W, 1.5, 1.5, 91); wear = noise(H, W, 40, 30, 92); xx = np.arange(W) % 128; edge = step(0, 16, np.minimum(xx, 127 - xx))[None]; a = a * (.92 + .1 * g + .1 * wear)[..., None] * (.55 + .45 * edge)[..., None]; save('spines', a, np.asarray(bump.filter(ImageFilter.GaussianBlur(2))) / 255. * 3 + .15 * g, .6)

def harbour():
    """A wet winter dusk over the quays, through rain on the glass."""
    W, H = 1024, 2048; y = np.linspace(0, 1, H)[:, None] * np.ones((1, W)); c = mix(rgb('101c33'), rgb('3b5374'), step(0, .62, y)); c = mix(c, rgb('8c7f80'), step(.42, .66, y) * .55); cloud = noise(H, W, 60, 300, 101); c *= (1 + .16 * cloud)[..., None]
    im = Image.fromarray(np.uint8(np.clip(c, 0, 1) * 255)); d = ImageDraw.Draw(im); q = np.random.default_rng(10); hz = int(H * .68); x = 0
    while x < W: w = q.integers(50, 140); h = q.integers(40, 150); d.rectangle([x, hz - h, x + w, hz + 60], fill=(28, 36, 52)); x += w
    for X, s in ((190, 1), (640, 1.25), (880, .8)):                             # cranes
        b = lambda *p, w=9: d.line([(X + a * s, hz - e * s) for a, e in p], fill=(20, 27, 41), width=int(w * s)); b((0, 0), (12, 300)); b((60, 0), (48, 300)); b((30, 290), (210, 520)); b((30, 290), (-50, 330)); b((30, 420), (210, 520), w=4); b((30, 290), (30, 420)); b((205, 516), (205, 330), w=3); [b((2 + i * 12, i * 75), (58 - i * 3, 75 + i * 75), w=4) for i in range(4)]
    d.rectangle([0, hz + 50, W, H], fill=(22, 31, 46)); im = im.filter(ImageFilter.GaussianBlur(6)); a = np.asarray(im) / 255.; glow = np.zeros((H, W, 3)); Y, X = np.mgrid[:H, :W]
    for i in range(26):
        px, py = q.integers(0, W), hz - q.integers(-40, 150); col = np.array([[1, .66, .3], [1, .8, .5], [1, .5, .25], [.6, .9, .75]][q.choice(4, p=[.45, .35, .12, .08])]); r = q.integers(9, 22); D = np.hypot(X - px, Y - py); glow += (1 - step(r - 2, r + 2, D))[..., None] * col * .9 + (np.exp(-(D / (r * 3.2)) ** 2) * .22)[..., None] * col
        if py > hz - 60: glow += ((np.abs(X - px) < r * .7) * step(hz + 60, hz + 90, Y) * np.exp(-(Y - hz - 60) / 240.) * (.7 + .3 * np.sin(Y / 23. + 3 * np.sin(Y / 61.))))[..., None] * col * .16
    a = a * .8 + glow; drop = np.zeros((H, W)); Q = np.random.default_rng(12)
    for i in range(900): px, py, r = Q.integers(0, W), Q.integers(0, H), Q.random() ** 3 * 9 + 2.5; xs = slice(max(0, int(px - r)), int(px + r) + 1); ys = slice(max(0, int(py - r * 1.3)), int(py + r * 1.3) + 1); D = np.hypot(X[ys, xs] - px, (Y[ys, xs] - py) / 1.25) / r; drop[ys, xs] = np.maximum(drop[ys, xs], np.sqrt(np.clip(1 - D * D, 0, 1)))
    for i in range(34):                                                         # runs
        px, py, l = Q.integers(0, W), Q.integers(-200, H), Q.integers(200, 800); yy = np.arange(max(0, py), min(H, py + l)); xx = (px + 5 * np.sin(yy / 37. + i) + 3 * np.sin(yy / 11.)).astype(int)
        for o in (-1, 0, 1): drop[yy, (xx + o) % W] = np.maximum(drop[yy, (xx + o) % W], .5)
    gy = np.gradient(drop, axis=0); m = drop[..., None]; b = a * (1 - .25 * m) + np.clip(-gy, 0, .5)[..., None] * -.25 + np.clip(gy, 0, .5)[..., None] * np.array([.5, .6, .75]); save('harbour', b)

def plate():
    im = Image.new('RGB', (2048, 256), '#d8ab55'); d = ImageDraw.Draw(im); f = lambda s, b=0: ImageFont.truetype('/System/Library/Fonts/Supplemental/AmericanTypewriter.ttc', s, index=b); d.rectangle([16, 16, 2031, 239], outline='#4a3310', width=5); d.text((1024, 98), 'S.S. GABRIELLE', '#2e1f08', f(108, 1), 'mm', stroke_width=3, stroke_fill='#2e1f08'); d.text((1024, 190), 'Length 432 feet     Beam 45 feet     Scale 1 to 100', '#2e1f08', f(54), 'mm')
    for x in (44, 2004):
        for y in (44, 212): d.ellipse([x - 9, y - 9, x + 9, y + 9], fill='#5a4218')
    im.save(f'{OUT}/plate.webp', quality=88); n = 512; im = Image.new('RGB', (n, n), '#e8dcc0'); d = ImageDraw.Draw(im); d.ellipse([6, 6, n - 6, n - 6], outline='#2a2018', width=5); num = 'XII I II III IIII V VI VII VIII IX X XI'.split()          # clock face
    for i in range(60): a = i * np.pi / 30; r = 236 if i % 5 else 228; d.line([256 + r * np.sin(a), 256 - r * np.cos(a), 256 + 244 * np.sin(a), 256 - 244 * np.cos(a)], fill='#1c140e', width=3 if i % 5 else 8)
    for i, s in enumerate(num): a = i * np.pi / 6; d.text((256 + 192 * np.sin(a), 256 - 192 * np.cos(a)), s, '#1c140e', f(46, 1), 'mm')
    for a, l, w in ((5.42 * np.pi / 6 + .0, 118, 13), (25 * np.pi / 30, 178, 8)): d.line([256 - 24 * np.sin(a), 256 + 24 * np.cos(a), 256 + l * np.sin(a), 256 - l * np.cos(a)], fill='#120c08', width=w)
    d.ellipse([244, 244, 268, 268], fill='#120c08'); im.save(f'{OUT}/clock.webp', quality=86)
    W, H = 1024, 512; Y, X = np.mgrid[:H, :W]; n = lambda s, k: noise(H, W, s, s, k); land = n(70, 111) + .4 * n(24, 112) + .15 * n(8, 113) - .15 + 1.6 * step(.88, .97, Y / H); c = mix(rgb('8a9a86'), rgb('b89a62'), step(0, .06, land)); c = mix(c, rgb('4a3520'), (1 - step(0, .05, np.abs(land))) * .8); g = ((X % 85 < 1.5) | (Y % 64 < 1.5)); c[g] *= .8; save('globe', c * (1 + .06 * n(3, 114))[..., None])       # an old globe, not to be steered by
    W, H = 724, 1024; im = Image.new('RGB', (W, H), '#e6dabd'); d = ImageDraw.Draw(im); q = np.random.default_rng(13); d.text((W / 2, 90), 'STARKWEATHER-MOORE EXPEDITION', '#2a2119', f(34, 1), 'mm'); d.line([90, 122, W - 90, 122], fill='#2a2119', width=2); y = 170
    for i in range(24):                                                          # a typed page
        x = 80
        while x < W - (90 if i % 6 != 5 else 380): w = int(q.integers(2, 9)) * 11; d.rectangle([x, y, x + w - 5, y + 9], fill='#5a4e42'); x += w + 9
        y += 32 if i % 6 != 5 else 52
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(.8))) / 255.; save('page', a * (1 + .03 * noise(H, W, 40, 40, 14))[..., None])

if __name__ == '__main__':
    import sys; from multiprocessing import Pool; os.makedirs(OUT, exist_ok=True); F = [woods, parquet, damask, rug, hides, stones, spines, harbour, plate]; F = [f for f in F if len(sys.argv) < 2 or f.__name__ in sys.argv[1:]]
    with Pool(len(F)) as p: [r.get() for r in [p.apply_async(f) for f in F]]
    print(sum(os.path.getsize(f'{OUT}/{f}') for f in os.listdir(OUT)) // 1000, 'KB', sorted(os.listdir(OUT)))
