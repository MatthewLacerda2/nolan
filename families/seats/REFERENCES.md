# Seats: measured sizes

What the numbers of `kinds.py`, `upholstered/kinds.py` and `office/kinds.py` come from. The spans a seat is held to are `SPANS` in `measured.py`. This is the only file
that names a product; no maker's design is copied, only the type it is of.

The figures were read from the extracts a search engine gives of these pages, as the pages themselves could not be opened from
where this was written. Sizes in inches are given in centimetres.

## Chairs, in cm

| Chair | Type | Seat height | Seat width x depth | Over all, W x D x H | Source |
|---|---|---|---|---|---|
| Bentwood contract bistro | bentwood, stacks | 46 | | 40 x 56 x 88 | [1] |
| Grand Rapids Chair No. 14 | bentwood | 46.4 | | 40.6 x 51.4 | [2] |
| National Public Seating, Bushwick | café, stacks | 45.7 | | 54.6 x 59 x 86 | [3] |
| Resale bentwoods, several | bentwood | 43 to 49.5 | | H 84 to 91 | [4] |
| Fermob Bistro | folding, metal slats | 46 | | 42 x 50 x 82 | [5] |
| Slat metal patio folding | folding, metal slats | | | 53 x 45.7 x 83.3 | [6] |
| Sunnydaze folding bistro | folding, wooden slats | 45.7 | 45 x 41.3 | 45 x 61.6 x 96.5 | [7] |
| Lancaster bistro | woven, metal frame | 44.5 | | | [8] |
| Flash Furniture French bistro | woven, metal frame | | | 57 x 56.5 x 83.8 | [9] |
| Flash Furniture Lila | woven, stacks, low back | | | 55 x 56 to 60 x 73.7 | [10] |
| French café, woven, arms | rattan | 45.7 | 43.2 x 41.9 | 54.6 x 55.9 x 81.3, arms at 69.9 | [35] |
| Drucker, set of eight | rattan, arms | 45.7 | | 57 x 57 x 86.4, arms at 68.6 | [36] |
| Gatti, armchairs | rattan, arms | 45.7 | | 58.4 x 62.2 x 92.7 | [37] |
| Gatti, set of four | rattan | 45.7 | | 41.3 x 52 x 89.5 | [38] |
| French bistro side chair | rattan | 45 | | 48.3 x 55.9 x 81.3 | [39] |
| Annetrud industrial | sheet metal | 44 | | 45 x 52 x 85 | [11] |
| Galvanised, slatted back | sheet metal, stacks by 8 | 44.5 | | 45.7 x 50.8 x 85 | [12] |
| Sled base, two office chairs | sled | 45, 45.7 | 47.5 x 40, - | H 73.5; 62 x 59.7 x 77.5 | [13] |
| Muuto, sled base | sled | 46 | 42.5 x 40 | 53 x 48 x 78 | [14] |
| Pedestal chair of the 1950s | pedestal | 46 | | 44 x 48 x 81 | [15] |
| Oroa swivel | pedestal, disc | 50 | 50 x 48 | 58 x 60 x 79 | [16] |
| Windsor, reproduction | solid seat | 45.7 | | 47 x 47.3 x 83 | [17] |
| Windsor, bow back, 18th century | solid seat | | | 51.4 x 55.6 x 92 | [18] |
| Moab, oak, arms | joined | 45.7 | 52.7 x 43.8 | 67.3 x 56.5 x 104 | [19] |
| Mission, oak, arms | joined | 45 | 47 x 44.5 | 61 x 54.6 x 97.8 | [19] |
| Simplicity, arms | joined | 45.7 | 48.3 x 43.2 | 60.3 wide, 99 high | [19] |
| 17 Stories, arms | upholstered | 50 | | 60 x 62.5 x 85 | [20] |

What the generator draws: seats 44 to 47.5 cm high and 40 to 50 wide, backs up to 1.06 m.

## Single sizes

- **Arms**, over the floor: 63.5, 64.8 and 66.7 cm on the three oak chairs [19], 64 on the upholstered one [20]; a guide says 18
  to 23 cm over the seat [21]. The generator draws 17 to 20 over the seat, as an arm has to go under a table's top;
  a rattan armchair's are at 67 to 70 over the floor, as on the two measured [35][36].
- **Rattan chairs** are held to spans of their own (`OWN` in `measured.py`): 52 to 62 cm deep, 54 to 58.5 wide with arms and 41 to
  50 without. Their depth comes from rear legs that reach behind the seat, by eye, and a seat 43 to 47 deep, a little over the one measured.
- **Seats**, in guides: 40.6 to 50.8 cm wide and 38 to 45.7 deep [21]; 45.7 wide at the front, 39.4 at the back and 40.6 to 42
  deep [22]. So the back of a wooden seat is about 14 % narrower than its front: 6 to 22 % here, by the build.
- **Back angle**, off upright: 0 to 5 degrees formal, 10 to 15 casual [21]; 101 to 103 degrees between seat and back [23], and
  about 105 [24]. The generator draws 7.8 to 16 degrees (13
  to 17 for a rattan chair), and up to a third less the higher the back is.
