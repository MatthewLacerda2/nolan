# Real cars the kinds are held to

What real cars of about 1985 to 2015 measure, and where that was read. `measured.py` says how the same
numbers are read off a car of ours, each `kinds/<kind>.py` has the span of its kind (`MEASURED`), and the
seed sweep (`tests/pure_cars.py`) holds every car inside it. A span is widened by adding here the car that
has it. This is the only file of the family that names a real product.

Millimetres and degrees; **an empty cell was not found**. Nothing was estimated from a photograph.

- **AD**: auto-data.net, quoted from makers' data, unaudited. Width is without mirrors.
- **CVS**: Canadian Vehicle Specifications, Transport Canada, rounded to 1 cm; a cell in _italics_ is from
  it. Its North American bumpers are often longer, so an italic overhang need not add up with the row's length.
  A year and make open as
  `https://vpic.nhtsa.dot.gov/api/vehicles/GetCanadianVehicleSpecifications/?Year=<year>&Make=<make>&Model=&units=&format=json`;
  its codes are at https://vpic.nhtsa.dot.gov/Decoder/CaVehSpec?year=2026 .
- **GM**: the maker's own specification forms, to SAE J1100.
- **Crash-test reports** (NHTSA): measured on the car by the laboratory. `4476R002` is
  `https://nrd-static.nhtsa.dot.gov/reports/vehdb/v00000/v04400/v04476R002.pdf`.

- **CE**: carexpert.com.au, **CS**: carsales.com.au, **CG**: carsguide.com.au, quoted from makers' data, unaudited.
  Read through a search engine's extract, not on the page: the session that added them could not open the sites.
  So were the rows of the very long Sprinter, the short Ducato, the long and the jumbo Transit and the Crafter, whatever their site.

A tyre's diameter is computed from the base size printed: rim x 25.4 + 2 x width x aspect.

## Ratios

Least / median / greatest (number of cars). "Front share" is the front overhang's part of both.

|  | Wheel / height | Wheelbase / length | Front overhang / wheelbase | Rear overhang / wheelbase | Front share | Height / width | Front track / width | Rear track / width | Tyre width / wheel |
|---|---|---|---|---|---|---|---|---|---|
| Sedan A, upright late-80s three-box | 0.430 / 0.435 / 0.452 (5) | 0.564 / 0.585 / 0.599 (6) | 0.288 / 0.312 / 0.374 (6) | 0.382 / 0.398 / 0.441 (6) | 0.424 / 0.437 / 0.490 (6) | 0.812 / 0.823 / 0.845 (6) | 0.832 / 0.852 / 0.863 (5) | 0.840 / 0.848 / 0.860 (5) | 0.291 / 0.298 / 0.307 (5) |
| Sedan B, rounded mid-90s saloon | 0.417 / 0.445 / 0.463 (5) | 0.549 / 0.577 / 0.603 (6) | 0.346 / 0.353 / 0.384 (4) | 0.390 / 0.417 / 0.438 (4) | 0.458 / 0.463 / 0.470 (4) | 0.755 / 0.811 / 0.835 (6) | 0.844 / 0.860 / 0.866 (6) | 0.841 / 0.853 / 0.863 (6) | 0.301 / 0.310 / 0.317 (5) |
| Sedan C, low wedge with a short high tail, 2000s | 0.442 / 0.445 / 0.454 (6) | 0.570 / 0.587 / 0.611 (6) | 0.279 / 0.344 / 0.370 (6) | 0.344 / 0.368 / 0.410 (6) | 0.435 / 0.477 / 0.510 (6) | 0.777 / 0.794 / 0.820 (6) | 0.826 / 0.858 / 0.871 (6) | 0.833 / 0.854 / 0.871 (6) | 0.307 / 0.324 / 0.365 (6) |
| Sedan D, long formal saloon, long bonnet | 0.454 / 0.465 / 0.515 (6) | 0.541 / 0.567 / 0.595 (6) | 0.283 / 0.326 / 0.371 (6) | 0.399 / 0.440 / 0.478 (6) | 0.413 / 0.429 / 0.437 (6) | 0.727 / 0.756 / 0.791 (6) | 0.811 / 0.834 / 0.860 (6) | 0.833 / 0.836 / 0.854 (6) | 0.313 / 0.333 / 0.341 (6) |
| Sedan E, short compact with a tall cabin | 0.384 / 0.399 / 0.406 (6) | 0.568 / 0.579 / 0.619 (6) | 0.331 / 0.338 / 0.346 (3) | 0.377 / 0.379 / 0.414 (3) | 0.449 / 0.466 / 0.479 (3) | 0.876 / 0.880 / 0.905 (6) | 0.845 / 0.858 / 0.873 (6) | 0.836 / 0.851 / 0.876 (6) | 0.266 / 0.299 / 0.300 (6) |
| Sedan F, fastback-like saloon with a stub of a boot | 0.442 / 0.457 / 0.484 (7) | 0.565 / 0.586 / 0.596 (7) | 0.313 / 0.322 / 0.369 (7) | 0.359 / 0.386 / 0.408 (7) | 0.434 / 0.465 / 0.476 (7) | 0.743 / 0.778 / 0.808 (7) | 0.831 / 0.860 / 0.876 (7) | 0.837 / 0.856 / 0.884 (7) | 0.305 / 0.352 / 0.376 (7) |
| **Sedan, all** | 0.384 / 0.445 / 0.515 (35) | 0.541 / 0.581 / 0.619 (37) | 0.279 / 0.331 / 0.384 (32) | 0.344 / 0.397 / 0.478 (32) | 0.413 / 0.452 / 0.510 (32) | 0.727 / 0.805 / 0.905 (37) | 0.811 / 0.857 / 0.876 (36) | 0.833 / 0.851 / 0.884 (36) | 0.266 / 0.310 / 0.376 (35) |
| Sedan, GM forms |  | 0.535 / 0.561 / 0.590 (12) | 0.340 / 0.371 / 0.432 (12) | 0.343 / 0.407 / 0.487 (12) | 0.422 / 0.480 / 0.527 (13) | 0.736 / 0.805 / 0.824 (13) | 0.802 / 0.848 / 0.872 (13) | 0.788 / 0.832 / 0.861 (13) |  |
| **Hatchback** | 0.383 / 0.401 / 0.442 (8) | 0.605 / 0.640 / 0.680 (9) | 0.281 / 0.327 / 0.351 (7) | 0.235 / 0.283 / 0.311 (7) | 0.529 / 0.536 / 0.571 (7) | 0.829 / 0.870 / 0.910 (9) | 0.849 / 0.870 / 0.874 (9) | 0.827 / 0.861 / 0.870 (9) | 0.247 / 0.289 / 0.317 (8) |
| **Coupe** | 0.458 / 0.469 / 0.482 (9) | 0.558 / 0.576 / 0.609 (9) | 0.278 / 0.367 / 0.397 (8) | 0.309 / 0.358 / 0.416 (8) | 0.429 / 0.500 / 0.543 (8) | 0.731 / 0.756 / 0.799 (9) | 0.823 / 0.856 / 0.866 (9) | 0.823 / 0.852 / 0.872 (9) | 0.307 / 0.320 / 0.335 (9) |
| Coupe, GM forms |  | 0.523 / 0.547 / 0.588 (8) | 0.371 / 0.418 / 0.459 (8) | 0.304 / 0.409 / 0.465 (8) | 0.491 / 0.509 / 0.565 (8) | 0.691 / 0.754 / 0.810 (8) | 0.815 / 0.827 / 0.844 (8) | 0.808 / 0.827 / 0.837 (8) |  |
| **SUV and crossover** | 0.399 / 0.418 / 0.432 (12) | 0.567 / 0.590 / 0.610 (12) | 0.271 / 0.321 / 0.361 (11) | 0.341 / 0.364 / 0.422 (11) | 0.423 / 0.467 / 0.480 (11) | 0.902 / 0.935 / 1.000 (12) | 0.812 / 0.847 / 0.877 (12) | 0.823 / 0.846 / 0.877 (12) | 0.304 / 0.317 / 0.327 (12) |
| **Pickup** | 0.390 / 0.409 / 0.464 (9) | 0.566 / 0.605 / 0.645 (12) | 0.247 / 0.278 / 0.327 (7) | 0.312 / 0.366 / 0.418 (7) | 0.391 / 0.430 / 0.471 (7) | 0.902 / 0.954 / 1.016 (12) | 0.824 / 0.843 / 0.855 (10) | 0.806 / 0.842 / 0.850 (10) | 0.279 / 0.307 / 0.320 (9) |
| **Van** | 0.337 / 0.347 / 0.392 (10) | 0.592 / 0.619 / 0.674 (10) | 0.214 / 0.307 / 0.325 (8) | 0.277 / 0.332 / 0.408 (8) | 0.399 / 0.473 / 0.540 (8) | 0.877 / 1.005 / 1.054 (10) | 0.802 / 0.852 / 0.875 (10) | 0.815 / 0.851 / 0.865 (10) | 0.295 / 0.306 / 0.326 (10) |
| Pickup, single | 0.407 / 0.407 / 0.408 (3) | 0.566 / 0.597 / 0.608 (5) | 0.287 / 0.290 / 0.327 (3) | 0.345 / 0.384 / 0.418 (3) | 0.430 / 0.439 / 0.454 (3) | 0.904 / 0.942 / 0.977 (5) | 0.826 / 0.837 / 0.843 (4) | 0.810 / 0.831 / 0.843 (4) | 0.301 / 0.302 / 0.307 (3) |
| Pickup, extended | 0.390 / 0.409 / 0.464 (3) | 0.611 / 0.613 / 0.632 (3) | 0.247 / 0.262 / 0.278 (3) | 0.312 / 0.366 / 0.384 (3) | 0.391 / 0.417 / 0.471 (3) | 0.902 / 0.910 / 1.016 (3) | 0.843 / 0.845 / 0.849 (3) | 0.843 / 0.845 / 0.849 (3) | 0.302 / 0.317 / 0.320 (3) |
| Pickup, crew | 0.414 / 0.420 / 0.435 (3) | 0.591 / 0.607 / 0.645 (4) | 0.261 / 0.261 / 0.261 (1) | 0.365 / 0.365 / 0.365 (1) | 0.417 / 0.417 / 0.417 (1) | 0.940 / 0.967 / 1.014 (4) | 0.824 / 0.844 / 0.855 (3) | 0.806 / 0.841 / 0.850 (3) | 0.279 / 0.317 / 0.320 (3) |
| Van, panel | 0.337 / 0.343 / 0.358 (6) | 0.592 / 0.626 / 0.651 (6) | 0.214 / 0.298 / 0.325 (5) | 0.277 / 0.322 / 0.408 (5) | 0.399 / 0.473 / 0.540 (5) | 0.989 / 1.018 / 1.054 (6) | 0.828 / 0.852 / 0.875 (6) | 0.837 / 0.846 / 0.856 (6) | 0.295 / 0.306 / 0.326 (6) |
| Van, passenger | 0.343 / 0.374 / 0.392 (4) | 0.595 / 0.605 / 0.674 (4) | 0.298 / 0.317 / 0.323 (3) | 0.332 / 0.356 / 0.366 (3) | 0.464 / 0.473 / 0.476 (3) | 0.877 / 0.938 / 1.029 (4) | 0.802 / 0.851 / 0.857 (4) | 0.815 / 0.856 / 0.865 (4) | 0.305 / 0.309 / 0.315 (4) |

