# Cups, glasses, planters and vases: measured sizes

What the ranges of `kinds.py` and the spans of `ratios.py` come from. Every size is one the
maker or seller prints, in mm; nothing was read off a photograph. n is how many products gave
the figure. The spans in `ratios.py` are the data the generator holds; this page is their source.

## Ratios (least, median, greatest)

| Form | height / rim | foot / rim | handle past the rim / rim | widest / rim | saucer / rim |
|---|---|---|---|---|---|
| mug | 0.93, 1.22, 1.50 (14) | 0.58, 0.67, 0.79 (10) | 0.22, 0.37, 0.43 (10) | | |
| teacup | 0.58, 0.70, 0.92 (14) | 0.50, 0.60, 0.67 (8) | 0.26, 0.31, 0.36 (8) | | 1.44, 1.70, 2.06 (12) |
| espresso | 0.65, 0.85, 1.38 (13) | 0.55, 0.67, 0.75 (9) | 0.20, 0.33, 0.50 (9) | | 1.80, 2.00, 2.38 (9) |
| tumbler | 0.96, 1.31, 2.08 (14) | 0.64, 0.76, 1.00 (13) | | | |
| goblet | 2.13, 3.23, 4.38 (14) | 0.92, 1.14, 1.41 (13) | | 1.06, 1.26, 1.46 (14) | |
| beaker | 1.13, 1.15 (2: no range) | | | | |

231 tumbler entries of one catalogue, read by script, as a wider check (10th, 50th, 90th
percentile): height / rim 1.04, 1.49, 2.13; base / rim 0.65, 0.79, 1.00.

## Sizes (least, median or a typical one, greatest)

| Form | Height | Rim | Foot | Holds, ml | Handle past the rim |
|---|---|---|---|---|---|
| mug | 80, 105, 133 | 73, 87, 102 | 48, 57, 73 | 251 to 473 | 22, 32, 38 |
| teacup | 55, 65, 76 | 80, 92, 110 | 44, 57, 57 | 206 to 340 | 22, 29, 32 |
| espresso | 44, 55, 83 | 51, 65, 73 | 32, 41, 48 | 74 to 133 | 13, 22, 32 |
| tumbler | 73, 111, 162 | 73, 79, 92 | 54, 64, 76 | 160 to 495 | |
| goblet | 155, 208, 232 | 46, 67, 83 | 65, 76, 83 | 177 to 592 | |
| beaker | 90, 95 | 80, 83 | | 355 | |

Saucers are 118 to 165 across and 13 to 25 high, their well 38 to 73.

## Thickness and handles

| What | Value |
|---|---|
| Rim of a stemless and of a stemmed wine glass | 1.1 and 1.5 |
| Stem of the ISO tasting glass | 9 across, 55 from the table to the bowl, bowl 100 tall |
| Rim of one hand-made stoneware mug | about 7.6 |
| Handle opening for two fingers, for three | at least 650 mm2, about 950 mm2 |
| Openings of the cups people held best | 995 to 1445 mm2 |

## Judged by eye

No published figure was found for these, so the family's numbers are its own: the wall and floor
of any cup; the rim of factory porcelain; a handle's height, thickness and width; the thickness
of a goblet's foot, and any stem but the ISO glass's; beakers beyond two, and every metal or
plastic cup; and the depth and number of bands, grooves, facets and flutes.

A straight mug's foot is wider than the 0.79 measured: `ratios.py` lets a mug's reach 0.95, as
straight mugs exist and the ten measured have none.

## Sources

- Libbey, full tabletop catalogue 2025, https://mkt.libbey.com/hubfs/2025%20Full%20Tabletop%20Catalog.pdf
  (mugs and cups PDF p28, 47, 87, 103, 125, 131; tumblers p308 to 329; stemware p227 to 249). Sizes to
  the nearest 3 mm. A cup's greatest width includes its handle, so the handle past the rim is
  that less the rim; on a flared cup it reads low.