- **Legs of wood**: square stock of 3.8 cm (1 1/2 in) in one plan [25] and 4.4 cm in another [26]; a Windsor's legs are
  turned from 5 cm stock [27]. **Rails** 1.9 cm thick, 3.8 to 5.7 high [25][28]. A ladder back's **slats** 0.8 cm by 6.4 [29].
- **A Windsor's legs** stand at a slant of 7 degrees both ways on a stool [30]; the angles have no set values [31].
- **Metal**: a cantilever chair's tube is 2.54 cm [32]; sled bases come in a 1.2 cm rod or 1.6 and 2.5 cm tube [33]; the frame
  of a folding bistro chair is of 0.7 cm bar [7].
- **Weight**: the outdoor rattan side chair 4.5 kg [39], a rattan armchair of the 1970s 8.6 [40]; a galvanised sheet-metal café
  chair 4.5 [41], where another shop says 21.6 of a like one, which is not believed. The generator's cane chairs come out at 2.1 to
  3.6 kg, lighter than those; its sheet-metal ones at 4.3 to 7.9.
- **A pedestal's foot** is 45 cm across [34]. The generator's is 44 to 56, as its lighter column holds a
  person who leans back.

## Stools, in cm

Read from extracts too.

| Stool | Type | Seat height | Seat | Over all, W x D x H | Source |
|---|---|---|---|---|---|
| Round wooden, ring | four legs | 76 | 43 across | 43 x 43 x 76 | [42] |
| Another, 30 in | four legs | 76 | 36.8 x 36.8 | | [42] |
| Another, backless | four legs | 76 | | 40.6 x 41.9 x 76 | [42] |
| Another, swivels, ring | four legs | 75 | | 35.6 x 35.6 x 75 | [42] |
| Another, small | four legs | 73.9 | | 34 x 34 x 73.9 | [42] |
| Flash Furniture CH-31320-30 | sheet metal, stacks | 76 | 30.5 x 30.5 | 43 x 43 x 76, 6.8 kg | [43] |
| AmeriHome loft | sheet metal, stacks | 76 | | 43 x 43 x 76, 5.7 kg | [44] |
| Uline H-9103 | sheet metal | 76 | 30.5 x 30.5 | about 4.5 kg | [45] |
| Lancaster double ring | pedestal, swivels, 9 cm pad | 74 | 35.6 across | 40.6 x 40.6 x 74 | [46] |
| Chrome pedestals, several | pedestal | | | disc of 44.8 | [47] |
| Low back, saddle | low back | 72.4 | 40.6 x 35.6 | 40.6 x 48.3 x 96.5 | [48] |
| Iron, saddle, low back | low back | 74.9 | 35.6 x 35.6 | 35.6 x 35.6 x 83.8 | [49] |
| Counter, low back | low back | 61 | 40.6 x 49.5 | H 81.3 | [50] |
| Hardwood, three legs | three legs | 45.7 | 34.3 across | | [51] |
| Elm, three legs | three legs | 45.7 | 33 across | 33 x 33 x 45.7 | [51] |
| Chinese, three splayed legs | three legs | 45.7 | | 43 x 43 x 45.7 | [51] |

- **Heights**: a counter's 61 to 68.6 and a bar's 71 to 81 in guides [52]. The generator draws 61 to 67 and 73 to 79, and low ones of
  44 to 48.5; pads and crowns add up to a centimetre.
- **Footrest**: guides differ, 23 to 30 cm under the seat [53] and 40 to 45 [54]; two 76 cm stools have theirs at 27 and 30 over the
  floor, so 46 to 49 under the seat [42]. The generator keeps to 25 to 32, as the issue decided.
- **Slatted ones for outdoors** exist in teak, 75 to 76 cm high: a seat of 51 x 33 [68], of 47.6 x 51 and of 40.6 x 39 [69]; and in
  aluminium with slats like teak, 40.6 x 40.6 x 76 [70]. No measure of a round one was found: its size is a round wooden one's.
- **Low backs** rise 9 to 24 cm over the seat [48][49][50]. The generator's rise 17 to 30.

## Benches, in cm

| Bench | Type | Seat height | Seat depth | Over all, W x D x H | Source |
|---|---|---|---|---|---|
| Arcadia | trestle, backless | 45.7 | 33 | 152 x 33 x 45.7 | [55] |
| Dining, 60 in, several | backless | 45.7 to 48 | 35.6 to 38 | 152 long, 18 to 23 kg | [56] |
| Saint Thomas | teak, arms | 45.7 | 50.8 | 150 x 53 x 91, arms at 66 | [57] |
| Arizona | teak, arms | 46 | 49.8 | 120 x 55 x 91, arms at 67 | [57] |
| Laguna | teak, arms | 43 | 43 | 152 x 58 x 89, arms at 62 | [58] |
| Castle | teak, arms | 48 | 48 | 122 x 51 x 94, arms at 71 | [57] |
| Marlboro, cedar | arms 20 over the seat, 4 ft for 2 to 3 | 43 | 43 | | [59] |
| Coney Island boardwalk, c. 1918 | wood on cast iron | 43 | | 180 x 48 x 80 | [60] |
| Aluminium, 1950s | park | 43 | | 56 deep | [61] |
| Cast iron and wood, three | park | 40.6 to 45.7 | | 124 to 140 x 56 to 61 x 76 to 81 | [62] |
| Park benches of eight feet, two | park, one with a middle arm to order | | | 244 x 55 to 69 x 81 to 84 | [71] |
| Fermob Bistro, two seats | folding, metal slats | 46 | | 88 x 50 x 82, 9 kg | [63] |
| Charles Bentley, two seats | folding, metal slats | 44.5 | | 82 x 45 x 82 | [64] |

