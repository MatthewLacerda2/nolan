# Trees: measured sizes

What the numbers of `kinds.py` come from. The spans a tree is held to are `SPANS` in `measured.py`.

## London plane (Platanus x acerifolia, also called P. x hispanica)

### The trunk leads

New York's street tree census of 2015 [1] counts 87,014 living London planes. The diameter of their
trunks at breast height, in cm: 5th percentile 10, 25th 41, median 56, 75th 69, 90th 81, 95th 89, 99th
104. The generator draws 35 to 90 cm: the grown trees, from about the 25th to the 95th percentile. The young
ones are another shape and are left out.

### What follows from it

448 street, park and square trees in six cities of southern Germany [2] (their Table 3), as
ln(size in m) = a + b ln(diameter in cm). The error is the residual one, of the logarithm.

| Size | a | b | error | R2 | at 35 cm | 56 cm | 90 cm |
|---|---|---|---|---|---|---|---|
| height | 0.79063 | 0.55053 | 0.14 | 0.82 | 15.6 | 20.2 | 26.3 |
| crown width | -0.29154 | 0.7523 | 0.19 | 0.84 | 10.8 | 15.4 | 22.0 |
| crown length | -0.005759 | 0.695841 | 0.20 | 0.78 | 11.8 | 16.4 | 22.8 |

Their means: trunk 37.1 cm, height 15.7 m, crown 11.2 m wide and 12.2 m long.

Two more samples show how far trees stray from that:

| Sample | Trunk, cm | Height, m | Crown width, m | Crown length, m |
|---|---|---|---|---|
| Bayreuth [3], 40 to 60 years old, n 26 | 40, 48, 58 | 9.5, 19.1, 24 | 10.7, 14.6, 19.1 | 6.9, 15, 23 |
| Bayreuth [3], 60 to 80, n 6 | 61, 70, 79 | 18, 21.6, 26 | 13.7, 19.4, 24.9 | 15.7, 18.9, 23.7 |
| Bayreuth [3], over 80, n 10 | 84, 93, 104 | 22, 27.2, 32 | 16.3, 19.8, 26.8 | 17.9, 23.7, 27.6 |
| Paris [4], n about 150 | 40, 65, 144 | 6.8, 18.8, 34.5 | 5.4, 13.2, 29.6 | |

(least, mean, greatest). Paris's regressions give 17.4 m of height and 11.9 m of crown for a trunk of 56 cm:
narrower than the German ones, and inside their spread.

### Under the crown

A plane planted in a New York street arrives limbed up to 5 feet (1.5 m), its branches starting at 6 (1.8 m)
[5]. Later the usual pruning clears 8 feet (2.4 m) over a sidewalk and 14 (4.3 m) over a roadway [6]; those two
heights are of North American street tree contracts, as no New York document with a number was found. The
regressions above leave 3.5 to 3.8 m under the crown at any trunk (height less crown length). The
generator draws a crown's foot at 2.9 to 4.6 m, and the lowest branch ends up a little over it.

### Branches

- Limbs worth keeping are spaced 2 to 4 feet (0.6 to 1.2 m) along the trunk, and the crown is held up by a few of
  very large diameter [7].
- da Vinci's rule: at a fork the radii, to some power, add up; that power is 1.8 to 2.3 in a large number of
  species [8]. The generator uses 2.3, which keeps the limbs heavy.
- The twig is zigzag, its buds alternate on either side [9].

### Leaves

The blade is 12 to 25 cm wide and 10 to 20 long, with 3 to 5 lobes; its stalk is 3 to 10 cm [9]. Leaf area
over ground covered by the crown: 1.9 on average, measured from below through the crown [2]; about 2.5 for unpruned planes
[3]. The generator uses the upper half of the widths, as fewer, larger leaves cover the same crown, and draws
2.3 to 2.55, counted on the leaves' own mesh. Over 6,000 seeds the trees make 1.57 to 2.56, 2.37 at the median.
The cited figures are means, not limits: an open crown with few shoots makes less, as its leaves come no closer than
their spacing on the twig, and is a good tree. The least allowed is 1.3, judged by eye: one of those open trees
(seed 509, 1.72) still looks healthy with its leaves thinned to 1.46, sparse at 1.2, and bare at 0.86.