## How the kinds use them

- **The numbers that lead** (`kind.Design`) are the wheelbase, the height over the width, the windscreen
  foot behind the front axle and the beltline over the height; the rest hang from those. So a low roof
  brings its beltline and its wheels down with it.
- **The windscreen foot** is measured on the centreline, `screen_bow` ahead of where the glass meets
  the pillar, and its angle is the chord of the glass there, so the design draws both on the centreline.
- **The side's lean** aims at the side *glass* figure. The crash-test figure is taken from the sill to the
  window's top, over the shoulder, and reads a few degrees more.
- **The sedan's six classes** (A to F below) are its six designs, in that order: `eighties`, `nineties`,
  `sporty`, `executive`, `compact`, `streamline` (`kinds/sedan.py`). Each is held to its own class's span where
  that has at least four cars, else to the sedan's: all the classes and the makers' forms together.
- **The designs of the coupe and the SUV** are held to classes of the same sort, picked from the tables below;
  like the sedan's, which car goes in which is a judgement. The hatchback has nine cars and no four of one
  sort, so its four designs share its span.

  | Design | Its class |
  |---|---|
  | coupe `longnose` | Mustang IV, 3 Series coupe (E36), Prelude IV, 240SX (S14) |
  | coupe `angular` | the forms of the Storm 2+2 1992, Camaro 1988, Beretta 1988 and Cavalier coupe 1988, where inside the coupe's own span |
  | SUV `wagon` | Explorer III, X5 (E53), Tahoe, Grand Cherokee (WK) |
  | SUV `softroader` | RAV4 II, CR-V I, Forester I, Escape I |
  | pickup `fullsize` | Ram 1500 single and Club, Silverado II, F-150 2004; its width held to the kind's, as four widths within 2 cm leave no range |
  | pickup `midsize` | Frontier II King, Ranger II, Tacoma II Access and Double, L200 IV, Hilux 2005 |
  | van `highroof` | Sprinter (906) medium, high and very high roof, Ducato and short Ducato, Transit medium, long and jumbo, Crafter |
  | van `city` | Transit Connect standard and long, Berlingo, Kangoo Express, Caddy III |
  | van `passenger` | Caravan IV, Sienna II, Viano, Caravelle T5 |
  | pickup `worktruck` and `offroad`, van `cargo` | none of four: the kind's span |
  | coupe `curvy` and `muscular`, SUV `offroader` and `crossover` | none of four: the kind's span |

Too thin for a span (one to three cars, taken as a point to move toward):

| What | Found |
|---|---|
| lean of an SUV's glass | 15.5 on one; its sides 17.9 to 25.0 on four |
| lean of a pickup's glass | none; its sides 22.6 and 33.3 |
| lean of a van's glass | 18 on one, a minivan; its sides 20.2 and 26.2; a full-size van is judged flatter |
| lean of a hatchback's glass | 22 and 22.5 |
| ground clearance of an SUV | 175, 200, 200 |
| ground clearance of a hatchback | 120, 155, 155 |
| windscreen foot over the ground, outside sedans and coupes | one or two each |
| beltline of a van | 1075, 1082, 1211; ours come out at 1019 to 1190 |
| bonnet height | four cars, none a coupe or a van |

By eye, because nothing was found or it was found on another shape:

- **A van's windscreen**: only minivans were found, 28 to 33 on six, and a panel van stands
  more upright than those, so its angle has no span.
- A high-roof van's beltline, the height its screen ends at and how the roof climbs behind it (a step, a slope, a moulded cap); how long a van's doors are; how far a step
  bumper stands out (0.11 m); a bed's wheel houses, the gap between cab and bed.
- The radii of the nose and the tail in plan (`nose`, `tail`), the pillars' widths and where the doors
  are cut; the design hangs them from the windscreen's foot and the front wheel's arch. A front window is
  at least as long as the rear door's, and a rear door ends 0.1 m ahead of the rear axle to 0.2 m behind it, sooner on a short cabin.
- **The one side door of a two-door**: it takes 0.57 to 0.64 of the side glass, is 1.5 m long at most where the
  rear wheel and its own glass let it (up to 1.6 m where they do not), and ends 0.08 to 0.34 m ahead of that wheel's arch. No published door lengths were found.
- Rear screens of everything but sedans and coupes, and of any car after 1998. The least height of any rear
  glass, 0.28 m along it, is the least these cars had before their kinds had designs.
- A spare wheel in its cover, 2 cm deeper than its tyre is wide; the slope at which a roof rail ends.

**Not found**: corner radii in plan; the windscreen and side lean of full-size and panel vans; the glass lean of a
pickup; boot height outside the makers' forms (1988 to 1998); approach and departure angles for all but three
cars. The published pedestrian-safety corridors of front shapes (IHRA, and Crocetta et al.) refused to open.

## Plain sizes

|  | Length | Width | Height | Wheelbase | Wheel dia. | Tyre width |
|---|---|---|---|---|---|---|
| Sedan A | 4325 / 4422 / 4785 (n=6) | 1645 / 1692 / 1760 (n=6) | 1375 / 1406 / 1430 (n=6) | 2475 / 2618 / 2800 (n=6) | 601 / 615 / 634 (n=5) | 175 / 185 / 195 (n=5) |
| Sedan B | 4481 / 4630 / 5016 (n=6) | 1704 / 1732 / 1854 (n=6) | 1380 / 1415 / 1428 (n=6) | 2620 / 2687 / 2756 (n=6) | 596 / 634 / 648 (n=5) | 185 / 195 / 205 (n=5) |
| Sedan C | 4520 / 4670 / 4828 (n=6) | 1750 / 1806 / 1835 (n=6) | 1420 / 1435 / 1441 (n=6) | 2675 / 2720 / 2880 (n=6) | 632 / 634 / 654 (n=6) | 195 / 205 / 235 (n=6) |
| Sedan D | 4984 / 5068 / 5470 (n=6) | 1798 / 1874 / 1986 (n=6) | 1314 / 1439 / 1492 (n=6) | 2815 / 2922 / 3040 (n=6) | 648 / 676 / 688 (n=6) | 205 / 225 / 235 (n=6) |
| Sedan E | 4145 / 4280 / 4470 (n=6) | 1639 / 1695 / 1735 (n=6) | 1437 / 1502 / 1534 (n=6) | 2370 / 2476 / 2630 (n=6) | 578 / 583 / 622 (n=6) | 155 / 175 / 185 (n=6) |
| Sedan F | 4529 / 4820 / 4969 (n=7) | 1775 / 1855 / 1911 (n=7) | 1403 / 1428 / 1470 (n=7) | 2700 / 2795 / 2914 (n=7) | 632 / 652 / 687 (n=7) | 195 / 235 / 255 (n=7) |
| sedan | 4145 / 4675 / 5470 (n=37) | 1639 / 1780 / 1986 (n=37) | 1314 / 1430 / 1534 (n=37) | 2370 / 2711 / 3040 (n=37) | 578 / 634 / 688 (n=35) | 155 / 205 / 255 (n=35) |
| hatchback | 3626 / 3872 / 4152 (n=9) | 1572 / 1688 / 1735 (n=9) | 1373 / 1439 / 1530 (n=9) | 2420 / 2467 / 2615 (n=9) | 546 / 598 / 636 (n=8) | 135 / 175 / 185 (n=8) |
| coupe | 4041 / 4440 / 4765 (n=9) | 1710 / 1760 / 1823 (n=9) | 1290 / 1342 / 1415 (n=9) | 2422 / 2572 / 2700 (n=9) | 609 / 632 / 648 (n=9) | 195 / 205 / 205 (n=9) |
| suv | 4230 / 4485 / 4810 (n=12) | 1735 / 1786 / 1958 (n=12) | 1590 / 1696 / 1839 (n=12) | 2490 / 2625 / 2890 (n=12) | 668 / 702 / 750 (n=12) | 205 / 225 / 245 (n=12) |
| pickup | 4681 / 5200 / 6025 (n=12) | 1682 / 1842 / 2024 (n=12) | 1592 / 1778 / 1956 (n=12) | 2649 / 3148 / 3886 (n=12) | 648 / 734 / 774 (n=9) | 195 / 225 / 245 (n=9) |
| van | 4650 / 4848 / 5382 (n=10) | 1840 / 1904 / 2014 (n=10) | 1750 / 1940 / 2050 (n=10) | 2820 / 3015 / 3505 (n=10) | 654 / 673 / 734 (n=10) | 195 / 205 / 235 (n=10) |

## Angles and heights