- **How many sit on it**: a 152 cm bench is sold for three, or two to three [56]. The generator gives each person 42 to 61 cm: two on 92
  to 122 cm, three on 135 to 160, four on 168 to 175. Between arms each has 46 cm at least: two on 110 to 134, three
  on 156 to 176, four on 206 to 240, up to the eight feet of the longest measured. Its folding benches start at 92, a little over the two measured.
- **A park bench** in New York is of one of six types, most from the 1930s [65]; no drawing with sizes was found. What is made here is
  slats on cast, concrete or strap supports in general, with none of their patterns.

## Sofas and armchairs, in cm

Read from extracts too, some of them a search's own summary of several listings.

| Piece | Type | Seat height | Seat depth | Arms at | Over all, W x D x H | Source |
|---|---|---|---|---|---|---|
| Nestia | track arms, three seats | 48 | 53 | 65 | 229 x 89 x 91 | [72] |
| Craftmaster Mal | track arms | 51 | 58 | 76 | 218 x 99 x 94 | [73] |
| Craftmaster Cora | track arms | 51 | 56 | 66 | 206 x 99 x 91 | [74] |
| Track arm sofa | track arms | 44.5 | 49 | 66 | 232 x 95 x 80 | [75] |
| Chesterfield, late 20th century | tufted, two seats | 46 | | 72 | 173 x 98 x 72 | [76] |
| Chesterfield, reproduction | tufted | 46 | 58 | | 231 x 89 x 74 | [77] |
| Chesterfield, American | tufted | 51 | 56 | 81 | 274 x 97 x 81 | [78] |
| Cameron, roll arm | rolled arms, legs of 11.4, 98 kg | 51 | | 65 | 224 x 90 x 97 | [79] |
| Harlowe, roll arm | rolled arms, legs of 10.8, 71 kg | 53 | | 65 | 246 x 91 x 99 | [80] |
| Legacy | camel back, 49 kg | 53 | | 74 | 206 x 86 x 89 | [81] |
| Camelback, vintage | camel back | 49.5 | | 74 | 206 x 86 x 90 | [82] |
| Two corner sofas, five seats | corner | 53 | 60 | | 247 x 247 x 86 | [83] |
| Corner sofa, modular | corner | 43 | | | 226 x 201 x 81 | [84] |
| Corner sofa, small | corner | | | | 208 x 208 x 82 | [85] |
| Luxenberg | barrel armchair | | | | 74 x 80 x 80 | [86] |
| Club chair | armchair | | 54.6 | 57 | 77.5 x 80 x 82.5 | [87] |
| Tufted barrel chair | tub | 43.4 | | | | [88] |
| Barrel wing chair, 1910 | wing | 40.6 | | | 114 high | [89] |
| After Baumritter | open wooden arms, without its cushions | 30.5 | | 60 | 70 x 79 x 76 | [90] |
| After Kofod-Larsen | open wooden arms | 46 | | 56.5 | 69 x 84 x 86 | [91] |
| Ojai, outdoors | teak, 12.7 thick cushions | 40.6 | 71 | 63.5 | 229 wide | [92] |
| Soho, outdoors | teak club chair | | 69 | 70 | 81 wide | [93] |
| Hampstead, outdoors | teak | | 60 | 61 | 192 wide | [94] |
| Wicker sofa, all-weather | woven, aluminium frame, 37 kg | 31.8 without cushions | | 63.5 | 190.5 x 82.5 x 75.5 | [98] |
| Wicker sofa, black | woven, 22 kg | 33 without cushions | | 67 | 189 x 101.6 x 95 | [99] |
| Aluminium sofa | metal frame, 40 kg | 46 | | 68 | 230 x 76.5 x 69.6 | [100] |
| Aluminium and rope sofa | cords, 30 kg | 49, 29 without cushions | 68 | | 213 x 73 x 79 | [101] |
| Aluminium and rope, three seats | cords, 25 kg | | 63.5 | | 203 x 87 x 81 | [102] |
| Teak sofa, low | teak, arms 15 wide | 40.6 | | | 66 high, 84 deep | [103] |
| Teak sofa | teak | 45 | 54.6 | 69 | 180 wide | [104] |
| Teak corner sofa | teak | 46.7 | | | 278 x 177 x 84 | [105] |