## How they branch: what photographs show

Bare trees in streets and parks (Berlin, London, Lisbon, the Rhineland) and trees in leaf, on Wikimedia
Commons (`Category:Platanus × hispanica in winter` and the like). No picture is kept here.

- **Three habits.** A trunk that can be followed nearly to the top, with limbs up its sides. A trunk that divides at 3 to 6 m
  into two or three stems as thick as each other, a V that closes to a U higher up. And a head: four or
  more stems rising together from one place, like a goblet, on trees that were cut back when young.
- **Limbs leave at 30 to 60 degrees off the stem**, the lowest the flattest, then level out and turn up again at the end.
  They are crooked, with a kink where each branch leaves, never an even arc.
- **Limbs are bold**: a low one is a third to a half as thick as the stem, and carries a crown of its own at
  its end. In leaf those are the clumps; sky shows between them.
- **Branches go out to both sides and up, few down.** The outermost twigs make a haze with a ragged edge.
- **The foot flares** within half a metre, in a few shallow buttresses.
- **The bark** is a map of patches from a hand to a forearm long: cream where fresh, then olive, then
  grey-brown. The foot of an old trunk sheds little and is brown all over; the limbs are the palest; twigs are brown.
- **In leaf** the crown hides most of the wood; the leaves hang from long stalks at the shoots' ends, faces
  to the light, and the crown is darker inside.

## The four other species

Written in a session that could reach search results but none of the papers, so no published regression by species was
read. Each species' lines go through the single trees below, on the logarithms as the plane's do. **Their
slopes and errors are assumed**, but for the slope of the pin oak's height: a height's 0.42 to 0.55 and a width's 0.5 to 0.9 (the plane's are 0.55 and 0.75), an
error of 0.15 and 0.2. A crown's length has no source: it is the height less 2.9 to 3.7 m, the clear height of a pruned
street tree (3.1 for the pin oak, whose low limbs hang). The first thing to replace them with is the Forest Service's urban tree database (below), and New York's
census for the trunks.

| Tree | Trunk, cm | Height, m | Crown width, m |
|---|---|---|---|
| Honey locust, Kentucky, 2024 [10] | 88 | 22.6 | 24.1 |
| Honey locust, Pennsylvania [11] | 141 | 27.4 | 23.8 |
| Honey locust, natural stands [12] | 61 to 91 | 21 to 24 | |
| Pin oak, a planting of 1993 [13] | 36 | 9.9 | |
| Pin oak, a campus tree about 50 years old [13] | | 22 | 20 |
| Pin oak, a campus tree in Washington state, 2020 [14] | 97 | 26.7 | 21 |
| Pin oak, Georgia [15] | 141 | 31.7 | 29.9 |
| Pin oak, Kentucky [10] | 170 | 32 | 29.3 |
| Ginkgo, Pennsylvania [11] | 109 | 21.6 | |
| Ginkgo, Georgia [15] | 150 | 27.4 | 26.2 |
| Ginkgo, Virginia [16] | 154 | 26.2 | 29 |
| Ginkgo, Hyde Park, New York [16] | 165 | 26 | |
| Ginkgo, Ohio [16] | 207 | 29.6 | 32 |
| American elm, one campus tree, 2020 and 2023 [17] | 27, 34 | | 11.9, 16.6 |
| American elm, Minnesota [18] | 184 | 24.4 | 26.5 |
| American elm, Virginia [18] | 203 | 33.5 | 35.4 |
| American elm, Maryland [18] | 210 | 34.1 | 25.7 |
| American elm, Louisiana [18] | 261 | 34 | 24 |