|  | Status | sedan | hatchback | coupe | suv | pickup | van |
|---|---|---|---|---|---|---|---|
| Windscreen from horizontal | measured (NCAP, thesis) and quoted (GM) | 22.5 / 28.9 / 36.5 (n=34) | 25.0 / 29.0 / 31.7 (n=8) | 22.0 / 27.0 / 31.5 (n=11) | 28.1 / 33.7 / 61.3 (n=8) | 33.0 / 34.2 / 42.5 (n=5) | 28.2 / 29.9 / 33.0 (n=6) |
| Rear screen from horizontal | quoted (GM only, 1988 to 1998) | 24.5 / 29.5 / 55.5 (n=13) | 38.5 / 42.2 / 46.0 (n=2) | 16.5 / 20.0 / 39.0 (n=8) |  |  | 62.2 / 62.2 / 62.2 (n=1) |
| Side glass from vertical | quoted (GM) | 20.8 / 24.0 / 29.0 (n=13) | 22.0 / 22.2 / 22.5 (n=2) | 21.5 / 27.0 / 32.0 (n=8) | 15.5 / 15.5 / 15.5 (n=1) |  | 18.0 / 18.0 / 18.0 (n=1) |
| Side, sill to window top, from vertical | derived from measured (NCAP) | 19.0 / 28.1 / 36.5 (n=12) | 20.7 / 24.7 / 31.1 (n=4) | 28.3 / 28.6 / 31.4 (n=3) | 17.9 / 23.0 / 25.0 (n=4) | 22.6 / 27.9 / 33.3 (n=2) | 20.2 / 23.2 / 26.2 (n=2) |
| Beltline height | measured (NCAP) | 855 / 930 / 990 (n=16) | 855 / 916 / 975 (n=4) | 850 / 925 / 960 (n=5) | 966 / 1086 / 1135 (n=7) | 997 / 1179 / 1265 (n=5) | 1075 / 1082 / 1211 (n=3) |
| Cowl height | quoted (GM) | 880 / 936 / 1000 (n=13) | 871 / 871 / 871 (n=2) | 901 / 916 / 955 (n=7) | 1061 / 1061 / 1061 (n=1) |  | 1071 / 1071 / 1071 (n=1) |
| Deck height at the rear screen | quoted (GM) | 905 / 1010 / 1063 (n=11) |  | 918 / 988 / 1057 (n=5) |  |  |  |
| Cowl behind front axle | derived (CVS) | 20 / 320 / 600 (n=31) | 70 / 160 / 300 (n=5) | 20 / 260 / 500 (n=8) | 90 / 370 / 550 (n=11) | 290 / 355 / 430 (n=6) | -280 / -10 / 50 (n=5) |
| Boot length to bumper | CVS | 400 / 600 / 1040 (n=30) |  | 380 / 570 / 610 (n=7) |  |  |  |
| Side glass height | CVS | 300 / 380 / 440 (n=31) | 400 / 410 / 420 (n=5) | 270 / 315 / 360 (n=8) | 370 / 440 / 500 (n=11) | 410 / 430 / 470 (n=6) | 480 / 510 / 560 (n=5) |
| Ground clearance | quoted (AD, GM) | 120 / 145 / 165 (n=13) | 120 / 155 / 155 (n=3) | 112 / 148 / 165 (n=7) | 175 / 200 / 200 (n=3) | 175 / 203 / 241 (n=5) | 139 / 165 / 180 (n=5) |

## The cars

### Coupe