- **What they weigh.** Seven upholstered sofas 213 cm long on frames of hardwood or of wood and board weigh 57 to 67 kg [106]; seat foam is 24 to 40 kg/m3, most
  often 29 to 32 [107]. So the cushions here stay at 35 kg/m3 and the rest is the frame's: a base weighs 130 kg/m3 and arms and backs 95, all in, set
  so that a padded sofa for three comes to about 65 kg. A woven box is 45 kg/m3 with its frame, which gives 19 to 53 kg for a straight one.
- **By eye**, as no figure was found: the least height of an arm (51 cm), the section of a flat bar (4 to 6 cm by 1), of posts, beams and boards, how broad a strand of wicker is (2.6 cm on a sofa and 1.9
  on an armchair, coarser than the real thing, for the triangles), how far apart cords are, and the rows of a Chesterfield, 10 cm apart.
- **Guides** say seats 43 to 48 high and 53 to 61 deep, 89 to 97 over all in depth, and 76 to 89 in height [95]. Club and barrel chairs run from
  71 to 94 wide, 63 to 94 deep and 74 to 104 high, their seats 41 to 48 high and their arms 56 to 65 [86][87].
- The generator draws seats 41 to 49 high and 51 to 60 deep; sofas about 116 to 305 long and up to 108 deep, a little over the deepest
  found, as is the longest; armless ones are the shortest. Armchairs are 58 to 102 wide, 102 being a broad track-armed or a tub one, over the 94 found.
- A corner sofa's return makes it 1.4 to 2.8 m deep.

## Office chairs, in cm

Read from extracts too; no page could be opened.

| Chair | Type | Seat height | Seat, W x D | Arms at | Over all, W x D x H | Source |
|---|---|---|---|---|---|---|
| Mesh, multifunction, one listing | task | 47 to 57 | 45.7 x 49.5 | 67 to 82.5 | | [108] |
| Mesh, another | task | 47 to 54.6 | 48 x 49.5 | 68.6 to 78.7 | | [108] |
| Mid-back mesh | task | | | | 64 x 61 x 107 | [109] |
| High-back mesh | task | | | | 68.6 x 48 x 124.5 | [109] |
| Boss LeatherPlus | executive, nylon base | 51 to 60 | | | 68.6 x 72.4 x 124.5 | [110] |
| Lorell Chadwick | executive, nylon base | 45 to 54 | | | 66 x 75 x 126.5 | [111] |
| Bush Studio C | executive, chrome base | | | | 68.5 x 66 x 115.5 | [112] |
| Serta, big and tall | executive | | | | 70.5 x 76.8 x 124.5 | [113] |
| State contract, high back | executive, steel base, 19 kg | 43 to 55 | | | 63.5 x 63.5 x 117 to 129 | [114] |
| Pemberly Row | conference, low, ribbed, no arms, 9 kg | 45.7 to 58.4 | | | 45.7 x 54.6 x 79 to 91.4 | [115] |
| OFM, ribbed | conference | | | | 67.3 x 64.8 x 92.7 | [116] |
| Griffin | conference, chrome base, 17.5 kg | 47 to 57 | | | 64.8 x 72.4 x 101.6 to 111.8 | [117] |
| Grey leather, polished base | conference | | | | 67.3 x 63.5 x 87.6 to 104 | [118] |
| Sculptured vinyl | drafting, nylon base | 61 to 86.4 | | | | [119] |
| Mesh back | drafting | 61.6 to 85.7 | | | | [120] |
| Mesh back, foot ring | drafting, 16.3 kg | | | | | [130] |
| Mesh, foot ring | drafting, 12.3 kg | | | | | [131] |
| Two more | drafting | 58.4 to 83.8 | | | base 63.5 | [121] |
| Oak, 1940s | wooden | | | | 59.7 x 56 x 86.4 | [122] |
| Quartersawn oak | wooden | from 45.7 | | | 44.5 x 51 x 96.5 | [122] |
| Edwardian, oak | wooden | 42 | | | 61 x 75 x 84 | [122] |
| Two more, oak | wooden | 45.7, 48.3 | | 68, 71 | H 89.5; - | [122] |

- **The seat stands in the middle of its travel**, which is what the sidecar's `seat_height` is; the range beside it is that of the gas spring, 8 to 12.5 cm, and
  19 to 25 of a drafting chair. A task seat's comes to 41 to 56 cm. The guide of the German accident insurers asks for one adjustable over 40 to 51, a seat 40 to 42 deep, 37 to 47 if it can be set,
  and 40 wide or, better, over 45 [123].