**The pin oak's height** is the least-squares line, on the logarithms, through its four trees that have both a trunk and a height: 36 cm and
9.9 m, 97 and 26.7, 141 and 31.7, 170 and 32. That gives a slope of 0.794, steeper than assumed for the others, and every one of
the four is within 1.0 of the error of 0.15. It makes a trunk of 43 cm 12 m high and one of 80 cm 20 m. Its crown's width has no measured
tree under 97 cm: with an assumed slope of 0.9, the line runs 0.65 of the error under the middle of the three champions, as those are
chosen for wide crowns among other things, and each is still within 1.0 of the error. The mean tree is then 1.5 times as high as wide at
30 cm and 1.35 at 80, inside the 1.3 to 1.9 of the nurseries' figures below; single trees go from 0.9 to 2.1. Three crowns in four are
higher than wide, the trunk under them left out; at 30 cm it is half. A trunk under 30 cm is not drawn, as so short a tree has little
crown over its clear height.

Most are champions, thicker than any trunk the generator draws, so the lines are carried down to street trees. What
nurseries and extension services give for a grown tree agrees: a pin oak 15 to 23 m high and 11 to 12 wide [19], an elm
18 to 27 and 12 to 21 [20], an upright ginkgo 15 to 24 and 9 to 12 [21].

**Trunks.** The census averages 43 cm for a pin oak and 22 for a ginkgo, by an analysis of it [22] whose table came
through garbled; none was found for the other two. Grown trees are drawn, as of the plane: a ginkgo from a little
over that average. The honey locust is the city's second most common street tree and the pin oak its fourth [23].

**Leaves.**

| Species | A real one | Drawn |
|---|---|---|
| Honey locust | 10 to 20 cm long, once or twice pinnate, 14 to 32 leaflets [24] | 17 to 20 cm long, 11 leaflets |
| Pin oak | 7 to 15 cm long, 5 to 13 wide, 5 to 7 lobes cut nearly to the rib, stalk 2 to 5 cm [25] | 12 to 15 cm long, 5 lobes |
| Ginkgo | a fan 5 to 10 cm long, up to twice as wide, 3 to 5 together on a spur [26] | 8 to 10 cm wide, up to 6 on a spur, a few more on a tree with few spurs |
| American elm | 8 to 15 cm long, 5 to 8 wide, stalk 5 mm [20] | 12 to 15 cm long |

Leaf area over ground: of 15 species of city trees the honey locust has the least, 2.4 at the most [27], beside a
plane's mean of 1.9 [2]; the generator draws 1.25 to 1.55 for it. No figure was found for the other three: the pin oak and
the elm are drawn near the plane, and so is the ginkgo, whose clusters leave more gaps between them.

**Why a honey locust's leaflets are merged.** A leaflet is about 2.5 by 0.9 cm (judged by eye), so a leaf of 24 has some
40 cm2. A crown 12 m wide with 1.4 times its ground in leaves then holds 40,000 leaves and 950,000 leaflets: 1.9
million triangles at two each, near the ceiling for a middling tree, and 4.3 million for the widest. Each leaflet drawn
is one triangle and stands for about two, which leaves the comb of the leaf and the light through it.

**Habit.** A pin oak's low limbs droop, its middle ones are level and its high ones rise, in a pyramid [25]. An elm is a
vase with arching branches [18, 20]; one source has its branches not drooping, others its ends hanging, as they are drawn. A
ginkgo's spurs are a centimetre or two long, on the wood of the year before and older [26].

## Park trees: grown in the open

The published open-grown equations (Krajicek 1961, Ek 1974) and the urban tree database could not be reached, so a park tree's lines are
the street's moved to what single open-grown trees measure. Read as search results quote them:

| Tree | Trunk, cm | Height, m | Crown width, m |
|---|---|---|---|
| American elm, by the Mall, Central Park [28] | 62 | 17.0 | 21.3 |
| London plane, at the Reservoir, Central Park [28] | 157 | 29.2 | 16.5 |
| London plane, New Zealand [29] | 195 | 35 | 33 |
| Ginkgo, Isham Park, New York [28] | 147 | 21.7 | 18.9 |
| Ginkgo, a botanical garden in Portland, Oregon [30] | 69 | 28.3 | 18.3 |
| Ginkgo, Capitol Park, Sacramento [31] | 152 | 25.6 | 23.5 |
| Pin oak, Portland, Oregon [30] | 133 | 38.7 | 26.5 |
| Honey locust, Maine [32] | 144 | 15.2 | 24.4 |

Trunks are from the girth where the source gives that. These and the champions above, which mostly stand in the open too, are within
the span of their species' park line, but for three left out: the Reservoir's plane, far narrower than any line gives a trunk that thick, the
height of the Portland ginkgo, well over every other, and that of the honey locust, half of what its trunk would have.

- **Width.** The pin oak's line is 14 % over the street's, through the middle of its four trees. The ginkgo's goes through the middle of its six, with
  an assumed slope of 0.65: the least-squares one, 0.47, would make a young tree as wide as high. The elm's is 8 % over, the
  plane's 12 % and the honey locust's 8 % at a middling trunk: **assumed**, as wide as the thick trees above allow.
- **Height.** 4 to 8 % under the street's, **assumed**: a tree in the open grows out before up. The pin oak's is the street's.
- **The clear height** is judged by eye: a pin oak's low limbs sweep down almost to the ground [33], and an open-grown elm divides low
  into several leading stems. The others start about over a person's head.
- **A crown's length** is the height less that.

## In autumn

Ginkgo and honey locust turn yellow, the pin oak russet to red [25], the elm yellow, the plane a dull yellow-brown. The colours, how uneven a crown is and
how many leaves are down (half at the most) are judged by eye.

## Judged by eye

No measured figure was found for these: the angle of a plane's limbs and branches (only read off the
photographs above), nor for any angle, spacing or length of branch of the other four, the height at which an elm divides,
or how narrow a young ginkgo is, the length of a branch beside its parent's, the odds of the three habits, the lean of a
trunk, how lopsided a crown is, the size of the bark's patches and every colour.

The Forest Service's urban tree database (RDS-2016-0005) has planes measured in Queens, New York. Its archive refused
an automated download, so its numbers are not here; they would be the first thing to add.

## Sources

1. NYC Parks, 2015 Street Tree Census, trees with `spc_common` = London planetree and `status` = Alive,
   https://data.cityofnewyork.us/resource/uvpi-gqnh.json
2. Growth of four species in South Germany, Arboriculture & Urban Forestry 47(4):150, 2021,
   https://auf.isa-arbor.com/content/47/4/150
3. Cailliau, master's thesis, Bayreuth, 2016, Table 7,
   https://www.klimatologie.uni-bayreuth.de/pool/pdf/theses/Cailliau_2016.pdf
4. Dahlhausen et al., Tree Species and Their Space Requirements in Six Urban Environments Worldwide, Forests
   7:111, 2016, Tables 2, 4 and 5, https://mediatum.ub.tum.de/download/1353727/1353727.pdf
5. NYC Parks, Tree Planting Standards, https://www.nycgovparks.org/permits/trees/standards.pdf
6. Two municipal pruning contracts,
   https://www.bidnetdirect.com/public/supplier/solicitations/statewide/443675115454/abstract and
   https://www.bidnetdirect.com/public/supplier/solicitations/statewide/443394349380/abstract
7. University of Florida, Platanus x acerifolia, https://ask.ifas.ufl.edu/publication/ST488 and its neighbours
8. Eloy, Leonardo's rule, self-similarity and wind-induced stresses in trees, 2011,
   https://arxiv.org/pdf/1105.2591v2