| Car | Years | L x W x H | Wheelbase | Tracks | Clear. | Overhangs | Tyre, dia. | Screen foot | Boot | Side glass | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Ford Mustang IV | 1993-1997 | 4610 x 1823 x 1342 | 2572 | 1539/1501 |  | _1020_/_1020_ | 205/65 R15, 648 | 420 | 600 | 330 | [AD](https://www.auto-data.net/en/ford-mustang-iv-3.8-v6-147hp-7787), CVS 1997 Ford 1997 MUSTANG 2DR COUPE BASE |
| Honda Civic VIII coupe | 2005-2008 | 4440 x 1751 x 1358 | 2650 | 1499/1526 | 154 | _870_/_920_ | 195/65 R15, 634 | 20 | 610 | 330 | [AD](https://www.auto-data.net/en/honda-civic-viii-coupe-1.8-i-vtec-140hp-50955), CVS 2008 Honda 2008 CIVIC 2DR COUPE FWD DX/DX-G/LX |
| Honda Accord VII coupe | 2002-2005 | 4765 x 1811 x 1415 | 2670 | 1552/1555 |  | _990_/_1110_ | 205/65 R15, 648 | 220 | 590 | 300 | [AD](https://www.auto-data.net/en/honda-accord-vii-coupe-2.4-i-vtec-160hp-12056), CVS 2003 Honda 2003 ACCORD 2DR COUPE LX-G/EX-L |
| BMW 3 Series coupe (E36) | 1993-1999 | 4433 x 1710 x 1366 | 2700 | 1408/1421 |  | _750_/_1000_ | 205/60 R15, 627 | 500 | 450 | 360 | [AD](https://www.auto-data.net/en/bmw-3-series-coupe-e36-316i-102hp-10050), CVS 1997 BMW 1997 318is 2DR COUPE |
| Toyota Celica (T23) | 1999-2006 | 4328 x 1735 x 1305 | 2600 | 1488/1478 |  | _910_/_830_ | 205/50 R16, 611 | 210 | 380 | 300 | [AD](https://www.auto-data.net/en/toyota-celica-t23-1.8-i-gt-r-182hp-3125), CVS 2003 Toyota 2003 CELICA 2DR LIFTBACK GT |
| Audi TT (8N) | 1998-2000 | 4041 x 1764 x 1346 | 2422 | 1528/1513 |  | _890_/_750_ | 205/55 R16, 632 | 210 |  | 270 | [AD](https://www.auto-data.net/en/audi-tt-coupe-8n-1.8-t-180hp-25905), CVS 2000 Audi 2000 TT 2DR QUATTRO HATCHBACK |
| Hyundai Tiburon (GK) | 2002-2004 | 4395 x 1760 x 1330 | 2530 | 1490/1490 |  | _990_/_860_ | 205/55 R16, 632 | 300 | 450 | 280 | [AD](https://www.auto-data.net/en/hyundai-tiburon-ii-gk-2.0-138hp-13937), CVS 2003 Hyundai 2003 TIBURON / SE |
| Nissan 240SX (S14) | 1994-1998 | 4501 x 1730 x 1295 | 2525 | 1481/1471 |  |  | 195/60 R15, 615 |  |  |  | [AD](https://www.auto-data.net/en/nissan-240sx-coupe-s14-2.4-155hp-42820) |
| Honda Prelude IV | 1992-1996 | 4440 x 1765 x 1290 | 2550 | 1525/1515 |  | _940_/_940_ | 195/65 R14, 609 | 480 | 570 | 340 | [AD](https://www.auto-data.net/en/honda-prelude-iv-bb-2.0i-16v-bb3-133hp-12199), CVS 1993 Honda 1993 PRELUDE 2DR COUPE |

### Hatchback

| Car | Years | L x W x H | Wheelbase | Tracks | Clear. | Overhangs | Tyre, dia. | Screen foot | Boot | Side glass | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| VW Golf II 5-door | 1983-1985 | 3985 x 1665 x 1415 | 2475 | 1413/1408 |  | 810/700 | 155/65 R13, 532 | 300 |  | 420 | [AD](https://www.auto-data.net/en/volkswagen-golf-ii-5-door-1.3-55hp-8757), CVS 1988 Volkswagen 1988 GOLF BASE/GL 4 DR HATCHBACK. tyre looks odd for this car; not used in the ratios |
| VW Golf IV | 1997-2006 | 4149 x 1735 x 1439 | 2511 | 1513/1494 |  | _880_/_780_ | 175/80 R14, 636 | 200 |  | 410 | [AD](https://www.auto-data.net/en/volkswagen-golf-iv-1.4-16v-75hp-8659), CVS 2000 Volkswagen 2000 GOLF 4DR HATCHBACK GLS/GLS TDI |
| Ford Focus I hatch | 1999-2005 | 4152 x 1698 x 1430 | 2615 | 1484/1477 |  | _890_/_780_ | 175/70 R14, 601 | 160 |  | 400 | [AD](https://www.auto-data.net/en/ford-focus-hatchback-i-1.4-16v-75hp-7361), CVS 2000 Ford 2000 FOCUS 2DR HATCHBACK ZX3. length 4152 here, 4270 in CVS |
| Honda Jazz/Fit I | 2002-2008 | 3830 x 1675 x 1525 | 2450 | 1460/1445 |  | _840_/_720_ | 185/55 R15, 584 | 130 |  | 410 | [AD](https://www.auto-data.net/en/honda-jazz-i-1.2-78hp-12140), CVS 2008 Honda 2008 FIT 4DR HATCH FWD /DX/LX/SPORT. length 3830 here, 3990 in CVS; US bumpers are longer |
| Peugeot 205 | 1983-1987 | 3705 x 1572 x 1373 | 2420 | 1350/1300 |  | 680/605 | 135/80 R13, 546 |  |  |  | [AD](https://www.auto-data.net/en/peugeot-205-i-741a-c-1.0-45hp-5663) |
| Peugeot 206+ | 2009-2013 | 3872 x 1655 x 1446 | 2443 | 1445/1433 |  |  | 175/65 R14, 583 |  |  |  | [AD](https://www.auto-data.net/en/peugeot-206-1.1i-60hp-34682) |
| Toyota Yaris II | 2005-2011 | 3750 x 1695 x 1530 | 2460 | 1475/1460 |  | _760_/_620_ | 185/60 R15, 603 | 70 |  | 400 | [AD](https://www.auto-data.net/en/toyota-yaris-ii-1.0-i-vvt-i-69hp-4052), CVS 2006 Toyota 2006 YARIS 4DR HATCH FWD LE/RS. length 3750 here, 3830 in CVS |
| Mini (R50) | 2001-2006 | 3626 x 1688 x 1408 | 2467 | 1458/1466 |  |  | 175/65 R15, 608 |  |  |  | [AD](https://www.auto-data.net/en/mini-hatch-r50-r53-cooper-1.6-i-16v-116hp-15333) |
| Renault Clio III | 2005-2009 | 3986 x 1719 x 1495 | 2575 | 1465/1460 | 120 | 805/606 | 165/65 R15, 596 |  |  |  | [AD](https://www.auto-data.net/en/renault-clio-iii-phase-i-5-door-1.2-16v-65hp-56132) |

### SUV and crossover

| Car | Years | L x W x H | Wheelbase | Tracks | Clear. | Overhangs | Tyre, dia. | Screen foot | Boot | Side glass | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Honda CR-V I | 1999-2002 | 4520 x 1750 x 1675 | 2620 | 1535/1535 |  | _840_/_940_ | 205/70 R15, 668 | 320 |  | 460 | [AD](https://www.auto-data.net/en/honda-cr-v-i-rd-2.0-16v-147hp-12342), CVS 1997 Honda 1997 CR-V 4DR SUV |
| Honda CR-V III | 2006-2010 | 4530 x 1820 x 1675 | 2630 | 1568/1570 | 175 | _890_/_1000_ | 225/65 R17, 724 | 90 |  | 400 | [AD](https://www.auto-data.net/en/honda-cr-v-iii-2.0-i-vtec-150hp-awd-12335), CVS 2008 Honda 2008 CR-V 4DR SUV AWD EX/EX-L |
| Toyota RAV4 II 5-door | 2000-2003 | 4230 x 1760 x _1690_ | 2490 | 1510/1500 |  | _770_/_850_ | 215/70 R16, 707 | 260 |  | 440 | [AD](https://www.auto-data.net/en/toyota-rav4-ii-xa20-5-door-1.8-vvti-125hp-3842), CVS 2003 Toyota 2003 RAV4 4DR SUV AWD. length 4230 here, 4100 in CVS |
| Ford Explorer II (2-door) | 1995-2003 | 4429 x 1783 x 1714 | 2593 | 1480/1480 |  | _860_/_1090_ | 225/70 R15, 696 | 440 |  | 480 | [AD](https://www.auto-data.net/en/ford-explorer-ii-4.0-v6-155hp-7866), CVS 1997 Ford 1997 EXPLORER 2DR 4X2 XL/SPORT. length 4429 here, 4540 in CVS |
| Jeep Cherokee (XJ) | 1988-1995 | 4240 x 1790 x 1630 | 2576 | 1473/1473 |  | _700_/_920_ | 215/70 R15, 682 | 550 |  | 370 | [AD](https://www.auto-data.net/en/jeep-cherokee-ii-xj-5-door-2.1-td-86hp-1131), CVS 1997 Jeep 1997 CHEROKEE 4DR/2WD 2.5L SE. auto-data width 1790 against 1730 in CVS |
| Jeep Grand Cherokee (WK) | 2005-2010 | 4750 x 1870 x 1740 | 2781 | 1575/1575 |  | _870_/_1090_ | 245/65 R17, 750 | 390 |  | 390 | [AD](https://www.auto-data.net/en/jeep-grand-cherokee-iii-wk-3.0-crd-218hp-4x4-automatic-1151), CVS 2006 Jeep 2006 GRAND CHEROKEE 4DR SUV 4WD LAREDO |
| BMW X5 (E53) | 2000-2003 | 4666 x 1872 x 1717 | 2820 | 1576/1576 |  | _870_/_1000_ | 235/65 R17, 737 | 370 |  | 470 | [AD](https://www.auto-data.net/en/bmw-x5-e53-3.0d-184hp-9786), CVS 2003 BMW 2003 X5 3.0i SUV |
| Ford Escape I | 2000-2007 | 4394 x 1780 x 1702 | 2619 | 1554/1550 |  | _850_/_920_ | 225/70 R15, 696 | 270 |  | 430 | [AD](https://www.auto-data.net/en/ford-escape-i-2.0-i-16v-xls-129hp-7306), CVS 2003 Ford 2003 ESCAPE 4DR SUV 2WD XLS |
| Nissan Qashqai I | 2008-2010 | 4315 x 1780 x 1605 | 2630 | 1540/1545 | 200 |  | 215/65 R16, 686 |  |  |  | [AD](https://www.auto-data.net/en/nissan-qashqai-i-j10-1.5-dci-103hp-729) |
| Chevrolet Tahoe (GMT410, 2-door) | 1996-1999 | 4788 x 1958 x 1839 | 2832 | 1590/1615 |  | _920_/_1030_ | 235/75 R15, 734 | 410 |  | 500 | [AD](https://www.auto-data.net/en/chevrolet-tahoe-gmt410-5.7-i-v8-258hp-14333), CVS 1997 Chevrolet 1997 TAHOE C1500 2DR SUV 4X2 BASE/LS/LT/SPORT |
| Ford Explorer III | 2002-2005 | 4810 x 1830 x 1830 | 2890 | 1545/1555 |  | _820_/_1120_ | 235/70 R16, 735 | 410 |  | 470 | [AD](https://www.auto-data.net/en/ford-explorer-iii-4.0-v6-213hp-7864), CVS 2003 Ford 2003 EXPLORER XLS/XLT/NBX/Eddie Bauer/Limited 4DR |
| Subaru Forester I | 1997-2000 | 4450 x 1735 x 1590 | 2525 | 1475/1450 |  | _910_/_1040_ | 205/70R15, 668 | 250 |  | 400 | [AD](https://www.auto-data.net/en/subaru-forester-i-2.0-122hp-16220), CVS 2000 Subaru 2000 FORESTER 4DR SUV AWD L/S/LTD |

### Pickup

| Car | Years | L x W x H | Wheelbase | Tracks | Clear. | Overhangs | Tyre, dia. | Screen foot | Boot | Side glass | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Nissan Frontier I, single | 1998-2000 | 4681 x 1689 x 1592 | 2649 | 1395/1389 | 175 |  | 195/75 R14, 648 |  |  |  | [AD](https://www.auto-data.net/en/nissan-frontier-i-regular-cab-d22-2.4-143hp-34309) |
| Nissan Frontier II, extended (King) | 2005-2009 | 5220 x 1850 x 1879 | 3200 | _1570_/1570 |  | _790_/_1230_ | 235/75 R15, 734 | 390 |  | 440 | [AD](https://www.auto-data.net/en/nissan-frontier-ii-king-cab-d40-2.5-154hp-785), CVS 2006 Nissan 2006 FRONTIER KING CAB S/BOX 4X2 SE/LE. auto-data prints front track 1225, a typo; CVS used |
| Ford Ranger II, crew (double) | 2006-2010 | 5075 x 1805 x 1745 | 3000 | 1488/1455 | 203 |  | 235/75 R15, 734 |  |  |  | [AD](https://www.auto-data.net/en/ford-ranger-ii-double-cab-2.3-143hp-30751) |
| Dodge Ram 1500, single, long bed | 1993-1998 | 5692 x 2017 x 1824 | 3429 | _1700_/_1700_ |  | _980_/_1180_ | 225/75 R16, 744 | 320 |  | 460 | [AD](https://www.auto-data.net/en/dodge-ram-1500-regular-cab-long-bed-br-be-3.9-v6-175hp-33797), CVS 1997 Dodge 1997 RAM 1500 REG CAB L/BOX 2WD. length 5692 here, 5590 in CVS |
| Dodge Ram 1500, extended (Club) | 1993-1998 | 5591 x 2017 x 1819 | 3531 | _1700_/_1700_ |  | _980_/_1100_ | 225/75 R16, 744 | 300 |  | 470 | [AD](https://www.auto-data.net/en/dodge-ram-1500-club-cab-short-bed-br-be-5.2-v8-220hp-33796), CVS 1997 Dodge 1997 RAM 1500 CLUB CAB S/BOX 2WD |
| Chevrolet Silverado II, crew | 2007-2014 | 6025 x 2024 x 1956 | 3886 | 1730/1702 |  |  |  |  |  |  | [AD](https://www.auto-data.net/en/chevrolet-silverado-1500-ii-crew-cab-standard-box-4.8-295hp-14499) |
| Toyota Tacoma II, extended (Access) | 2004-2012 | 5286 x 1834 x 1669 | 3231 | 1549/1549 | 241 | _850_/_1190_ | 245/75 R16, 774 | 410 |  | 410 | [AD](https://www.auto-data.net/en/toyota-tacoma-ii-access-cab-2.7-159hp-4wd-37317), CVS 2006 Toyota 2006 TACOMA ACCESS P/U EXT CAB S/BOX RWD |
| Toyota Tacoma II, crew (Double) | 2004-2012 | 5286 x 1895 x 1781 | 3246 | 1600/1610 | 215 | _850_/_1190_ | 245/75 R16, 774 | 430 |  | 420 | [AD](https://www.auto-data.net/en/toyota-tacoma-ii-double-cab-2.7-160hp-4wd-32901), CVS 2006 Toyota 2006 TACOMA DOUBLE P/U EXT CAB S/BOX 4WD (MANUAL) |
| VW Amarok, single | 2010-2016 | 5181 x 1944 x 1820 | 3095 |  | 203 | 898/1188 |  |  |  |  | [AD](https://www.auto-data.net/en/volkswagen-amarok-i-single-cab-2.0-tdi-140hp-20553) |
| Mitsubishi L200 IV, crew (double) | 2006-2010 | 5000 x 1750 x 1775 | 3000 |  |  |  | 205/80 R16, 734 |  |  |  | [AD](https://www.auto-data.net/en/mitsubishi-l200-iv-double-cab-2.5-td-136hp-duble-cab-15582) |
| Chevrolet S-10, single | 1993-2001 | _4790_ x 1682 x 1643 | _2750_ | 1412/1363 |  | _900_/_1150_ | 205/70 R15, 668 | 290 |  | 420 | [AD](https://www.auto-data.net/en/chevrolet-s-10-pickup-4.3-i-v6-161hp-14456), CVS 1997 Chevrolet 1997 S-10 P/U REG CAB S/BOX S/SIDE. auto-data prints 4490/2718, which CVS contradicts; CVS used |
| Toyota Hilux SR5, crew | 2005 | 5255 x 1835 x 1810 | 3085 |  | 210 |  |  |  |  |  | [CE](https://www.carexpert.com.au/toyota/hilux/1995--jjoa5gss20050321) |
| Ford F-150, extended (SuperCab) | 2004 | 5837 x 2004 x 1913 | 3683 |  |  |  |  |  |  |  | [Autoblog](https://www.autoblog.com/buy/2004-Ford-F_150-FX4__4x4_Super_Cab_Styleside_6.5_ft._box_145_in._WB/specs/), in inches |
| Ford F-150 SVT Raptor, extended | 2010 | 5611 x 2192 x 1991 | 3386 | 1869/1869 | 236 or 284 |  | 315/70 R17, 873 |  |  |  | [autoevolution](https://www.autoevolution.com/engine/ford-f-150-raptor-svt-2009-62-v8-411-hp.html), in inches; wheelbase from [ford-trucks](https://www.ford-trucks.com/specs/2011-2/2011-f-150-svt-raptor-specifications/). Clearance 9.3 in there, 11.2 in at [KBB](https://www.kbb.com/ford/f150-super-cab/2010/specs) |
| Toyota Hilux, single | 1997-2004 | 4690 x 1690 x 1650 | 2850 | 1410/1420 |  |  |  |  |  |  | [AD](https://www.auto-data.net/en/toyota-hilux-pick-up-2.0-i-110hp-3266) |

### Van

| Car | Years | L x W x H | Wheelbase | Tracks | Clear. | Overhangs | Tyre, dia. | Screen foot | Boot | Side glass | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| VW Transporter T4 panel | 1990-1992 | 4650 x 1840 x 1940 | 2920 | 1575/1540 | 180 | _940_/_870_ | 195/70 R15, 654 | -280 |  | 500 | [AD](https://www.auto-data.net/en/volkswagen-transporter-t4-panel-van-1.8-67hp-l1h1-50422), CVS 1997 Volkswagen 1997 EUROVAN GLS. length 4650 here, 4740 in CVS |
| VW Transporter T5 panel | 2006-2009 | 4890 x 1904 x 1959 | 3000 | 1628/1628 | 165 | 894/996 | 205/65 R16, 673 |  |  |  | [AD](https://www.auto-data.net/en/volkswagen-transporter-t5-panel-van-1.9-tdi-102hp-dpf-l1h1-49987) |
| Renault Trafic II panel | 2001-2006 | 4782 x 1904 x 1940 | 3098 | 1615/1630 |  |  | 195/65 R16, 660 |  |  |  | [AD](https://www.auto-data.net/en/renault-trafic-ii-phase-i-1.9-dci-100hp-l1h1-20313) |
| Citroen Jumpy II panel | 2007-2010 | 4805 x 1895 x 1880 | 3000 | 1570/1604 |  | 975/830 | 215/65 R15, 660 |  |  |  | [AD](https://www.auto-data.net/en/citroen-jumpy-ii-1.6-hdi-90hp-l1h1-18266) |
| Chevrolet Astro | 1985-1995 | 4761 x 1969 x 1947 | 2820 | 1654/1654 |  | _800_/_1150_ | 205/70 R15, 668 | -10 |  | 510 | [AD](https://www.auto-data.net/en/chevrolet-astro-4.3-i-v6-163hp-14360), CVS 1990 Chevrolet 1990 ASTRO EXTENDED LENGTH BASE CARGO VAN. auto-data height 1947 against 1870 in CVS |
| Ford Econoline panel | 1999-2003 | 5382 x 2014 x 2050 | 3505 | 1763/1702 |  | _750_/_1130_ | 235/75 R15, 734 | 50 |  | 560 | [AD](https://www.auto-data.net/en/ford-econoline-e-4.2-i-v6-193hp-8125), CVS 2003 Ford 2003 E-150 ECONOLINE VAN |
| Dodge Caravan IV LWB passenger | 2000-2007 | 5093 x 1995 x 1750 | 3030 | 1600/1625 | 140 | _960_/_1110_ | 215/70 R15, 682 | -10 |  | 520 | [AD](https://www.auto-data.net/en/dodge-caravan-iv-lwb-3.3-v6-182hp-4x4-automatic-30102), CVS 2003 Dodge 2003 GRAND CARAVAN AWD SPORT/ES |
| Toyota Sienna II passenger | 2003-2006 | 5080 x 1966 x 1750 | 3030 | 1666/1700 |  | _980_/_1080_ | 215/65 R16, 686 | 0 |  | 480 | [AD](https://www.auto-data.net/en/toyota-sienna-ii-3.3-i-v6-24v-233hp-4047), CVS 2006 Toyota 2006 SIENNA FWD  /CE/LE |
| Mercedes-Benz Viano passenger | 2007-2010 | 4748 x 1901 x 1875 | 3200 | 1630/1630 |  |  | 205/65 R16, 673 |  |  |  | [AD](https://www.auto-data.net/en/mercedes-benz-viano-w639-2.0-cdi-115hp-automatic-compact-dpf-13141) |
| Chevrolet Express 1500 | 2003 | 5692 x 2017 x 2073 | 3429 |  |  |  |  |  |  |  | [press release](https://www2020.theautochannel.com/news/2002/03/07/036841.html), in inches |
| Mercedes-Benz Sprinter (906), medium roof | 2006 | 5245 x 1993 x 2415 |  | 1710/1716 | 189 to 196 |  | 235/65 R16, 712 |  |  |  | [CE](https://www.carexpert.com.au/mercedes-benz/sprinter/2006/dimensions), tracks and tyre [CS](https://www.carsales.com.au/research/mercedes-benz/sprinter/2006/311cdi/1eaff9a3-1594-4679-86b7-611b792d97aa), clearance [CG](https://www.carsguide.com.au/mercedes-benz/sprinter/price/2006/311-lwb) |
| Mercedes-Benz Sprinter (906), high roof | 2006 | 5910 x 1993 x 2720 | 3665 | 1710/1716 |  |  | 235/65 R16, 712 |  |  |  | [CE](https://www.carexpert.com.au/mercedes-benz/sprinter/2006/dimensions) |
| Fiat Ducato | 2007 | 5413 x 2050 x 2524 | 3450 | 1810/1790 |  | 948/1015 | 225/75 R16, 744 |  |  |  | [CE](https://www.carexpert.com.au/fiat/ducato/2007-2-3l-panel-van-fwd-diesel-manual-jogam8ow20090707), front overhang from a [shorter one](https://www.carexpert.com.au/fiat/ducato/2007-base-jjgoo8ok20090302); one extract prints the height as the width |
| Ford Transit, medium roof | 2006-2007 | 5230 x 1974 x 2387 | 3300 |  |  |  | 205/75 R16, 714 |  |  |  | [CG](https://www.carsguide.com.au/ford/transit/car-dimensions/2007), tyre one of several [listed](https://tirewheelguide.com/sizes/ford/transit/2006/) |
| Mercedes-Benz Sprinter (906), long, very high roof | 2006 | 6945 x 1993 x 2930 | 4325 |  |  |  |  |  |  |  | [CE](https://www.carexpert.com.au/mercedes-benz/sprinter/2006/dimensions) |
| Fiat Ducato, short | 2007 | 4963 x 2050 x 2254 | 3000 |  |  |  |  |  |  |  | [getoutlines](https://getoutlines.com/blueprints/8663/2007-fiat-ducato-swb-van-blueprints), height [vanreviewer](https://vanreviewer.co.uk/fiat/ducato/dimensions/3838) |
| Ford Transit, long, medium roof | 2006 | 5680 x 1974 x 2397 | 3750 |  |  |  |  |  |  |  | [CS](https://www.carsales.com.au/research/ford/transit/2006/no-badge/91476b4e-529c-4be1-bbe4-79b9176d8ad7/) |
| Ford Transit, jumbo, high roof | 2006 | 6403 x 1974 x 2622 | 3750 |  |  |  |  |  |  |  | [autotrader](https://www.autotrader.com.au/ford/transit/dimensions/2006) |
| VW Crafter, medium, high roof | 2006 | 5905 x 1993 x 2705 | 3665 |  |  |  |  |  |  |  | [Auto Express](https://www.autoexpress.co.uk/volkswagen/crafter/64673/2008-2016-van), wheelbase [Wikipedia](https://www.wikiwand.com/en/Volkswagen_Crafter) |
| Ford Transit Connect, standard | 2009 | 4525 x 1795 x 1980 | 2912 |  |  |  | 205/65 R15, 648 |  |  |  | [AD](https://auto-data.net/en/ford-transit-connect-i-facelift-2009-crew-van-l2h2-1.8-tdci-90hp-53414), tyre [Firestone](https://vehicle.firestonecompleteautocare.com/ford/transit-connect/2010/tires) |
| Ford Transit Connect, long | 2010 | 4587 x 1795 x 2014 | 2912 |  |  |  | 205/65 R15, 648 |  |  |  | [AD](https://auto-data.net/en/ford-transit-connect-i-facelift-2009-crew-van-l2h2-2.0-136hp-automatic-53418) |
| Citroen Berlingo | 2003 | 4137 x 1724 x 1810 | 2693 |  |  |  |  |  |  |  | [encycarpedia](https://www.encycarpedia.com/citroen/03-berlingo-estate-1-4-mpv) |
| Renault Kangoo Express | 2003 | 4035 x 1672 x 1835 | 2605 |  |  |  |  |  |  |  | [AD](https://www.auto-data.net/en/renault-kangoo-i-express-fc-facelift-2003-1.6-16v-95hp-33865) |
| VW Caddy III | 2004 | 4405 x 1802 x 1833 | 2682 |  |  |  |  |  |  |  | [AD](https://auto-data.net/en/volkswagen-caddy-iii-1.4-16v-75hp-8859) |
| VW Caravelle T5 passenger | 2003-2009 | 4890 x 1904 x 1959 | 3000 | 1628/1628 | 165 | 894/996 | 205/65 R16, 673 |  |  |  | [AD](https://www.auto-data.net/en/volkswagen-caravelle-t5-1.9-tdi-105hp-49252) |

Pickups by cab: single = Frontier I, Ram long bed, Amarok, S-10, Hilux; extended = Frontier II King, Ram Club, Tacoma Access;
crew = Ranger II, Silverado II, Tacoma Double, L200. The Ranger here is the one sold outside North America.

### Sedan, by class

Which car goes in which class is a judgement, not a source's.

### Sedan A. Upright late-80s three-box

| Car | Years | L x W x H | Wheelbase | Tracks | Clear. | Overhangs | Tyre, dia. | Screen foot | Boot | Side glass | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mercedes-Benz 190 (W201) | 1982-1988 | 4450 x 1690 x 1375 | 2665 | 1440/1420 |  | _770_/_1020_ | 185/65 R15, 622 | 460 | 620 | 380 | [AD](https://www.auto-data.net/en/mercedes-benz-190-w201-e-2.0-122hp-12800), CVS 1988 Mercedes-Benz 1988 190E 2.3 SEDAN |
| BMW 3 Series sedan (E30) | 1984-1987 | 4325 x 1645 x 1380 | 2570 | 1407/1415 |  | 761/994 | 175/70 R14, 601 | 450 | 660 | 390 | [AD](https://www.auto-data.net/en/bmw-3-series-sedan-e30-318i-105hp-10074), CVS 1990 BMW 1990 318i/325i 4DR SEDAN |
| Volvo 740 | 1985-1989 | 4785 x 1760 x 1430 | _2770_ |  |  | _900_/_1130_ |  | 500 | 880 | 410 | [AD](https://www.auto-data.net/en/volvo-740-744-2.3-113hp-9401), CVS 1988 Volvo 1988 740 GLE/TURBO 4 DR SEDAN |
| VW Jetta II | 1983-1987 | 4385 x 1675 x 1415 | 2475 | 1425/1420 |  | _860_/_1090_ | 185/70 R14, 615 | 270 | 640 | 420 | [AD](https://www.auto-data.net/en/volkswagen-jetta-ii-1.6-70hp-9117), CVS 1988 Volkswagen 1988 JETTA BASE/GL 4 DR SEDAN |
| Mercedes-Benz E (W124) | 1993-1995 | 4740 x 1740 x 1430 | 2800 | 1501/1491 |  | _840_/_1140_ | 195/65 R15, 634 | 470 | 610 | 390 | [AD](https://www.auto-data.net/en/mercedes-benz-e-class-w124-e-200-136hp-12994), CVS 1993 Mercedes-Benz 1993 300E 2.8/300D 2.5 4DR SEDAN |
| Audi 80 (B3) | 1986-1988 | 4393 x 1695 x 1397 | 2546 | 1411/1430 |  | _950_/_990_ | 175/70 R14, 601 | 220 | 400 | 400 | [AD](https://www.auto-data.net/en/audi-80-b3-typ-89-89q-8a-1.6-75hp-4577), CVS 1988 Audi 1988 90 QUATTRO |

### Sedan B. Rounded mid-90s saloon

| Car | Years | L x W x H | Wheelbase | Tracks | Clear. | Overhangs | Tyre, dia. | Screen foot | Boot | Side glass | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Ford Taurus III | 1995-1999 | 5016 x 1854 x 1400 | 2756 | 1565/1560 |  | _1060_/_1210_ | 205/65 R15, 648 | 170 | 710 | 400 | [AD](https://www.auto-data.net/en/ford-taurus-iii-3.0-v6-145hp-automatic-7924), CVS 1997 Ford 1997 TAURUS 4DR SEDAN GL/LX |
| Ford Mondeo I sedan | 1994-1996 | 4481 x 1749 x 1428 | 2704 | 1503/1487 |  |  | 185/65 R14, 596 |  |  |  | [AD](https://www.auto-data.net/en/ford-mondeo-i-sedan-1.6-i-16v-88hp-7722) |
| Opel Vectra B | 1995-1998 | 4495 x 1707 x 1425 | 2637 | 1464/1467 | 160 |  | 195/65 R15, 634 |  |  |  | [AD](https://www.auto-data.net/en/opel-vectra-b-1.6i-16v-100hp-2262) |
| Toyota Camry (XV20) | 1996-1999 | 4765 x 1785 x 1410 | 2670 | 1545/1520 |  | 960/1135 | 205/65 R15, 648 | 310 | 660 | 390 | [AD](https://www.auto-data.net/en/toyota-camry-iv-xv20-sport-2.2-128hp-automatic-28756), CVS 1997 Toyota 1997 CAMRY 4DR SEDAN CE/LE |
| Honda Accord V | 1993-1996 | 4675 x 1715 x 1380 | 2720 | 1475/1480 |  | _940_/_1060_ | 185/70 R14, 615 | 280 | 540 | 400 | [AD](https://www.auto-data.net/en/honda-accord-v-cc7-2.0-i-115hp-12074), CVS 1997 Honda 1997 ACCORD 4DR SEDAN EX/LX |
| Nissan Altima I | 1993-1997 | 4585 x 1704 x 1420 | 2620 | 1466/1455 | 145 | _910_/_1070_ | 205/65 R16, 673 | 310 | 600 | 370 | [AD](https://www.auto-data.net/en/nissan-altima-i-2.4i-150hp-780), CVS 1997 Nissan 1997 ALTIMA 4DR SEDAN XE/SE. tyre looks odd for this car; not used in the ratios |

### Sedan C. Low wedge with a short high tail, 2000s

| Car | Years | L x W x H | Wheelbase | Tracks | Clear. | Overhangs | Tyre, dia. | Screen foot | Boot | Side glass | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| BMW 3 Series (E90) | 2005-2007 | 4520 x 1817 x 1421 | 2760 | 1500/1513 |  | _770_/_1000_ | 205/55 R16, 632 | 480 | 470 | 370 | [AD](https://www.auto-data.net/en/bmw-3-series-sedan-e90-318i-129hp-9927), CVS 2006 BMW 2006 323i/325i 4DR SEDAN RWD |
| Honda Civic VIII sedan | 2006-2011 | 4545 x 1750 x 1435 | 2700 | 1500/1500 |  | _870_/_930_ | 195/65 R15, 634 | 20 | 450 | 390 | [AD](https://www.auto-data.net/en/honda-civic-viii-sedan-1.8i-16v-140hp-12215), CVS 2006 Honda 2006 CIVIC 4DR SEDAN FWD DX/DX-G/LX/EX |
| Mazda6 I sedan | 2002-2005 | 4680 x 1780 x 1435 | 2675 | 1550/1550 | 130 | _980_/_1100_ | 195/65 R15, 634 | 220 | 590 | 350 | [AD](https://www.auto-data.net/en/mazda-6-i-sedan-typ-gg-gy-gg1-1.8-120hp-31716), CVS 2006 Mazda 2006 MAZDA6 4DR SEDAN FWD  /GS-I4/GT-I4. length 4680 here, 4760 in CVS |
| Cadillac CTS I | 2003-2007 | 4828 x 1795 x 1441 | 2880 | 1524/1524 |  | _850_/_1080_ | 225/55 R16, 654 | 420 | 600 | 370 | [AD](https://www.auto-data.net/en/cadillac-cts-i-2.8i-v6-24v-215hp-11700), CVS 2003 Cadillac 2003 CTS Deluxe/Sport |
| Acura TL III | 2006-2008 | 4808 x 1835 x 1440 | 2740 | 1577/1575 |  | _1010_/_1060_ | 235/45 R17, 643 | 210 | 550 | 360 | [AD](https://www.auto-data.net/en/acura-tl-iii-ua6-7-3.2-i-v6-24v-261hp-1068), CVS 2006 Acura 2006 TL 4DR SEDAN FWD /DYNAMIC PACK |
| Alfa Romeo 159 | 2005-2010 | 4660 x 1828 x 1420 | 2700 | 1578/1555 |  | 1000/960 | 205/55 R 16, 632 |  |  |  | [AD](https://www.auto-data.net/en/alfa-romeo-159-1.9-jtdm-16v-150hp-1539) |

### Sedan D. Long formal saloon, long bonnet

| Car | Years | L x W x H | Wheelbase | Tracks | Clear. | Overhangs | Tyre, dia. | Screen foot | Boot | Side glass | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mercedes-Benz S (W140) | 1991-1993 | 5113 x 1886 x 1492 | 3040 | 1602/1574 |  | _860_/_1220_ | 235/60 R16, 688 | 600 | 600 | 440 | [AD](https://www.auto-data.net/en/mercedes-benz-s-class-w140-300-se-231hp-13079), CVS 1993 Mercedes-Benz 1993 300SE/300SD 4DR SEDAN |
| BMW 7 Series (E38) | 1995-1998 | 4984 x 1862 x 1435 | 2930 | 1552/1568 |  | _900_/_1170_ | 215/65 R16, 686 | 450 | 660 | 390 | [AD](https://www.auto-data.net/en/bmw-7-series-e38-728i-193hp-9729), CVS 1997 BMW 1997 740i 4DR SEDAN |
| Jaguar XJ (X300) | 1994-1997 | 5023 x 1798 x 1314 | 2870 | 1500/1498 |  | _920_/_1240_ | 225/60 R16, 676 | 560 | 950 | 330 | [AD](https://www.auto-data.net/en/jaguar-xj-x300-3.2-24v-classic-211hp-185), CVS 1997 Jaguar 1997 XJ6 4DR SEDAN |
| Lexus LS 400 | 1989-1992 | 5005 x 1820 x 1425 | 2815 | 1565/1555 |  | _930_/_1260_ | 205/65 R15, 648 | 410 | 720 | 370 | [AD](https://www.auto-data.net/en/lexus-ls-i-400-v8-245hp-automatic-5885), CVS 1990 Lexus 1990 LS400 4DR SEDAN |
| Lincoln Town Car III | 1998-2001 | 5470 x 1985 x 1470 | 2990 | 1610/1660 |  | _1070_/_1410_ | 225/60 R16, 676 | 440 | 1040 | 380 | [AD](https://www.auto-data.net/en/lincoln-town-car-iii-fn145-4.6-v8-223hp-8208), CVS 2003 Lincoln 2003 TOWN CAR SIGNATURE/SIGNATURE PREMIUM. overhangs from the 2003 CVS row; the 2000 row has front and rear swapped |
| Ford Crown Victoria (P7) | 1999-2003 | 5385 x 1986 x 1443 | 2913 | 1610/1659 |  | _1080_/_1390_ | 225/60 R16, 676 | 570 | 970 | 410 | [AD](https://www.auto-data.net/en/ford-crown-victoria-p7-4.6-i-v8-223hp-8102), CVS 2000 Ford 2000 CROWN VICTORIA 4DR SEDAN BASE/LX |

### Sedan E. Short compact with a tall cabin

| Car | Years | L x W x H | Wheelbase | Tracks | Clear. | Overhangs | Tyre, dia. | Screen foot | Boot | Side glass | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Dacia Logan I | 2004-2008 | 4250 x 1735 x 1525 | 2630 | 1466/1456 |  |  | 165/80 R14, 620 |  |  |  | [AD](https://www.auto-data.net/en/dacia-logan-i-1.4-i-75hp-15891) |
| Toyota Echo sedan | 1999-2005 | 4145 x 1660 x 1500 | 2370 | 1440/1420 |  | _800_/_980_ | 175/65 R14, 583 | 130 | 430 | 400 | [AD](https://www.auto-data.net/en/toyota-echo-1.5i-16v-109hp-3836), CVS 2000 Toyota 2000 ECHO 4DR SEDAN |
| Honda Fit Aria | 2003-2009 | 4310 x 1695 x 1485 | 2450 | 1455/1455 |  |  | 175/65 R14, 583 |  |  |  | [AD](https://www.auto-data.net/en/honda-fit-aria-1.5-i-16v-110hp-12315) |
| Nissan Versa sedan | 2006-2011 | _4470_ x 1695 x 1534 | 2600 | 1480/1485 |  | _900_/_980_ | 185/65R15, 622 | 100 | 560 | 410 | [AD](https://www.auto-data.net/en/nissan-versa-sedan-1.8-16v-124hp-813), CVS 2008 Nissan 2008 VERSA 4DR SEDAN FWD 1.8S/1.8SL. auto-data's 4295 is the hatchback's length; CVS used |
| Chevrolet Aveo sedan | 2004- | 4310 x 1710 x 1505 | 2480 | 1450/1430 |  | _820_/_940_ | 155/80 R13, 578 | 100 | 450 | 390 | [AD](https://www.auto-data.net/en/chevrolet-aveo-sedan-1.2-i-8v-72hp-14427), CVS 2006 Chevrolet 2006 AVEO 4DR SEDAN FWD /LS. length 4310 here, 4240 in CVS |
| Renault Symbol I | 2002-2008 | 4171 x 1639 x 1437 | 2472 | 1406/1386 |  |  | 175/65 R14, 583 |  |  |  | [AD](https://www.auto-data.net/en/renault-symbol-i-facelift-2002-1.4-16v-98hp-10663) |

### Sedan F. Fastback-like saloon with a stub of a boot

| Car | Years | L x W x H | Wheelbase | Tracks | Clear. | Overhangs | Tyre, dia. | Screen foot | Boot | Side glass | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mercedes-Benz CLS (C219) | 2004-2006 | 4913 x 1873 x 1403 | 2854 | 1593/1603 |  | 894/1165 | 245/45 R17, 652 | 450 | 610 | 300 | [AD](https://www.auto-data.net/en/mercedes-benz-cls-coupe-c219-cls-350-v6-272hp-7g-tronic-28492), CVS 2006 Mercedes-Benz 2006 CLS500 4DR COUPE RWD |
| VW Passat CC | 2009-2012 | 4799 x 1855 x 1417 | 2711 | 1552/1559 |  | _1000_/_1100_ | 235/45 R17, 643 | 170 | 520 | 310 | [AD](https://www.auto-data.net/en/volkswagen-passat-cc-i-1.8-tsi-152hp-8865), CVS 2012 Volkswagen 2012 PASSAT CC 4DR SEDAN 2.0T |
| Hyundai Sonata VI (YF) | 2009-2012 | 4820 x 1835 x 1470 | 2795 | 1597/1597 |  | _940_/_1080_ | 205/65 R16, 673 | 320 | 600 | 320 | [AD](https://www.auto-data.net/en/hyundai-sonata-vi-yf-2.0-165hp-29520), CVS 2012 Hyundai 2012 SONATA 4DR SEDAN GL/GLS/LIMITED |
| Hyundai Elantra V | 2010-2013 | 4529 x 1775 x 1435 | 2700 | 1556/1568 |  | _870_/_970_ | 195/65 R15, 634 | 170 | 480 | 330 | [AD](https://www.auto-data.net/en/hyundai-elantra-v-1.8-148hp-42297), CVS 2012 Hyundai 2012 ELANTRA 4 DR SEDAN AUTO L/GL/GLS/LIMITED |
| Jaguar XF (X250) | 2007-2009 | 4961 x 1877 x 1460 | 2909 | 1559/1571 |  | _910_/_1150_ | 235/50R17, 667 | 380 | 550 | 340 | [AD](https://www.auto-data.net/en/jaguar-xf-x250-2.7d-207hp-automatic-248), CVS 2012 Jaguar 2012 XF 4DR SEDAN RWD |
| Audi A7 (C7), five-door | 2010-2014 | 4969 x 1911 x 1420 | 2914 | 1644/1635 |  | _930_/_1120_ | 255/45 R18, 687 | 470 |  | 340 | [AD](https://www.auto-data.net/en/audi-a7-sportback-c7-2.8-fsi-v6-204hp-multitronic-19127), CVS 2012 Audi 2012 A7 4DR HATCHBACK 3.0 TFSI QUATTRO PREMIUM/PRE |
| Volvo S60 I | 2004-2009 | 4576 x 1804 x 1428 | 2715 | 1563/1560 |  | _890_/_990_ | 205/55 R16, 632 | 220 | 440 | 370 | [AD](https://www.auto-data.net/en/volvo-s60-2.0-i-t-180hp-9215), CVS 2003 Volvo 2003 S60 4DR SEDAN 2.4/ 2.4T/ T5 |

## Other measurements

### General Motors forms

| Car | Body | Wheelbase | Length | Width | Height | Ovh. F | Ovh. R | Track F/R | Clear. | Windscreen | Rear screen | Side glass from vertical | Cowl height | Deck height | Cowl behind front axle | Boot length | Source (PDF page) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Corsica 1988 | sedan | 2627 | 4659 | 1733 | 1428 | 975 | 1057 | 1413/1404 | 149 | 29.5 | 29.5 | 24 | 951 | 1053 | 353 | 675 | [GM p25](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1988-Chevrolet-Corsica.pdf) |
| Caprice 1988 | sedan | 2945 | 5386 | 1914 | 1433 | 1030 | 1411 | 1568/1542 | 148 | 36.5 | 48.5 | 24.5 | 1000 | 1023 | 706 | 1284 | [GM p59](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1988-Chevrolet-Caprice.pdf) |
| Cavalier 1988 | sedan | 2571 | 4433 | 1685 | 1361 | 981 | 881 | 1412/1402 | 141 | 35 | 41 | 21.5 | 940 |  | 462 |  | [GM p33](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1988-Chevrolet-Cavalier.pdf) |
| Celebrity 1988 | sedan | 2664 | 4783 | 1760 | 1375 | 1034 | 1085 | 1492/1447 |  | 33 | 55.5 | 21.5 | 936 |  | 412 |  | [GM p38](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1988-Chevrolet-Celebrity.pdf) |
| Nova 1988 | sedan | 2430 | 4225 | 1635 | 1340 | 845 | 950 | 1425/1405 |  | 33.2 | 33 | 20.8 | 895 | 960 | 395 | 510 | [GM p41](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1988-Chevrolet-Nova.pdf) |
| Spectrum 1988 | sedan | 2400 | 4069 | 1616 | 1320 | 815 | 854 | 1406/1386 |  | 31.9 | 40 | 21.5 | 915 | 905 | 329 | 531 | [GM p38](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1988-Chevrolet-Spectrum.pdf) |
| Lumina 1990 | sedan | 2730 | 5020 | 1803 | 1361 | 1179 | 1111 | 1512/1472 | 149 | 31 | 33.5 | 24.5 | 934 | 1001 |  |  | [GM p36](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1990-Chevrolet-Lumina.pdf) |
| Caprice 1991 | sedan | 2945 | 5439 | 1956 | 1440 | 1059 | 1435 | 1568/1542 | 157 | 29.5 | 24.5 | 27 | 975 | 1063 |  |  | [GM p74](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1991-Chevrolet-Caprice.pdf) |
| Prizm 1993 | sedan | 2465 | 4395 | 1685 | 1355 | 885 | 1045 | 1460/1450 | 120 | 30.5 | 25.5 | 24 | 880 | 1010 |  |  | [GM p35](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/geo/1993-GEO-Prizm.pdf) |
| Cavalier 1995 | sedan | 2644 | 4580 | 1725 | 1393 | 982 | 953 | 1462/1442 | 140 | 28.5 | 27 | 29 | 916 | 1020 |  |  | [GM p85](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1995-Chevrolet-Cavalier.pdf) |
| Lumina 1995 | sedan | 2730 | 5104 | 1841 | 1403 | 1174 | 1200 | 1512/1500 | 165 | 30 | 26 | 27 | 937 | 1001 |  |  | [GM p47](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1995-Chevrolet-Lumina.pdf) |
| Malibu 1997 | sedan | 2719 | 4837 | 1763 | 1432 | 1006 | 1111 | 1499/1505 | 145 | 31 | 24.8 | 25.1 | 948 | 1063 |  |  | [GM p50](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1997-Chevrolet-Malibu.pdf) |
| Prizm 1998 | sedan |  | 4425 | 1695 | 1365 | 895 | 1070 | 1460/1450 | 120 | 31 | 27.5 | 24 | 880 | 990 |  |  | [GM p95](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/geo/1998-GEO-Prizm.pdf) |
| Metro 5-door 1990 | hatchback | 2365 | 3810 | 1575 | 1360 | 767 | 678 | 1365/1340 | 155 | 31 | 46 | 22 | 871 |  |  |  | [GM p26](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/geo/1990-GEO-Metro.pdf) |
| Metro 3-door 1990 | hatchback | 2265 | 3710 | 1575 | 1330 | 767 | 678 | 1365/1340 | 155 | 30 | 38.5 | 22.5 | 871 |  |  |  | [GM p26](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/geo/1990-GEO-Metro.pdf) |
| Beretta 1988 | coupe | 2627 | 4756 | 1733 | 1403 | 1067 | 1062 | 1413/1438 | 148 | 29 | 29.6 | 27 | 955 | 1057 | 379 | 647 | [GM p27](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1988-Chevrolet-Beretta.pdf) |
| Cavalier coupe 1988 | coupe | 2571 | 4433 | 1677 | 1322 | 981 | 881 | 1412/1402 |  | 31.5 | 39 | 21.5 | 940 |  | 464 |  | [GM p33](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1988-Chevrolet-Cavalier.pdf) |
| Camaro 1988 | coupe | 2566 | 4877 | 1850 | 1279 | 1178 | 1133 | 1525/1548 | 128 | 28 | 19 | 31.5 | 904 | 918 | 536 | 494 | [GM p90](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1988-Chevrolet-Camaro.pdf) |
| Lumina coupe 1990 | coupe | 2730 | 5039 | 1822 | 1353 | 1179 | 1130 | 1512/1472 | 149 | 27.8 | 24 | 27 | 934 | 988 |  |  | [GM p36](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1990-Chevrolet-Lumina.pdf) |
| Storm 2+2 1992 | coupe | 2450 | 4166 | 1694 | 1298 | 970 | 746 | 1430/1401 | 131 | 25.9 | 18 | 26.7 | 904 | 946 |  |  | [GM p39](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/geo/1992-GEO-Storm.pdf) |
| Camaro 1994 | coupe | 2566 | 4908 | 1883 | 1303 | 1150 | 1192 | 1542/1540 | 112 | 22 | 16.5 | 32 | 901 |  |  |  | [GM p58](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1994-Chevrolet-Camaro.pdf) |
| Cavalier coupe 1995 | coupe | 2644 | 4580 | 1744 | 1351 | 982 | 953 | 1462/1442 |  | 27 | 19 | 26.5 | 916 | 1020 |  |  | [GM p85](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1995-Chevrolet-Cavalier.pdf) |
| Monte Carlo 1995 | coupe | 2730 | 5099 | 1842 | 1368 | 1172 | 1197 | 1512/1500 | 165 | 27 | 21 | 28 |  |  |  |  | [GM p67](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1995-Chevrolet-Monte-Carlo.pdf) |
| Tracker 1990 | suv | 2200 | 3620 | 1630 | 1650 | 655 | 765 | 1395/1400 | 200 |  |  | 15.5 | 1061 |  |  |  | [GM p27](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/geo/1990-GEO-Tracker.pdf) |
| Venture 1997 | van | 2845 | 4747 | 1830 | 1712 | 936 | 966 | 1562/1608 | 139 | 33 | 62.2 | 18 | 1071 |  |  |  | [GM p75](https://www.gm.com/content/dam/company/no_search/heritage-archive-docs/vehicle-information-kits/chevrolet/1997-Chevrolet-Venture.pdf) |

### Windscreen angle, degrees from horizontal (crash-test laboratories)

- **sedan**: Ford Crown Victoria 2003 33.5 4476R002; Mazda6 2003 27 4488R001; Mercedes C230 2003 29 4491R001; Ford Taurus 2004 26.0 4776R002; Chrysler 300 2005 30.4 5130R001; Toyota Corolla 2005 26.6 5160R002; Pontiac G6 2005 23 5250R002; Toyota Avalon 2005 25.2 5370R002; Hyundai Sonata 2006 26.2 5453R002; Honda Civic 2006 22.6 5571R002; Toyota Camry 2007 24.6 5675R001; Nissan Sentra 2007 25.1 5876R001; Nissan Altima 2007 24.6 5895R001; Mercedes C300 2008 28.7 6218R001; Honda Accord 2008 29.6 6229R001; Ford Focus 2008 28.9 6243R001; Cadillac CTS 2008 22.7 6258R001; Audi A4 2009 22.5 6519R001; Acura TL 2009 25.6 6548R001; Lexus IS250 2014 26.1 8321R001.
- **hatchback**: Mazda3 2004 28 4864R001; Toyota Matrix 2005 31.7 5209R002; Honda Fit 2007 27.7 5664R001; Toyota Yaris 2007 25.0 5677R001; Nissan Versa 2007 25.6 5818R001.
- **coupe**: Hyundai Tiburon 2004 25 4865R001; Ford Mustang 2008 28.7 6184R001; Dodge Challenger 2009 26.3 6532R001.
- **suv**: Jeep Grand Cherokee 2005 33.0 5298R001; Honda CR-V 2007 28.1 5875R001; Jeep Wrangler 2007 61.3 5891R001; Toyota Highlander 2008 29.3 6193R001; Jeep Liberty 2008 43.5 6235R001; BMW X5 2008 31.6 6273R001; Subaru Forester 2009 34.4 6339R001.
- **pickup**: Nissan Frontier 2006 33 5613R001; Ford Ranger 2007 42.5 5758R001; Toyota Tundra 2007 34 5966R001; Dodge Dakota 2008 34.2 6234R001.
- **van**: Nissan Quest 2004 29.3 4731R001; Chrysler Town & Country 2005 28.2 4936R001; Toyota Sienna 2005 29.1 5269R002; Kia Sedona 2006 30.7 5596R001; Dodge Grand Caravan 2008 30.4 6172R001.

### Beltline and window top at the front seat, mm, and lean of the side, degrees (the same laboratories)

- **sedan**: Ford Crown Victoria 2003 903/1383, 30.7 4426R001; Toyota Corolla 2005 945/1390, 24.5 5157R002; Buick Lucerne 2006 977/1395, 32.9 5607R002; Volkswagen Passat 2006 940/1375, 27.7 5486R001; Hyundai Sonata 2006 887/1414 5454R002; Nissan Altima 2007 927/1421, 25.6 5898R001; Toyota Camry 2007 969/1380, 28.4 5674R001; Honda Civic 2007 855/1315 5854R001; Mazda Mazda6 2007 925/1329, 26.8 5858R002; Honda Accord 2008 944/1335, 19.0 6240R002; Mercedes C300 2008 905/1344, 27.8 6216R001; Ford Focus 2008 929/1398, 28.7 6245R001; Nissan Sentra 2008 920/1445 6232R001; Audi A4 2009 932/1350, 28.4 6520R001; Dodge Charger 2010 990/1378, 36.5 6817R001; Ford Taurus 2010 955/? 6798R001.
- **hatchback**: Toyota Matrix 2005 975/1346, 31.1 5162R002; Honda Fit 2007 910/1413, 20.7 5669R001; Toyota Yaris 2007 922/1397, 22.1 5679R001; Mazda Mazda3 2010 855/1382, 27.3 6651R001.
- **coupe**: Mitsubishi Eclipse 2003 850/1198 4436R001; Hyundai Tiburon 2004 865/1287 4868R001; Ford Focus Coupe 2008 925/1393, 28.6 6270R001; Toyota Scion Tc 2008 937/1318, 31.4 6211R002; Chevrolet Camaro 2010 960/1265, 28.3 6746R001.
- **suv**: Subaru Forester 2003 966/1463, 24.8 4422R001; Jeep Grand Cherokee 2006 1086/1574, 17.9 5839R001; Honda Cr-V 2007 999/1564 5883R001; Ford Escape 2008 1031/1613 5978R002; Toyota Highlander 2008 1119/1659, 21.1 6192R001; Jeep Liberty 2008 1135/1650 6266R001; Bmw X5 2008 1092/1643, 25.0 6272R001.
- **pickup**: Dodge Dakota 2006 1179/1649, 22.6 5497R001; Nissan Frontier 2006 1108/1680 5660R001; Toyota Tacoma 2006 1194/1657, 33.3 5605R002; Ford Ranger 2010 997/1548 6815R001; Toyota Tundra Double Cab 2011 1265/1856 7343R001.
- **van**: Chevrolet Astro 2003 1211/1817 4458R001; Toyota Sienna 2006 1082/1651, 26.2 5874R001; Dodge Grand Caravan 2008 1075/1637, 20.2 6175R001.

### Bonnet

From Table 2-2 of a [Western University thesis](https://uwo.scholaris.ca/server/api/core/bitstreams/df6a0228-b4d2-478f-8289-8cdd814302d5/content),
measured on finite-element models of real cars. The leading edge is near the front top edge of the bonnet.

| Kind | Car | Bonnet leading edge height | Bonnet length | Bonnet angle | Windscreen angle |
|---|---|---|---|---|---|
| hatchback | Toyota Yaris 2010 | 755 | 904 | 26.2 | 30.2 |
| sedan | Toyota Camry 2012 | 771 | 1150 | 26.2 | 30.7 |
| suv | Ford Explorer 2002 | 1071 | 1064 | 18.7 | 39.0 |
| pickup | Chevrolet Silverado 2014 | 1189 | 1300 | 15.4 | 34.9 |

### Pickup beds

Inside, mm: the length at the floor and the depth from the walls' upper edge. The same reading as **CE**; an empty cell was not found.

| Pickup | Bed length | Bed depth | Source |
|---|---|---|---|
| Chevrolet Silverado 1500 2009, short, standard and long bed | 1760, 2002, 2482 | 533 | [Cars.com](https://www.cars.com/articles/2009-chevrolet-silverado-1500-whats-new-1420685539039) |
| Toyota Tacoma 2009, Double and Access Cab | 1532, 1867 | 457 | [Cars.com](https://www.cars.com/articles/2009-toyota-tacoma-whats-new-1420685534637) |
| Toyota Hilux SR5 2005, crew | 1520 | 450 | [CE](https://www.carexpert.com.au/toyota/hilux/2005-sr5-3l-utility-4x4-diesel-manual-jjoa5gss20080101) |
| Ford F-150 2004, long bed | 2477 | 566 | [Edmunds](https://www.edmunds.com/ford/f-150/2004/supercab/st-100314133/features-specs), [ford-trucks](https://www.ford-trucks.com/specs/2004/2004_f150_7.html) |
| Ford Ranger 2004, extended | 1836 | 419 | [Edmunds](https://www.edmunds.com/ford/ranger/2004/supercab/st-100302993/features-specs), [ford-trucks](https://www.ford-trucks.com/?p=2442) |
| Nissan Frontier 2005, King Cab | 1862 |  | [Edmunds](https://www.edmunds.com/nissan/frontier/2005/king-cab/st-100506234/features-specs) |

The rows marked CE, CS or CG, the Express, the F-150s, the Transits and Transit Connects, the Crafter, the short Ducato, Berlingo, Kangoo and Caddy came after the medians
of *Ratios* and *Plain sizes*, which are without them; each kind's `MEASURED` has them.