- **Arms** adjustable over 17.5 to 27.4 cm over the seat in a guideline of 2002, as a maker sums it up [124], and 17 to 27 as a university asks [125]: 18 to 24 here.
- **Back**: its top 45 cm over the seat at least, as that university asks of a task chair [125].
- **Base**: 63.5 to 71 cm across, most often 63.5 or 68.6 [126]. **Column**: a tube of 5 cm and a rod of 2.8 [126]. **Castors**: wheels of 5 cm [126]; up to 6.2 here.
- **Foot ring**: 46 to 52 cm across [127]. No figure was found for how high it is set, which its owner does: 40 to 44 cm under the seat here, by eye.
- **Arm pads**: 26 x 8.3 and 25 x 7.9 cm, of covers sold for them [128].
- **Five feet** are what that guide of the insurers calls usual. The standard for office chairs asks for a least distance from the column to the line between two feet; the
  195 mm that `STABLE` holds it to is remembered from its older edition and **unchecked**: the search confirmed no figure.
- **Tipping**: EN 1335-2 takes its tests from EN 1022 [129]; the loads are those of the stools below, with the seat at its highest and each castor pointing the way that is worst.
- **A little over what was found**, as the castors of a wide base may all point outward: how deep a task, an executive, a conference and a drafting chair are (80, 82, 79 and 77 cm at most) and how wide
  a wooden one is (75). A wooden seat's depth (51 at most) is by eye: none was found, and it is measured to the middle of a back that curves away from who sits there.
- **By eye**: how far a back stands out at the small (1.8 to 3.4 cm) and comes round at its sides, how far a seat's front falls (2.6 to 4.2), the sections of arms, bars and
  stars, the mechanism's box, its levers and its knob, a headrest's size, the density of moulded plastic with its hollows, how a wooden chair's base has five arms where many old ones have four.
- **Weight**: 7.3 kg for one mesh chair [108], and the 9, 17.5 and 19 of the table. The generator's task chairs come to 7 to 11, executives to 12 to 16, lighter than the one found,
  and drafting chairs to 8 to 13, the heaviest as the lighter of the two found [131].
- None of these is copied: a high back in rolls, a ribbed low one and a net in a frame are types that many make.

## Throw pillows

- **Square**: 18, 20 and 22 in (46, 51, 56 cm); **oblong** 12 x 20 and 14 x 22 in; **round** 14, 16 and 18 in across [96][97]. **Bolsters**: guides differ, from
  6 to 12 in across and 12 to 36 long [96]; those here are 6 to 8 by 18 to 24.
- No figure was found for how thick one is, how wide a hem or how long a fringe: 32 to 44 % of its shorter side, and 3 to 4.5 cm, by eye.

## What tips a seat

EN 1022 (2018), as a test house sums it up, tries a seat with 600 N down and 20 N outward, forwards; its 2006 edition tries a stool so
in every direction [66][67]. The loads of `STOOL` and `BENCH` in `kinds.py` are those two forces. That they bear 6 cm in from the
edge was not in the extracts: it is how the test is remembered, and unchecked. One person of 80 kg, 15 cm in from the end of a
bench, is judged by eye.

## Judged by eye

No measured figure was found for these: how far a back curves, how round a tube is bent, a turned leg's profile, the spacing of
spindles and slats, how thick a cane pole is (2.6 to 3.2 cm here), the thickness of a tube's wall (1.2 mm) and of
pressed sheet (1 mm), the width of a woven strand (1.3 to 1.6 cm here, coarser than cane), the odds of every option, and every
colour. The largest depth over all, 64 cm, is a little over the deepest found (62.5), for a deep seat with a back that leans.
The lower ends of the spans of width and depth are a little under the smallest found, too. For stools and benches: how thick a
leg, a seat, a slat, a cast or a concrete support is, how far legs splay, and the size of a ring.

## Sources

1. https://www.1stdibs.com/furniture/seating/dining-room-chairs/chair-bent-wood-contract-bistro-chair/id-f_44162672
2. https://grandrapidschair.com/?p=85
3. https://www.webstaurantstore.com/national-public-seating-bushwick-bentwood-series-black-finish-cafe-chair/386BCC23.html
4. Listings on https://www.chairish.com, "bentwood cafe chair"
5. https://thelocalproject.com.au/marketplace/bistro-metal-chair-by-fermob/ and
   https://www.lumens.com/bistro-folding-chairand-set-of-2-by-fermob-FRM1845588.html
6. https://www.athome.com/slat-metal-patio-folding-chair-black/124409986.html
7. Sunnydaze folding bistro chairs, https://www.lowes.com/pd/-/1003209986 and its neighbours
8. https://www.webstaurantstore.com/lancaster-table-seating-black-and-white-birdseye-weave-rattan-outdoor-side-chair/427CSRTBSBWB.html
9. Flash Furniture Lourdes, https://www.staples.com/product_24597100
10. https://www.officedepot.com/a/products/8088403/Flash-Furniture-Lila-Rattan-Commercial-IndoorOutdoor/
11. https://www.wayfair.co.uk/furniture/pdp/borough-wharf-u110634725.html
12. https://www.webstaurantstore.com/flash-furniture-ch-31230-bk-gg-black-stackable-galvanized-steel-chair-with-vertical-slat-back-and-drain-hole-seat/354CH31230BK.html
13. Spec sheets found by a search for "sled base chair specification"; which sheet each is from was not recorded
14. https://viva-interiors.com/en/catalogs/muuto/contract-collection/9495/page-50
15. https://www.chairish.com/product/29974612/tulip-chair-by-eero-saarinen-for-knoll-international-1956
16. https://oroa.com/products/pedestal-swivel-dining-chair-splendido-simone
17. https://garrettwade.com/product/windsor-chair-stock-9
18. https://emuseum.mountvernon.org/objects/1912/bowback-windsor-side-chair
19. https://dutchcrafters.com/Moab-Solid-Wood-Restaurant-Arm-Dining-Chair/p/76390,
    https://dutchcrafters.com/Mission-Wave-Premium-Oak-Restaurant-Arm-Chair/p/76395 and
    https://dutchcrafters.com/Amish-Simplicity-Dining-Room-Chair/p/76293
