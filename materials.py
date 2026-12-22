"""Every material on the ship: which sheet it uses, how many metres one repeat covers, its tint and finish.
A sheet of None is plain colour. 'atlas' sheets are placed picture by picture with panel(), crate() and dial() in build.py."""
#            sheet          metres  tint (sRGB)         metal rough
MAT = {
 'hull':     ('hull_black',   6.0, (1, 1, 1),            0, .62),
 'bottom':   ('hull_red',     6.0, (1, 1, 1),            0, .85),
 'deck':     ('planks',       2.4, (1, 1, 1),            0, .9),     # laid pine: weather decks
 'plate':    ('plate_deck',   4.0, (1, 1, 1),            0, .85),    # steel decks below, tank tops
 'wall':     ('house_white',  3.2, (1, 1, 1),            0, .6),
 'ceiling':  ('house_white',  3.2, (.97, .96, .92),      0, .7),
 'dado':     ('steel_grey',   1.5, (.33, .43, .36),      0, .55),    # green gloss lower wall
 'bulkhead': ('steel_grey',   3.0, (.74, .75, .72),     0, .8),
 'steel':    ('steel_grey',   1.5, (.60, .62, .63),      .1, .6),
 'white':    ('steel_grey',   1.5, (.95, .94, .90),     0, .55),    # white painted fittings, rails, bed frames, enamel
 'buff':     ('steel_grey',   1.5, (.86, .70, .45),     0, .6),     # masts, ventilators, derricks
 'redlead':  ('steel_grey',   1.5, (.62, .20, .14),     0, .65),    # ventilator mouths, machinery guards, buckets
 'metal':    ('steel_grey',   1.0, (.27, .28, .30),        .5, .5),    # bare or black iron
 'brass':    (None,           1, (.72, .56, .27),        .85, .32),
 'copper':   (None,           1, (.66, .38, .25),        .8, .35),
 'glass':    (None,           1, (.12, .17, .20),        .1, .12),
 'lampglass':(None,           1, (1, .86, .58),          0, .4),     # glows (emissive in the viewer)
 'white_china':(None,         1, (.93, .92, .88),        0, .25),
 'black':    (None,           1, (.05, .05, .055),       0, .5),     # rubber, bakelite, coal
 'mast':     ('steel_grey',   1.5, (.86, .70, .45),     0, .6),
 'spar':     ('varnish',      1.2, (1, .95, .85),        0, .6),
 'wood':     ('boards',       1.6, (1, 1, 1),            0, .9),     # rough boards: tween hatches, dunnage, crates seen end-on
 'tarp':     ('tarpaulin',    3.0, (1, 1, 1),            0, .95),
 'panel':    ('mahogany',     2.0, (1, 1, 1),            0, .4),     # captain's and owner's rooms, officers' mess
 'furniture':('varnish',      1.2, (1, 1, 1),            0, .45),
 'door':     ('varnish',      1.2, (.95, .88, .8),       0, .45),
 'lino':     ('lino',         2.44, (1, 1, 1),           0, .45),
 'tile':     ('tile',         1.0, (1, 1, 1),            0, .4),
 'engine':   ('engine_green', 2.0, (1, 1, 1),            .2, .45),
 'lagging':  ('lagging',      2.4, (1, 1, 1),            0, .9),
 'boiler':   ('soot_steel',   2.5, (1, .97, .94),     .3, .6),
 'stack':    ('soot_steel',   3.0, (1, 1, 1),            0, .75),
 'wool':     ('wool',         1.0, (1, 1, 1),            0, 1),
 'canvas':   ('canvas',       1.0, (1, 1, 1),            0, .95),
 'leather':  ('canvas',       1.0, (.32, .16, .1),       0, .5),
 'boat':     ('steel_grey',   1.5, (.95, .94, .90),     0, .6),
 'rope':     ('canvas',       .3, (.75, .6, .4),         0, 1),
 'wire':     (None,           1, (.12, .12, .13),        0, .8),
 'paint_white':(None,         1, (.92, .91, .86),        0, .6),     # lettering, draught marks
 'sacking':  ('canvas',       1.0, (.72, .63, .50),     0, 1),
 'alloy':    (None,           1, (.74, .76, .77),        .55, .42),   # anodised aeroplane skin
 'yellow':   ('steel_grey',   1.5, (.95, .74, .10),     0, .5),     # gasoline drums, aeroplane wings
 'orange':   ('steel_grey',   1.5, (.86, .36, .10),     0, .5),
 'fur':      (None,           1, (.36, .35, .34),       0, 1),
 'furdark':  (None,           1, (.13, .12, .12),       0, 1),
 'furpale':  (None,           1, (.80, .76, .69),       0, 1),
 'ensign':   ('ensign',       1, (1, 1, 1),              0, .95),
 # atlases: 2 x 2 cells 'tl','tr','bl','br', or 'all'
 'crates':   ('crates',       1, (1, 1, 1),              0, .9),     # tl expedition, tr pemmican, bl fragile instruments, br keep dry
 'chart':    ('chart',        1, (1, 1, 1),              0, .9),     # all: Ross Sea chart
 'dials':    ('dials',        1, (1, 1, 1),              0, .35),    # tl clock, tr engine telegraph, bl compass card, br pressure gauge
 'radio':    ('radio',        1, (1, 1, 1),              0, .5),     # all: transmitter panel
 'papers':   ('papers',       1, (1, 1, 1),              0, .9),     # tl calendar, tr watch bill, bl framed ship photo, br boat stations
}
CELL = {'all': (0, 0, 1, 1), 'tl': (0, 0, .5, .5), 'tr': (.5, 0, 1, .5), 'bl': (0, .5, .5, 1), 'br': (.5, .5, 1, 1)}