- Churchill saucer guide, https://www.churchill1795.com/wp-content/uploads/2024/04/Churchill-Saucer-Guide.pdf
- Duralex Picardie, https://remodelista.com/products/duralex-picardie-tumbler-clear
- Stolzle, https://barstuff.com/red-wine-exquisit-stoelzle-lausitz-480ml-2039G
- ISO tasting glass, https://en.wikipedia.org/wiki/Wine_glass
- Beakers: https://www.marksandspencer.com/textured-spin-handleless-mug/p/hbp60783933 and
  https://www.dimensions.com/element/felt-fat-tumbler
- Rims: https://madeincookware.com/products/stemless-wine-glasses,
  https://madeincookware.com/blogs/behind-the-design-wine-glasses, https://www.quince.com/home/the-mug?color=amaro
- Handle openings: https://shura.shu.ac.uk/34748/1/Yoxall-FancyABrew%28VoR%29.pdf

# Planters: measured sizes

What `PLANTERS` in `pots.py` comes from, in mm. These are sizes that sellers and makers print, **read in a
search engine's extract of each page**, not on the page itself. An inch size is converted. "By eye" says that
no figure was found.

| Form | Real ones (width x height, then what else is given) | height / rim | foot / rim |
|---|---|---|---|
| classic | 110 x 95, 125 x 110, 152 x 133, 165 x 142, 357 x 301; 351 x 295 on 241; 305 on 190; 254 on 165; long ones 170 x 230 on 105, 270 x 360, 280 x 310, 460 x 600 | 0.84 to 1.35 | 0.62 to 0.69 |
| cylinder | 305 x 305, 406 x 508, 508 x 711; 473 x 476 with a 432 opening; tapered 254 x 508 (216 open), 410 x 765 (368 open) | 1.00 to 2.00 | by eye |
| bowl | 635 x 425 on 330 (533 open); 360 x 280 on a stand; low ones 1194 x 483 on 457 (1092 open), 356 x 140 on 190, 298 x 159 on 178; bonsai pots 230 x 105, 360 x 90, 410 x 120, 490 x 170, 620 x 200 | 0.25 to 0.78, the median 0.40 | 0.38 to 0.60 |
| jar | 794 x 635 on 356 (610 open); 95 x 90, 135 x 135; jars 400 x 590, 480 x 810, 457 x 965 at their widest | 0.80 to 2.11 of the widest | 0.45 |
| urn | 356 x 356 on 197 (305 open), 483 x 489 on 273 (419), 419 x 432 on 203 (305), 229 x 267 on 108 (133), 635 x 425 on 330 (533) | 0.67 to 1.17 | 0.47 to 0.57 |
| tub | 610 x 610, 648 x 838 with finials, 305 x 445, 305 x 597, 305 x 749; 540 inside with 63 posts under balls | 1.00 to 2.46 | 0.66 of the opening, tapered |
| trough (length x depth x height) | 610, 914 and 1219 x 297 x 259 (508, 813 and 1118 x 208 inside), 457 to 762 x 146 x 190, 914 x 254 x 229, 610 x 178 x 178, 914 x 203 x 178, 914 x 406 x 610 | 0.87 to 1.50 of the depth | by eye |

- **Openings**: nursery pots 100 to 600, as the issue that asked for planters states; an opening is 0.58 to 0.91 of
  the outside.
- **Stands**: pots 290 to 330 wide stand 180 to 310 off the ground.
- **Woodwork**: posts 63 square, frames 38 thick, slats 16 x 44.
- **Saucers**: 180 to 200 under a pot 254 wide on 165.

**Judged by eye**: every wall's thickness, the height and depth of a flowerpot's rim and of every other rim, bands,
grooves, flutes and ribs, how a bellied wall curves, pedestals, legs, feet, how far the soil lies under the brim
(12 to 55), the width of a jar's belly, and the spans of `pots.py` wherever they are wider than the table.

Sources, by form:

- classic: https://www.lowes.com/pd/4-33-in-W-x-3-74-in-H-Terracotta-Planter/1000712384,
  https://www.lowes.com/pd/6-5-in-W-x-5-59-in-H-Terracotta-Planter/1000712240,
  https://www.homedepot.com/p/Vigoro-14-in-Clay-Standard-Pot-GD1819-0121/315184187,
  https://www.doitbest.com/product/746857/ceramo-5-1-4-in-h-x-6-in-dia-terracotta-clay-standard-flower-pot-746857/,
  https://www.rhsplants.co.uk/product/_/terracotta-long-tom/classid.2000046531/,
  https://www.whichfordpottery.com/buy-our-pots/garden-essentials-range/longtom,
  https://www.harrodhorticultural.com/terracotta-long-tom-pot-small-pid7638.html
- cylinder: https://www.dwr.com/outdoor-planters-and-pots/solana-concrete-planter/100767539.html and the Concretti
  Marigold and Aster pages of https://www.globalindustrial.com
- bowl and stands: https://www.westelm.co.uk/mid-century-turned-wood-leg-planters-gray-d8697,
  https://www.roomandboard.com/catalog/home-decor/planters/case-study-ceramics-planter-with-wood-stand,
  https://cdn.shopify.com/s/files/1/0082/6697/3289/files/Contour-Low-Bowl_spec-sheet.pdf,
  https://www.macys.com/shop/product/bloem-terra-14-bowl-planter?ID=8975801, https://www.walmart.com/ip/35029698, and the
  round pots 3806, 2331, 7043, 6498 and 6497 of https://www.mistralbonsai.com/tienda/en/bonsai-pots/
- jar: https://cdn.shopify.com/s/files/1/0316/9543/7956/files/berkeley-large-planter-spec-sheet.pdf, the olive jars of
  https://www.1stdibs.com, https://WWW.NOTONTHEHIGHSTREET.COM/scaramanga/product/curved-terracotta-plant-pot
- urn: the Hampstead, Mt. Airy and Sheffield spec sheets under https://cdn.shopify.com/s/files/1/0316/9543/7956/files/ and
  https://assets.wfcdn.com/dm/document/067c408f-340f-4506-aeb3-c95da9e827a3/williamsburg-low-fretwork-urn_spec-sheet.pdf
- tub: https://gardentrellis.co.uk/product/wooden-planters/square-versailles-planters,
  https://www.foreverredwood.com/specs-tapered-planters, https://2modern.com/products/tessellate-square-planter,
  https://campaniainternational.com/products/moderne-planter
- trough: https://www.samsclub.com/ip/mayne-nantucket-3-ft-window-box/14999758482,
  https://www.tractorsupply.com/tsc/product/bloem-dura-cotta-window-box-planter-1121645,
  https://www.webstaurantstore.com/mayne-nantucket-36-x-16-x-24-espresso-trough-planter/5694847ES.html

# Vases: measured sizes

What `VASES` in `vases.py` comes from, in mm, **read in a search engine's extract of each page**, not on the page
itself. An inch size is converted. Width is the widest; a dash says that the figure was not found.

| Form | Real ones (height x width, mouth, foot) | height / widest | mouth / widest | foot / widest |
|---|---|---|---|---|
| bottle | 190 x 135, 30, 60 (glass); 335 x 216, 80; 230 x 89, 43; 318 x 127, 44, 76; 356 x 211, 25; 260 x 170; 321 x 206; 362 x 191; 298 tall, mouth 76 | 1.41 to 2.58 | 0.12 to 0.48 | 0.44, 0.60 |
| cylinder | 254 x 102 (glass); 254 x 127 square (glass); 305 x 114, 95, 114; 222 x 171, 140, 140; 485 x 178; 324 x 127 | 1.30 to 2.72 | 0.82, 0.83 | 0.82, 1.00 |
| trumpet | 502 x 152, 152, 140; 600 x 115, 110, 115; 610 tall, mouth 114, foot 133; 140 tall, mouth 119, foot 86; 245 x 89 | 1.18 to 5.2 | 0.96, 1.00 | 0.72 to 1.00 |
| bellied | meiping 224 x 126, 330 x 192; jars 278 x 230, 265 x 219, 127 x 108, 368 x 238; 226 x 140, 114; 162 x 108 | 1.18 to 1.78 | 0.81 | - |
| jug | 213 x 152 and 191 with its handle, 102; 220 x 140 and 180; 225 x 170 and 240; 260 x 170 and 230; 320 x 160 | 1.32 to 2.00 | 0.67 | - |
| bud | 95 x 80, 19; 114 x 102, 19; 140 x 64; 159 x 127; double gourds 141 tall with a mouth of 22, 217 x 112, 184 x 171, 105 x 68 | 1.08 to 2.19 | 0.19, 0.24 | - |
| footed | 305 x 203; 203 x 235; 203 x 318; 171 x 248 | 0.64 to 1.50 | 0.97 | - |