20. https://www.wayfair.co.uk/furniture/pdp/17-stories-dining-chair-kitchen-chair-velvet-armchair-upholstered-with-armrests-max-load-120-kg-metal-legs-for-dining-room-lounge-caramel-brown-and-ink-black-u110877137.html
21. A chair design guide found by a search for "dining chair standard dimensions"; which page was not recorded
22. https://woodbin.com/ref/furniture-design/chairs/
23. https://www.ikea.co.id/en/inspirations/dining-chair-size-guide-for-your-home
24. https://www.finewoodworking.com/forum/standard-angle-for-back-of-dining-chairs
25. https://www.woodworkersjournal.com/wp-content/uploads/WJ013-AC-Dining-Chairs.pdf
26. https://cdn.netboard.me/1518/files/4ecc9739c56f4dc4c9cdf44f7c91d7bb.pdf or its neighbour, an Arts and Crafts chair's cut list
27. https://woodworkersinstitute.com/smokers-bow-windsor-chair/
28. A dining chair plan for a domino joiner, found by the search of [25]
29. https://chestofbooks.com/crafts/popular-mechanics/Things-To-Make-In-Home-Workshop/Ladder-Back-Chair.html
30. https://finewoodworking.com/?p=435432
31. https://www.finewoodworking.com/2014/10/01/the-right-angles-for-a-comfortable-windsor
32. https://www.officefurniture2go.com/product/HWA098/Sled+Base+Guest+Chair+Upholstered+Seat+by+WFB+Designs.aspx
33. A wooden shell chair's spec sheet, found by the search of [13]
34. https://www.wayfair.co.uk/furniture/sb2/scandinavian-swivel-bar-stools-counter-stools-c1804848-a503~303240-a154699~590436.html
35. https://www.houzz.com/products/authentic-french-cafe-chair-prvw-vr~205140
36. https://www.designplusgallery.com/product/late-20th-century-maison-drucker-bistro-chairs-set-of-eight/
37. https://www.1stdibs.com/furniture/seating/dining-room-chairs/pair-of-maison-gatti-haussman-rattan-braided-bistro-armchairs/id-f_45897562
38. https://www.1stdibs.com/furniture/seating/dining-room-chairs/set-of-four-vintage-j-gatti-french-handmade-bistro-dining-chairs-bamboo-cane/id-f_8546423
39. https://www.williams-sonoma.com/products/french-bistro-dining-side-chair/pip-print.html
40. https://www.chairish.com/product/19564252/1970s-vintage-bistro-style-rattan-curled-woven-back-and-seat-arm-chair
41. Listings found by a search for "galvanized sheet metal stackable cafe chair weight"; which page gave which weight was not recorded
42. Listings found by a search for "bar stool dimensions seat height 30 inch round seat"; which listing gave which size was not
    recorded. Among them https://www.overstock.com/Home-Garden/Wooden-Rustic-Round-Bar-Stool-with-Footrest-for-Indoor-and-Outdoor/37030588/product.html
43. https://www.katom.com/916-CH3132030GN.html and https://www.walmart.com/ip/45025264
44. https://www.lowes.com/pd/AmeriHome-Loft-Style-30-in-Stackable-Metal-Bar-Stool-in-Black/1002957208
45. https://www.uline.com/BL_3274/Industrial-Metal-Stools
46. https://www.webstaurantstore.com/lancaster-table-seating-black-double-ring-barstool-with-3-1-2-thick-seat/164GS605BBLK.html
47. Listings on https://www.lowes.com, "pedestal bar stool"
48. https://www.overstock.com/Home-Garden/29-Low-Back-Bar-Height-Bar-Chair-Brown/43030244/product.html
49. https://www.pier1.com/products/svelte-coastal-contemporary-iron-saddle-seat-low-back-bar-stool-with-foot-rest
50. A Wayfair counter stool, found by the search of [48]
51. Listings on https://www.1stdibs.com and https://chairish.com, "three legged stool"
52. Guides on https://www.wayfair.com, https://www.roomstogo.com and others, "bar stool height"; which gave which was not recorded
53. A guide found by the search of [52]
54. https://by-crea.com/pages/footrest-height-importance, or its neighbour in that search
55. https://www.dutchcrafters.com/Amish-Arcadia-Backless-Trestle-Bench/p/74632
56. https://www.homedepot.com/p/302018406, https://www.target.com/p/farmhouse-bench-unfinished-international-concepts/-/A-53737808 and
    others of a search for "backless dining bench 60 inch"
