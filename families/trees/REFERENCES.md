# Street trees: measured sizes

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

## Judged by eye

No measured figure was found for these: the angle of a plane's limbs and branches (only read off the
photographs above), the length of a branch beside its parent's, the odds of the three habits, the lean of a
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