- **Handles** stand 39, 40, 60 and 70 past the belly: 0.26 to 0.41 of its width.
- **Glass** is 4 to 4.8 thick in a square vase, 4.8 in a tall trumpet.

**Judged by eye**: every other wall, the base's thickness, how a wall curves, necks, pedestals, and the spans of
`vases.py` wherever they are wider than the table. A trumpet's foot comes out down to 0.46 of its rim, narrower than those found.

Sources, by form:

- bottle: https://www.walmart.com/ip/Serene-Spaces-Living-Clear-Bottleneck-Bulb-Glass-Vase-5-3-Dia-7-48-Tall/684397012,
  https://www.hobbylobby.com/Floral-Wedding/Vases-Containers/Vases/Bottle-Vase/p/NN83477 and its Matte Bottle Vase CURVY153,
  https://www.chairish.com/product/26335213/mid-century-ridged-bottle-neck-japanese-vase,
  https://www.lowes.com/pd/Grayson-Lane-14-In-x-8-In-Transitional-Vase-White-Stoneware/5013464713,
  https://collections.lacma.org/node/170865, and yuhuchunping listed on https://www.chairish.com
- cylinder: https://www.wholesaleflowersandsupplies.com/10-x-4-glass-cylinder-vase.html,
  https://vasemarket.com/10-inch-tall-5-inch-square-glass-vase, matt ceramic ones of https://www.wayfair.com
- trumpet: https://vasemarket.com/24-inch-tall-centerpiece-trumpet-glass-vase, https://www.faire.com,
  https://www.wayfair.com/-/pdp/-W112249015.html,
  https://www.hobbylobby.com/Home-Decor-Frames/Decor-Pillows/Jars-Vases/Trumpet-Glass-Vase/p/TRPTV23
- bellied: https://www.metmuseum.org/art/collection/search/42740 and 46507, https://data.fitzmuseum.cam.ac.uk (C.696-1991,
  C.710-1991), https://collections.vam.ac.uk/item/O144004/ginger-jar-jar-unknown, https://collections.lacma.org/node/249216,
  https://www.clevelandart.org/print/art/2020.179, https://www.jossandmain.com/decor-pillows/pdp/birch-lane-j111112869.html
- jug: https://www.chairish.com/product/35340213/vintage-hand-painted-italian-blue-white-ceramic-pitcher-mediterranean-farmhouse-artisanal-pottery-v,
  the Dibor jugs of https://www.diy.com, https://artemest.com/products/avenue-large-pitcher-with-handle,
  https://artemest.com/en-ca/products/prospero-pitcher-by-andrea-pellicani
- bud: https://thelocalproject.com.au/marketplace/bud-vase-by-heath-ceramics/,
  https://www.hobbylobby.com/Floral-Wedding/Vases-Containers/Vases/Ridged-Bud-Vase/p/42418,
  https://www.thebrick.com/products/6-25-ceramic-rose-bud-vase-white,
  https://hoppmuseum.hu/en/collection/double-gourd-vase-with-floral-design/98337,
  https://www.metmuseum.org/art/collection/search/48359, https://www.brooklynmuseum.org/opencollection/objects/65910
- footed: compotes and urns on https://www.chairish.com (35207199, 3521862), https://www.wayfair.com