57. https://www.overstock.com/Home-Garden/Teak-Wood-Saint-Thomas-Outdoor-Bench-5-Foot/31289949/product.html and its neighbours
58. https://www.westminsterteak.com/new/PID13811PH/Laguna Teak Bench
59. https://www.walmart.com/ip/Western-Red-Cedar-Marlboro-Garden-Bench/793953835
60. https://www.brooklynmuseum.org/objects/179900
61. https://1stdibs.com/furniture/building-garden/garden-furniture/classic-art-deco-style-garden-bench-1939-worlds-fair-centrial-park-nyc/id-f_38733112
62. Listings on https://www.1stdibs.com, "cast iron park bench wood slats"
63. https://www.connox.com/products/fermob-bistro-2-seater-folding-bench
64. https://diy.com/departments/charles-bentley-2-seater-folding-metal-bistro-garden-patio-bench-dark-grey/5014555019528_BQ.prd
65. A question answered by NYC Parks, found by a search for "New York City parks bench dimensions"; its page was not recorded
66. https://catas.com/uploads/media/articolo-1022-eng.pdf
67. https://standards.iteh.ai/catalog/standards/sist/74257970-af7f-449f-9312-1ddb3ecbf253/sist-en-1022-2006
68. https://www.bbqguys.com/teak-table/friday-bar-stool
69. Two teak bar stools found by a search for "outdoor backless bar stool slatted"; which page each is from was not recorded
70. https://www.superiorseating.com/tan-synt-wood-backless-aluminum-frame-restaurant-bar-stool
71. https://belson.com/Waldorf-Series-Metal-Rod-Park-Benches and https://Belson.com/New-Haven-Collection-Park-Benches
72. https://www.overstock.com/Home-Garden/Furniture-of-America-Nestia-Fabric-Track-Arm-Upholstered-Sofa-with-Accent-Pillows/44356617/product.html
73. https://www.wayfair.com/furniture/pdp/craftmaster-mal-sofa-w113253199.html
74. https://www.wayfair.com/furniture/pdp/craftmaster-cora-sofa-w113253200.html
75. A listing on https://www.houzz.com, found by a search for "3 seat track arm sofa specifications"
76. https://www.chairish.com/product/28936753/late-20th-century-leather-tufted-chesterfield-sofa, or its neighbour in a search for "chesterfield sofa dimensions"
77. https://www.chairish.com/product/35893036/chesterfield-style-brown-leather-sofa, or its neighbour
78. https://www.chairish.com/product/37601206/leather-chesterfield-sofa-american-made
79. https://www.potterybarn.com/products/cameron-upholstered-roll-arm-sofa-collection/pip-print.html
80. https://www.livingspaces.com/pdp-harlowe-roll-arm-brown-foam-sofa-409394
81. https://www.lampsplus.com/products/jennifer-taylor-legacy-dark-gull-gray-velvet-camelback-sofa__14d18.html
82. https://www.chairish.com/product/34118703/vintage-camelback-chippendale-style-sofa
83. https://www.overstock.com/Home-Garden/GDFStudio-Chenille-L-Shaped-97-5-Seater-Sectional-Sofa-with-Armrest-Storage/43827324/product.html and
    https://www.lowes.com/pd/GDFStudio-Transitional-L-shaped-Sectional-Sofa-with-Storage-Chaise-Grey/5016768813
84. https://www.overstock.com/Home-Garden/89-79-L-Shaped-Modular-Sectional-Sofa-5-Seat-Corner-Couch-wOttoman/42918097/product.html
85. A Wayfair listing found by a search for "L-shaped corner sectional sofa dimensions"; which was not recorded
86. https://www.overstock.com/Home-Garden/Luxenberg-Mid-Century-Modern-Barrel-Back-Design-Grey-Accent-Chair-with-Nailhead-Trim/11157400/product.html
87. https://www.houzz.com/products/armchairs-and-accent-chairs/type_accent_chair--Club-Chair
88. https://www.target.com/p/tufted-faux-leather-barrel-club-chair-kinwell/-/A-90126589
89. https://www.chairish.com/product/29240640/antique-leather-barrel-back-wing-chair-1910
90. https://chairish.com/product/20936930/mid-century-lounge-chair-in-the-style-of-baumritter
91. https://chairish.com/product/8110566/mid-20th-century-kofod-larsen-style-lounge-chair
92. https://www.williams-sonoma.com/products/ojai-modern-outdoor-sofa/pip-print.html
93. https://www.lumens.com/soho-teak-outdoor-club-chair-by-hiteak-furniture-HITP431293.html
94. https://potterybarn.com/products/hampstead-teak-sofa-cushion
95. https://livingetc.com/advice/sofa-dimensions
96. A search for "standard throw pillow sizes", among others https://designingidea.com/throw-pillow-sizes; which guide gave which was not recorded
97. https://www.tonicliving.com/blogs/blog/pillow-size-101-a-guide-to-decorative-pillow-sizes
98. https://www.potterybarn.com/products/cammeray-aww-sofa
99. https://www.potterybarn.com/products/palmetto-all-weather-wicker-sofa-black
100. https://www.lumens.com/malibu-outdoor-sofa-by-sunset--west-SWT2702212.html
101. https://luluandgeorgia.com/products/haring-indoor-outdoor-sofa
102. A listing on https://www.lumens.com, found by a search for "outdoor sofa aluminum frame rope back dimensions"; which was not recorded
103. https://7thavenue.co/products/2-2-sofa-set-teak-outdoor
104. A teak sofa on https://www.lumens.com, found by a search for "teak platform outdoor sofa"; which was not recorded
105. https://www.dwr.com/outdoor-sofas-sectionals/terassi-sectional-sofa/100591070.html
106. https://www.lumens.com/jane-2-sofa-by-gus-modern-GMDP268890.html, https://www.lumens.com/ashdale-sofa-by-gus-modern-GMDP555253.html,
     https://www.lumens.com/towne-sofa-by-gus-modern-GMDP376130.html, https://www.luluandgeorgia.com/products/jorge-sofa,
     https://www.luluandgeorgia.com/products/ansley-sofa, https://www.wayfair.com/furniture/pdp/corrigan-studio-gray-sofa-w116059325.html
     and a Four Hands sofa on https://www.lumens.com