9. Wikipedia, https://en.wikipedia.org/wiki/Platanus_%C3%97_hispanica; Van den Berk as quoted in [3]; twig:
   https://trees.wustl.edu/?p=7596

The next were read as search results quote them, not in full:

10. Kentucky's champion trees, https://eec.ky.gov/Natural-Resources/Forestry/ky-champion-trees/Pages/default.aspx
11. Westmoreland Conservation District, https://westmorelandconservation.org/trees-of-distinction/
12. Forest Service, Silvics, https://research.fs.usda.gov/silvics/honeylocust
13. Trees and Shrubs Online, https://www.treesandshrubsonline.org/articles/quercus/quercus-palustris/
14. Western Washington University, https://trees.wwu.edu/pin-oak
15. Georgia's champion trees, https://gatrees.org/learn-explore/champion-trees/
16. Virginia Tech, https://bigtree.cnre.vt.edu/detail.cfm?AutofieldforPrimaryKey=3237, and, for Ohio and Hyde Park, pages
    found with it: https://simplyliving.org/uncategorized/april-tree-of-the-month-gingko-maidenhair-tree-ginkgo-biloba/,
    https://besjournals.onlinelibrary.wiley.com/doi/full/10.1111/1365-2745.13856
17. Washington University in St. Louis, https://trees.wustl.edu/items/31/
18. https://en.wikipedia.org/wiki/List_of_elm_trees, https://www.americanforests.org/tree/american-elm-va/,
    https://www.americanforests.org/big-trees/american-elm-ulmus-americana-2/,
    https://www.minnesotaseasons.com/Plants/American_elm.html; habit: https://www.portland.gov/trees/ulmus-americana
19. University of Florida, https://edis.ifas.ufl.edu/publication/st555
20. https://plants.ces.ncsu.edu/plants/ulmus-americana/, https://ask.ifas.ufl.edu/publication/st649,
    https://extension.usu.edu/treebrowser/catalog/elm-american-white.php, https://treemontgomery.org/tree/american-elm/
21. Virginia Tech, https://www.pubs.ext.vt.edu/content/pubs_ext_vt_edu/en/426/426-610/426-610.html
22. https://github.com/ParfaitTsida1/nyc-tree-growth-sql
23. NYC Parks, https://php1-84.nycgovparks.org/learn/trees-and-plants/top-five-most-common-street-trees-in-nyc
24. https://www.treesandshrubsonline.org/articles/gleditsia/gleditsia-triacanthos/,
    https://extension.usu.edu/treebrowser/catalog/honeylocust.php
25. Natural Resources Canada, https://tidcf.nrcan.gc.ca/en/trees/factsheet/452; Missouri Department of Conservation,
    https://mdc.mo.gov/discover-nature/field-guide/pin-oak
26. https://en.wikipedia.org/wiki/Ginkgo_biloba
27. Technical University of Munich, https://portal.fis.tum.de/en/publications/spatial-and-temporal-dynamics-of-the-leaf-area-index-lai-of-selec/

Park trees, as search results quote them:

28. NYC Parks, Great Trees, https://www.nycgovparks.org/facilities/great-trees (the elm is number 38, the plane 43, the ginkgo 36)
29. New Zealand Tree Register, https://register.notabletrees.org.nz/tree/view/1079
30. City of Portland, https://www.portland.gov/trees/ginkgo-biloba, https://www.portland.gov/trees/quercus-palustris
31. California State University, Stanislaus, https://www.csustan.edu/campus-tree-story-map/maidenhair-tree-ginkgo-biloba
32. Maine Forest Service, https://www.maine.gov/DACF/mfs/publications/handbooks_guides/forest_trees/pdf/honeylocust.pdf
33. An arboretum's listing, quoted without saying which of these it is: https://www.fandm.edu/arboretum/complete-tree-species-listing/pin-oak-quercus-palustris,
    https://www.stonybrook.edu/__admin-units/arboretum/tree_collection/quercus_palustris.html
