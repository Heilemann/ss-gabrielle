"""raw/*.png -> the JPEG sheets the model uses: evens out broad light and shade, and makes the plain ones tile."""
import glob, os, numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
H = os.path.dirname(os.path.abspath(__file__)); ATLAS = {'crates', 'chart', 'dials', 'radio', 'papers'}
KEEP = {'lino', 'mahogany', 'wool'}                                      # pattern already repeats edge to edge: blend only a sliver
def tile(a, b):
    """Cross-fade the last b pixels into the first b, across then down."""
    for ax in (1, 0):
        a = np.moveaxis(a, ax, 0); n = len(a); w = np.linspace(0, 1, b)[:, None, None]; w = w*w*(3-2*w)
        out = a[:n-b].copy(); out[:b] = a[:b]*w+a[n-b:]*(1-w); a = np.moveaxis(out, 0, ax)
    return a
for f in sorted(glob.glob(H+'/raw/*.png')):
    k = os.path.basename(f)[:-4]; a = np.asarray(Image.open(f).convert('RGB'), float)
    if k not in ATLAS:
        low = np.dstack([gaussian_filter(a[..., c], 170, mode='wrap') for c in range(3)]); a = a*(.25+.75*a.mean((0, 1))/np.maximum(low, 8)); a = tile(a, 24 if k in KEEP else 110)
    im = Image.fromarray(np.clip(a, 0, 255).astype('uint8')).resize((1024, 1024), Image.LANCZOS)
    if k == 'steel_grey': g = np.asarray(im.convert('L'), float); im = Image.fromarray(np.clip(228+(g-g.mean())*1.1, 0, 255).astype('uint8')).convert('RGB')    # near-white base, coloured by each material's tint
    im.save(f'{H}/{k}.jpg', quality=84, optimize=True)

# ---- atlases: trim margins, and set the printed papers in real type
from PIL import ImageDraw, ImageFont
import calendar
def cells(im): w = im.width//2; return [im.crop((x, y, x+w, y+w)) for y in (0, w) for x in (0, w)]
def grid(cs):
    s = Image.new('RGB', (1024, 1024))
    for i, c in enumerate(cs): s.paste(c.resize((512, 512), Image.LANCZOS), (i % 2*512, i//2*512))
    return s
raw = lambda k: Image.open(f'{H}/raw/{k}.png').convert('RGB')
def trim(c):
    a = np.asarray(c, float); wood = (a.max(2)-a.min(2)) > 45; x = np.where(wood[:, :].mean(0) > .72)[0]; y = np.where(wood.mean(1) > .72)[0]; return c.crop((x[0]+2, y[0]+2, x[-1]-1, y[-1]-1))
grid([trim(c) for c in cells(raw('crates'))]).save(H+'/crates.jpg', quality=86)
c = raw('chart'); m = int(c.width*.035); c.crop((m, m, c.width-m, c.width-m)).resize((1024, 1024), Image.LANCZOS).save(H+'/chart.jpg', quality=86)
def font(s, bold=False, face='/System/Library/Fonts/Supplemental/Courier New'): return ImageFont.truetype(face+(' Bold' if bold else '')+'.ttf', s)
paper = Image.open(H+'/canvas.jpg').resize((512, 512)); old = Image.fromarray((np.asarray(paper, float)*(.93, .87, .74)).clip(0, 255).astype('uint8'))
serif = '/System/Library/Fonts/Supplemental/Times New Roman'
def sheet(title, sub, rows):
    c = old.copy(); d = ImageDraw.Draw(c); ink = (38, 34, 40)
    d.text((256, 34), 'S.S. GABRIELLE', font=font(26, 1), fill=ink, anchor='mm'); d.text((256, 72), title, font=font(34, 1), fill=ink, anchor='mm'); d.line((110, 94, 402, 94), fill=ink, width=2)
    d.text((256, 114), sub, font=font(17), fill=ink, anchor='mm')
    for i, r in enumerate(rows): d.text((40, 150+i*(340/len(rows))), r, font=font(19), fill=ink)
    return c
cal = old.copy(); d = ImageDraw.Draw(cal); d.rectangle((0, 0, 512, 104), fill=(122, 34, 30)); d.text((256, 54), 'SEPTEMBER 1933', font=font(50, 1, serif), fill=(240, 228, 200), anchor='mm')
for i, n in enumerate('SUN MON TUE WED THU FRI SAT'.split()): d.text((40+i*72, 132), n, font=font(22, 1, serif), fill=(122, 34, 30), anchor='mm')
for r, wk in enumerate(calendar.Calendar(6).monthdayscalendar(1933, 9)):
    for i, n in enumerate(wk):
        if n: d.text((40+i*72, 185+r*66), str(n), font=font(42, 1, serif), fill=(122, 34, 30) if i == 0 else (30, 28, 32), anchor='mm')
watch = sheet('WATCH BILL', 'at sea, until further notice', ['0000-0400  Second Mate', '0400-0800  First Mate', '0800-1200  Third Mate', '1200-1600  Second Mate', '1600-2000  First Mate', '2000-2400  Third Mate', '', 'Lookout and helm relieved', 'every two hours. Ice lookout', 'doubled south of 55 S.'])
boats = sheet('BOAT STATIONS', 'seven short blasts and one long', ['No. 1  stbd fwd   First Mate', 'No. 2  port fwd   Second Mate', 'No. 3  stbd aft   Third Mate', 'No. 4  port aft   Boatswain', '', 'Muster on the boat deck in', 'warm clothing and lifebelt.', 'No person to enter a boat', 'before the order is given.'])
ph = cells(raw('papers'))[2]; q = ph.width; grid([cal, watch, ph.crop((int(q*.02), int(q*.02), int(q*.98), int(q*.98))), boats]).save(H+'/papers.jpg', quality=88)
# the Swedish merchant flag: she is on the Swedish register
fl = Image.new('RGB', (1024, 640), (38, 78, 128)); d = ImageDraw.Draw(fl); q = 1024/16
d.rectangle((5*q, 0, 7*q, 640), fill=(216, 172, 52)); d.rectangle((0, 4*q, 1024, 6*q), fill=(216, 172, 52))
fl.resize((1024, 512)).save(H+'/ensign.jpg', quality=88)
# the expedition's flag: the Starkweather-Moore emblem on white. Also the site's icon.
em = Image.open(H+'/raw/emblem.png').convert('RGBA'); em = em.crop(em.getbbox()); em.resize((96, 96), Image.LANCZOS).save(H+'/icon.png')
fl = Image.new('RGB', (1024, 560), (232, 229, 218)); em = em.resize((510, 510), Image.LANCZOS); fl.paste(em, (257, 25), em)
fl.resize((1024, 512), Image.LANCZOS).save(H+'/expedition.jpg', quality=90)