107. https://www.simplicitysofas.com/questions_answers/view/32/what-is-the-density-of-sofa-foam and guides found with it; which gave which was not recorded
108. Listings found by a search for "ergonomic mesh task chair dimensions", among them https://www.newegg.com/p/0EY-001J-00060, https://www.walmart.com/ip/507996376 and
     https://www.walmart.com/ip/701874069; which gave which was not recorded, but for the first
109. The same search, among others https://www.officedepot.com/a/products/9716845/ALPHA-HOME-Ergonomic-Mesh-Mid-Back/ and https://www.officedepot.com/a/products/898435/Boss-Office-Products-Ergonomic-Mesh-High/
110. https://www.officedepot.com/a/products/721391/Boss-Overstuffed-High-Back-Leather-Chair/, or its neighbour https://www.globalindustrial.com/p/ntr-executive-leatherplus-chair
111. https://officedepot.com/a/products/328654/Lorell-Chadwick-Executive-Ergonomic-Bonded-Leather/
112. A listing on https://www.walmart.com, found by a search for "executive high back leather office chair overall dimensions"
113. https://www.officedepot.com/a/products/8896992/Serta-Comfort-Big-andamp-Tall-Ergonomic/
114. https://www.nj.gov/deptcor/products/furniture/seating/subproducts/executive_2.inc
115. https://www.cymax.com/Pemberly-Row-Low-Back-Faux-Leather-Office-Swivel-Chair-in-Tan-PR-4753-1975909.htm
116. https://www.officedepot.com/a/products/465074/Essentials-By-OFM-Ribbed-Ergonomic-Bonded/
117. https://oklahoma.gov/content/dam/ok/en/doc/oci/product-pdf-descriptions/furniture/Griffin%20Conference%20Chair.pdf
118. https://madisonliquidators.com/item/gray-leather-chair-with-arms/50370
119. https://officedepot.com/a/products/1846171/Sculptured-Seat-and-Back-Vinyl-Drafting
120. https://www.officedepot.com/a/products/1846180/Office-Star-Deluxe-Mesh-Back-Drafting/
121. Listings on https://www.walmart.com and https://www.houzz.com, found by a search for "drafting chair foot ring diameter"
122. Listings on https://www.chairish.com and https://www.1stdibs.com, "antique oak swivel desk chair" and "banker's chair"; which gave which was not recorded
123. https://vorschriften.bgn-branchenwissen.de/daten/dguv/215_410/8_3_2.htm
124. https://www.knoll.com/media/1023/321/WP_ErgoStandards.pdf
125. https://uhs.berkeley.edu/sites/default/files/uc_task_chair_requirements_1.pdf
126. Listings found by a search for "office chair five star base diameter gas lift cylinder", among them https://www.officedepot.com/a/products/239340/Boss-Budget-Mesh-Task-Chair-Black and
     https://www.wayfair.com/pdp/vevor-chair-accessory-fxnu8344.html
127. The search of [121]: https://www.homedepot.com/p/301745412, https://www.lowes.com/pd/Flash-Furniture-Gray-Contemporary-Drafting-Chair/1001078414 and https://www.lowes.com/pd/-/1001079114
128. https://www.staples.com/product_24651199, or its neighbour, and https://www.newegg.com/p/3EB-00EK-00002, or its neighbour
129. https://catas.com/uploads/media/articolo-1022-eng.pdf and the tables of contents of EN 1335-2 on https://www.din.de
130. https://www.walmart.com/ip/55699969, or its neighbour https://www.walmart.com/ip/55699966
131. https://www.wayfair.com/bed-bath/pdp/patio-wireless-table-mercury-neveah-table-zipcode-accent-pizza-w115878271.html
