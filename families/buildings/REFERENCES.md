# Real New York buildings the family is held to

What real buildings measure, and where that was read. `measured.py` has the spans the seed sweeps
(`tests/pure_buildings.py`, `tests/pure_glass_towers.py`) hold every plan inside, and reads the same numbers
off a plan. A span is widened by adding here the building that has it.

Metres; **an empty cell was not found**. Nothing was read off a photograph. Kinds of number:

- **record**: the city's [tax-lot file](https://data.cityofnewyork.us/resource/64uk-42ks.json) (lot, building, floors, year)
  joined on the lot to its [building footprints](https://data.cityofnewyork.us/resource/5zhs-2jue.json) (roof height, from the air).
- **survey**: written on an architect's drawing of the existing building. **proposed**: on one of new work.
- **published**: quoted by an article or an owner. **rule**: a law or code. **derived**: arithmetic on the others.

The record's floor count often leaves out a rowhouse's basement, so its height / floor is not a storey height
for rowhouses (4.3 to 4.5 where surveyed storeys are 2.6 to 3.8).

## How the styles use them

- **Held by the sweep**: a fire escape's balcony, treads, rise and brackets, to the Tenement House Act of
  1901; a brownstone's storeys, and its stoop's risers, treads and landing; a glass tower's storeys.
- **Points, not ranges**: stoops, entrances, windows, shopfronts and cornices rest on one to four buildings each. A
  brownstone's windows get shorter going up because the one surveyed on two floors does (2.13, then 1.52).
- **What stands on a roof** is held to *Rooftops and side walls*: a tank's size and stand, a bulkhead's, a chimney's and a
  hatch's. Skylights, vent pipes and ducts were not found and are judged by eye. A tank comes over 6 floors, where street
  pressure ends, though a building of today needs none up to 12.
- **A stoop's landing** has 1.00 at the least, judged by eye (a person beside an open door); the one found has 2.43.

- **A tower's typical lot** (`typical_lot`, the size of one that is given none) is a building found, not a median: the
  record's towers are mostly the famous ones. Deco is the American Radiator Building, 24 x 30 and 23 floors, as narrow as
  10 E 40 St and 21 West St. Glass is 40 x 36 and 38 floors: a floor of 1440 m2, inside the 1208 to 1858 of the offices an
  architect's survey picked out, as many floors as the CBS and Seagram buildings and a front like CBS's. See *Towers*.

### Known differences

Kept as they are: the look is judged good, and most rest on one building.

| Part | Ours | Found |
|---|---|---|
| Stoop projection allowed | 3.6 | 3.94, one stoop |
| Parlour window height, brownstone | about 2.95 | 2.41 |
| Tenement window bay | 2.3 | 1.905 (4 windows on 7.62) |
| Tenement fewest bays | 3 | 4 on both fronts found |
| Tenement storey | 2.85 to 3.15 | 3.00 to 3.15, and at least 2.74 clear by law |
| Tenement ground storey | 3.1 | 3.33 with a shop |
| Typical tenement | 6.5 x 14, 4 floors | median lot front 7.62, depth 22.9, 5 floors |
| Typical loft | 6.5 x 14, 4 floors | median lot front 8.74, depth 29.3, 5 floors |
| Loft storey | 3.4 | 3.40 to 4.39; height per floor in the district, median 4.33 |
| Loft ground storey | 4.4 | 5.18 |
| Deco storey | 3.6 | 3.70 to 4.47, crown included |
| Deco first setback | 0.48 of the storeys | above the 5th storey (Empire State); by law from the street's width, not the height |
| Deco setback depth | 3, 6, 9 | 3.05 and 2.74 (American Radiator); 18.3 (Empire State) |
| Shop sign zone | 0.78 | 0.91 |
| Shop transom | 0.62 | 0.86 |

## Spread by style (record)

Columns: 5th percentile / median / 95th percentile.

| Style and place | n | Lot front | Lot depth | Building depth | Floors | Roof height | Height / floor |
|---|---|---|---|---|---|---|---|
| Rowhouse, Upper West Side historic district | 791 | 4.88 / 6.10 / 7.01 | 30.6 / 30.7 / 31.1 | 15.2 / 20.7 / 26.8 | 3 / 4 / 5 | 13.4 / 17.8 / 21.0 | 3.58 / 4.48 / 5.25 |
| Rowhouse, Park Slope | 1105 | 5.08 / 6.10 / 6.71 | 25.7 / 30.5 / 30.5 | 13.7 / 14.6 / 19.8 | 2 / 3 / 4 | 9.7 / 12.8 / 16.1 | 3.63 / 4.31 / 5.00 |
| Rowhouse, Stuyvesant Heights | 332 | 5.39 / 6.10 / 6.20 | 29.0 / 30.5 / 31.9 | 12.2 / 13.7 / 18.3 | 2 / 3 / 4 | 9.3 / 12.9 / 14.1 | 3.44 / 4.37 / 4.96 |
| Tenement, Lower East Side and East Village, 1860 to 1915 | 1195 | 6.58 / 7.62 / 14.93 | 18.3 / 28.6 / 32.3 | 14.6 / 22.9 / 29.3 | 5 / 5 / 6 | 14.9 / 17.7 / 21.7 | 3.01 / 3.41 / 3.81 |
| Loft with shops, SoHo Cast Iron, 1850 to 1915 | 416 | 6.12 / 8.74 / 29.89 | 19.4 / 30.5 / 61.0 | 16.2 / 29.3 / 61.0 | 3 / 5 / 9 | 11.5 / 23.6 / 38.2 | 3.33 / 4.33 / 5.25 |

Sources for every row: [data.cityofnewyork.us](https://data.cityofnewyork.us/resource/64uk-42ks.json) and [data.cityofnewyork.us](https://data.cityofnewyork.us/resource/5zhs-2jue.json) (loft heights: 342 of 416).

| Ratio (record) | least | 5th pct | median | 95th pct | greatest |
|---|---|---|---|---|---|
| roof height / front, rowhouse Upper West Side | 1.11 | 2.40 | 2.96 | 3.59 | 4.36 |
| roof height / front, rowhouse Park Slope | 1.19 | 1.60 | 2.17 | 2.61 | 3.51 |
| roof height / front, tenement | 0.59 | 1.32 | 2.26 | 2.88 | 5.13 |
| roof height / front, loft | 0.39 | 0.91 | 2.35 | 3.65 | 5.97 |
| building depth / front, rowhouse Upper West Side | 0.52 | 2.70 | 3.50 | 4.35 | 6.06 |
| building depth / front, rowhouse Park Slope | 1.39 | 2.14 | 2.50 | 3.09 | 6.25 |
| building depth / front, tenement | 0.15 | 1.52 | 2.77 | 3.84 | 8.46 |
| building depth / front, loft | 0.36 | 1.00 | 3.00 | 5.52 | 8.25 |
| building depth / lot depth, rowhouse UWS | 0.11 | 0.50 | 0.68 | 0.87 | 1.03 |
| building depth / lot depth, rowhouse Park Slope | 0.24 | 0.42 | 0.50 | 0.66 | 1.34 |
| building depth / lot depth, tenement | 0.28 | 0.53 | 0.84 | 1.00 | 4.17 |
| building depth / lot depth, loft | 0.36 | 0.84 | 0.99 | 1.00 | 1.58 |

The least and greatest hold record errors (a depth of 4 lots); use the 5th to 95th percentile. Source: the two city files above.

## Named examples (record)

### Brownstone and rowhouse

| Address | Year | Floors | Lot W x D | Building W x D | Roof height | Height / floor (derived) |
|---|---|---|---|---|---|---|
| 33 W 69 St | 1896 | 4 | 6.71 x 30.61 | 6.71 x 25.30 | 18.0 | 4.50 |
| 38 W 75 St | 1890 | 4 | 6.10 x 31.14 | 6.10 x 27.43 | 16.7 | 4.19 |
| 104 W 75 St | 1892 | 4 | 6.25 x 31.14 | 6.40 x 24.08 | 17.9 | 4.46 |
| 133 W 78 St | 1890 | 4 | 6.10 x 31.14 | 6.10 x 22.86 | 17.9 | 4.48 |
| 57 W 85 St | 1887 | 4 | 5.33 x 31.14 | 5.49 x 17.37 | 16.8 | 4.21 |
| 135 W 87 St | 1887 | 3 | 4.11 x 30.68 | 4.11 x 16.76 | 17.5 | 5.83 |
| 152 Sixth Ave, Brooklyn | 1875 | 3 | 6.40 x 30.48 | 6.40 x 15.24 | 14.3 | 4.77 |
| 581 7 St, Brooklyn | 1900 | 3 | 5.08 x 30.48 | 5.08 x 13.72 | 12.0 | 4.01 |
| 241 MacDonough St | 1872 | 3 | 6.10 x 30.48 | 6.10 x 12.19 | 12.8 | 4.28 |

Height / floor, least, median, greatest: 4.01, 4.46, 5.83.
Roof height / lot front: 2.10, 2.75, 4.25.

### Tenement

| Address | Year | Floors | Lot W x D | Building W x D | Roof height | Height / floor (derived) |
|---|---|---|---|---|---|---|
| 197 Madison St | 1901 | 6 | 7.62 x 25.78 | 7.62 x 24.08 | 20.7 | 3.44 |
| 13 Eldridge St | 1900 | 6 | 7.62 x 30.48 | 7.62 x 24.38 | 18.9 | 3.15 |
| 54 Ave C | 1900 | 5 | 7.33 x 19.61 | 7.33 x 19.58 | 16.6 | 3.31 |
| 201 E 4 St | 1900 | 5 | 7.62 x 29.31 | 7.62 x 16.76 | 15.9 | 3.18 |
| 116 Eldridge St | 1909 | 5 | 7.62 x 26.87 | 7.62 x 16.76 | 17.0 | 3.41 |
| 99 E 7 St | 1891 | 5 | 8.03 x 29.72 | 7.92 x 27.74 | 18.0 | 3.59 |
| 314 E 6 St | 1862 | 5 | 7.62 x 29.57 | 7.62 x 15.85 | 15.0 | 3.00 |
| 236 E 5 St | 1912 | 6 | 19.20 x 29.31 | 19.20 x 23.77 | 21.0 | 3.49 |

Height / floor, least, median, greatest: 3.00, 3.36, 3.59.
Roof height / lot front: 1.09, 2.24, 2.71.

### Loft with shops

| Address | Year | Floors | Lot W x D | Building W x D | Roof height | Height / floor (derived) |
|---|---|---|---|---|---|---|
| 27 Greene St | 1871 | 4 | 6.10 x 30.48 | 6.10 x 28.35 | 17.0 | 4.25 |
| 69 Greene St | 1877 | 5 | 11.43 x 30.48 | 11.58 x 30.48 | 23.6 | 4.72 |
| 99 Spring St | 1871 | 6 | 7.62 x 22.86 | 7.62 x 22.86 | 25.1 | 4.19 |
| 145 Spring St | 1910 | 8 | 7.62 x 22.86 | 7.62 x 22.86 | 29.8 | 3.73 |
| 125 Prince St | 1893 | 6 | 7.82 x 28.96 | 7.92 x 28.65 | 25.3 | 4.22 |
| 524 Broadway | 1903 | 11 | 15.60 x 60.97 | 15.24 x 60.35 | 43.7 | 3.97 |

Height / floor, least, median, greatest: 3.73, 4.21, 4.72.
Roof height / lot front: 2.06, 3.02, 3.91.

### Art-deco tower (height is the roof, crown included)

| Address | Year | Floors | Lot W x D | Building W x D | Roof height | Height / floor (derived) |
|---|---|---|---|---|---|---|
| 10 E 40 St | 1928 | 48 | 22.56 x 60.20 |  | 188.6 | 3.93 |
| 120 Wall St | 1929 | 33 | 31.66 x 61.83 |  | 131.4 | 3.98 |
| 21 West St | 1931 | 31 | 22.86 x 54.69 |  | 120.2 | 3.88 |
| 2 Park Ave | 1928 | 25 | 60.20 x 62.48 |  | 105.2 | 4.21 |
| 330 W 42 St | 1931 | 33 | 39.62 x 60.20 |  | 147.3 | 4.46 |
| 500 Fifth Ave | 1931 | 58 | 30.61 x 63.50 |  | 214.8 | 3.70 |
| 220 E 42 St |  | 37 | 60.20 x 108.20 |  |  |  |
| 1 Wall St |  | 52 | 110.44 x 40.42 |  |  |  |

Height / floor, least, median, greatest: 3.70, 3.95, 4.46.
Roof height / lot front: 1.75, 4.70, 8.36.

### Glass tower

| Address | Year | Floors | Lot W x D | Building W x D | Roof height | Height / floor (derived) |
|---|---|---|---|---|---|---|
| 140 Broadway | 1968 | 50 |  | 25.60 x 64.01 | 206.9 | 4.14 |
| 28 Liberty St | 1964 | 60 | 124.82 x 95.10 |  | 250.0 | 4.17 |
| 345 Park Ave | 1969 | 44 |  |  | 192.1 | 4.37 |
| 375 Park Ave | 1958 | 38 | 61.21 x 92.05 |  | 161.8 | 4.26 |
| 390 Park Ave | 1952 | 22 | 61.21 x 58.52 |  | 82.1 | 3.73 |
| 600 Third Ave | 1970 | 42 |  |  | 171.8 | 4.09 |
| 9 W 57 St | 1971 | 49 | 81.69 x 61.22 |  | 204.8 | 4.18 |

Height / floor, least, median, greatest: 3.73, 4.17, 4.37.
Roof height / lot front: 1.34, 2.26, 2.64.

## Storeys, floor to floor

| Building | Ground or basement | 1st above (parlour) | Upper, going up | Kind | Source |
|---|---|---|---|---|---|
| 73 Washington Place, rowhouse | basement 2.62; parlour floor 1.73 above the pavement | 3.84 | 3.38, 2.95, 3.20 | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20260915/73-Washington-Place.pdf) (p9) |
| 891 St Marks Ave, rowhouse | cellar to first floor 2.69 |  |  | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20241029/891-St-Marks-Avenue.pdf) |
| 65 Spring St, five storeys, shop below, tenement front | 3.33 | 3.15 | 3.00, 3.00, 3.15 | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20220913/65-Spring-Street.pdf) |
| 80 White St, cast-iron loft, six storeys | 5.18; floor 0.69 above grade | 4.39 | 4.17, 3.71, 3.40, 3.81 | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20180626/80-White-Street.pdf) |
| 110 Greene St, loft, 13 floors |  |  | about 3.7 to 4.3 slab to slab | published (owner) | [slgreen.com](https://slgreen.com/wp-content/uploads/2020/09/110Greene-_building_specs.pdf) |
| Tenement rooms, 1901 law |  |  | at least 2.74 clear | rule | [law](https://distantreader.org/stacks/trust/uc2/uc2_ark+=13960=t5p84hm8s.txt) |
| Lever House |  |  | 3.76 | published | [Wikipedia](https://en.wikipedia.org/wiki/Lever_House) |
| Bank of America Tower |  |  | 4.42 slab to slab, 2.90 ceiling | published | [Wikipedia](https://en.wikipedia.org/wiki/Bank_of_America_Tower_%28Manhattan%29) |
| One Vanderbilt |  |  | 4.42 to 7.32 | published | [Wikipedia](https://en.wikipedia.org/wiki/One_Vanderbilt) |
| Seagram, lobby | 7.32 |  |  | published | [Wikipedia](https://en.wikipedia.org/wiki/Seagram_Building) |
| 28 Liberty, lobby | 9.14 |  |  | published | [Wikipedia](https://en.wikipedia.org/wiki/28_Liberty_Street) |
| 1271 Sixth Ave, lobby | 4.88 |  |  | published | [Wikipedia](https://en.wikipedia.org/wiki/1271_Avenue_of_the_Americas) |

| Ratio (derived) | least | median | greatest | n |
|---|---|---|---|---|
| parlour / mean upper storey, 73 Washington Place |  | 1.21 |  | 1 |
| ground / mean upper, shop buildings (65 Spring, 80 White) | 1.08 |  | 1.33 | 2 |
| least upper storey / tallest upper storey (73 Wash., 65 Spring, 80 White) | 0.77 | 0.87 | 0.95 | 3 |

## Windows

| Where | Width | Height | Sill above floor | Spacing, centre to centre | Kind | Source |
|---|---|---|---|---|---|---|
| 54 Morton St, parlour floor, 3 bays | 1.04 | 2.41 |  |  | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20181120/54%20Morton-street.pdf) |
| 1062 Clay Ave, 2nd floor | 0.97 | 2.13 | 0.76 |  | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20181030/1062-Clay-Avenue.pdf) |
| 1062 Clay Ave, 3rd floor | 0.76 | 1.52 | 0.61 |  | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20181030/1062-Clay-Avenue.pdf) |
| 1062 Clay Ave, dormer | 0.76 | 0.91 | 1.22 |  | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20181030/1062-Clay-Avenue.pdf) |
| 891 St Marks Ave, bay window sides | 1.19 |  |  |  | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20241029/891-St-Marks-Avenue.pdf) |
| 65 Spring St, 4 windows on 7.62 |  |  |  | 1.905 (derived) | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20220913/65-Spring-Street.pdf) |
| 97 Orchard St, 4 windows on 7.6 lot |  |  |  | about 1.9 (derived) | published | [npgallery.nps.gov](https://npgallery.nps.gov/NRHP/GetAsset/NHLS/92000556_text) |
| Tenement law: glass area at least 1.11 m2, top at least 2.29 above the floor; stair-hall window at least 0.91 x 1.52 |  |  |  |  | rule | [law](https://distantreader.org/stacks/trust/uc2/uc2_ark+=13960=t5p84hm8s.txt) |
| 110 Greene St, loft | 1.07, 1.83, 2.44, 2.74 | 1.83 to 2.44 |  |  | published (owner) | [slgreen.com](https://slgreen.com/wp-content/uploads/2020/09/110Greene-_building_specs.pdf) |
| Daily News, deco | 1.45 |  |  | 2.74 | published | [Wikipedia](https://en.wikipedia.org/wiki/Daily_News_Building) |

Height / width: least 1.20 (dormer), median 2.10, greatest 2.32 (n = 4). Muntin 22 mm and brick mould 41 mm wide (54 Morton St, same source).
Window head (sill + height), 1062 Clay Ave: 2.90 on the 2nd floor, 2.13 on the 3rd.

## Stoop and entrance

| What | Value | Kind | Source |
|---|---|---|---|
| Rise from pavement to parlour floor | 1.73 | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20260915/73-Washington-Place.pdf) |
| Flight of a box stoop: 7 risers, total rise | 1.40 | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20241029/891-St-Marks-Avenue.pdf) (sheets 7, 8) |
| Risers | 0.178 to 0.229, median 0.197 | survey | same |
| Treads | 0.235 to 0.318, median 0.254 | survey | same |
| Clear width of the flight, between walls 0.20 thick | 1.54 | survey | same |
| End piers of the walls | 0.36 | survey | same |
| Landing depth at the door | 2.43 | survey | same |
| Whole projection, house wall to stoop front | 3.94 | survey | same |
| Stoop wall above the parlour floor | 0.56 | survey | same |
| Entrance opening, pair of leaves | 1.32 wide | survey | same |
| Basement door | 0.82 wide | survey | same |
| Areaway stair: width, risers, treads | 1.02, 0.19 to 0.20, 0.29 | survey | same |
| Entrance hall, tenement | at least 1.07 wide | rule | [law](https://distantreader.org/stacks/trust/uc2/uc2_ark+=13960=t5p84hm8s.txt) |
| Steps past the street line, new work | at most 0.46 | rule | [up.codes](https://up.codes/viewer/new_york_city/nyc-building-code-2008/chapter/32/encroachments-into-the-public-right-of-way) |

Ratios (891 St Marks Ave, one stoop): tread / riser 1.29 by medians; clear width / house front (5.59) 0.28; projection / rise 2.81; landing / projection 0.62.

## Fire escape (Tenement House Act 1901; all rules, no built example measured)

| What | Value |
|---|---|
| Balcony width out from the wall | at least 0.91 |
| Balcony past each window it serves | at least 0.23 |
| Balcony floor below the sill | at most 0.30 |
| Stair angle | at most 60 degrees |
| Tread, rise | at least 0.152, at most 0.229 |
| Stair width | at least 0.51 |
| Opening for the stair | at least 0.53 x 0.91 |
| Landing | at least 0.61 square |
| Floor slats | at least 38 x 10 mm, at most 32 mm apart; battens at most 0.91 apart |
| Railing height | at least 0.84; top rail 44 x 13 mm; bars at least 13 mm, at most 152 mm on centres |
| Brackets | at most 1.22 apart, reaching 2/3 of the balcony's width |
| Drop ladder | needed when the lowest balcony is over 4.27 above the ground |
| Projection past the building line | at most 1.22 (1901); later code at most 1.37, at least 3.05 up |

Sources: [law](https://distantreader.org/stacks/trust/uc2/uc2_ark+=13960=t5p84hm8s.txt) ; later code [nyc-laws.readthedocs.io](https://nyc-laws.readthedocs.io/en/latest/nycadmincode/t27/c01/sch04/art09/)

## Shopfront

| What | Value | Kind | Source |
|---|---|---|---|
| Opening under the sign band | 3.35 high | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20220913/65-Spring-Street.pdf) |
| Sign band | 0.91 high | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20220913/65-Spring-Street.pdf) |
| Bulkhead (kickplate) | 0.46, and 0.64 with curb at the low end | proposed | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20220913/65-Spring-Street.pdf) |
| Bulkhead | 0.46 to 0.76 with curb; 0.30 to 0.61 in another district | rule | [city](https://www.nyc.gov/assets/lpc/downloads/pdf/LPCPermitGuidebook_Chapter3_Storefronts.pdf) |
| Top of door, transom bar | 2.77 above the floor | proposed | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20220913/65-Spring-Street.pdf) |
| Transom | 0.86 high | proposed | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20220913/65-Spring-Street.pdf) |
| Bays | 1.70 / 3.61 / 1.70 with 0.15 iron columns | proposed | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20220913/65-Spring-Street.pdf) |
| Shop door | 0.91 wide | proposed | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20220913/65-Spring-Street.pdf) |
| Infill set back from the piers | 0.10 | rule | [city](https://www.nyc.gov/assets/lpc/downloads/pdf/Rules/Rules_of_the_NYC_Landmarks_Preservation_Commission.pdf) |
| Awning: lowest frame, skirt | at least 2.44 up, skirt at most 0.25 | rule | same |
| Awning out over the pavement | at most 2.44 | rule | [up.codes](https://up.codes/viewer/new_york_city/nyc-building-code-2008/chapter/32/encroachments-into-the-public-right-of-way) |
| Flat sign | at most 0.05 out, letters 0.05 more | rule | the Landmarks rules above |

Ratios (65 Spring St): sign band / opening 0.27; bulkhead / opening 0.14; transom / opening 0.26.

## Cornice, parapet, coping

| What | Value | Kind | Source |
|---|---|---|---|
| Cornice zone, 65 Spring St | 1.56 high (roof low point to cornice top) on a front 17.45 high | derived from survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20220913/65-Spring-Street.pdf) |
| Cornice above the roof, 80 White St | 1.09 on a front 26.44 high | derived from survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20180626/80-White-Street.pdf) |
| Parapet, houses | at least 0.61 high, 0.20 thick | rule 1899 | [law](https://distantreader.org/stacks/trust/uc2/uc2_ark+=13960=t94748d7h.txt) |
| Parapet, stores and factories | at least 0.91 high, 0.30 thick | rule 1899 | [law](https://distantreader.org/stacks/trust/uc2/uc2_ark+=13960=t94748d7h.txt) |
| Parapet, 54 Morton St | 0.64, rail to 1.07 | proposed | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20181120/54%20Morton-street.pdf) |
| Coping | 76 mm thick, 38 mm overhang each side | proposed | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20181120/54%20Morton-street.pdf) |
| Bulkhead coping, 300 West End Ave | 102 mm thick | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20210928/300-West-End-Avenue.pdf) |
| Cornice projection | at most 5% of the street's width | rule 1916, text cut short in the copy read | [biotech.law.lsu.edu](https://biotech.law.lsu.edu/cphl/history/laws/1916NYCode_clean.pdf) |
| Decoration on the wall | at most 0.10 out below 3.05 up, 0.25 above | rule, later | [nyc-laws.readthedocs.io](https://nyc-laws.readthedocs.io/en/latest/nycadmincode/t27/c01/sch04/art09/) |

Cornice / front height: 0.089 (65 Spring) and 0.041 (80 White, roof line up only).

## Towers

**1916 setback rule** ([biotech.law.lsu.edu](https://biotech.law.lsu.edu/cphl/history/laws/1916NYCode_clean.pdf) the street wall rises to 1, 1 1/4, 1 1/2, 2 or 2 1/2 times the street's width by district; above it, for each 1 back the wall may rise 2, 2 1/2, 3, 4 or 5. Streets count as 15.2 to 30.5 wide. A tower on at most 25% of the lot may rise without limit if its setback plus half the street is at least 22.9. Dormers may take 60% of the front, less 1% per 0.30 above the limit. So on a 30.5 street in a 2x district the first setback is at 61 and the wall then climbs 4 up for 1 back.

Sizes of towers, **published**, read in search extracts because the pages could not be opened:

| Tower | Width x depth | Floors | Source |
|---|---|---|---|
| CBS Building, glass and granite | building 41 x 49 | 38 | [Wikipedia](https://en.wikipedia.org/wiki/CBS_Building) |
| 62 New York offices of the survey's most typical decades, 1960s to 1990s | a floor of 1208 to 1858 m2 | | [woodsbagot.com](https://www.woodsbagot.com/journal/ad-apt-into-the-deep/) |
| American Radiator, deco | lot 23 x 30 | 23 | [Wikipedia](https://en.wikipedia.org/wiki/American_Radiator_Building) |
| Fuller Building, deco | lot 22.7 x 46 | 40 | [Wikipedia](https://en.wikipedia.org/wiki/Fuller_Building) |

| Tower | What | Value | Source |
|---|---|---|---|
| Empire State | base of 5 storeys, then set back 18.3; more at 21, 25, 30, 72, 81, 85 | published | [Wikipedia](https://en.wikipedia.org/wiki/Empire_State_Building) |
| American Radiator | set back 3.05 at the 12th, 2.74 at the 17th | published | [Wikipedia](https://en.wikipedia.org/wiki/American_Radiator_Building) |
| Daily News | window 1.45, one every 2.74; pier between 1.30 (derived) | published | [Wikipedia](https://en.wikipedia.org/wiki/Daily_News_Building) |
| 500 Fifth | narrowest offices 2.74 wide; at most 9.1 from a window | published | [city](https://s-media.nyc.gov/agencies/lpc/lp/2427.pdf) |
| Rockefeller, main tower | window to core 8.38 | published | [city](https://s-media.nyc.gov/agencies/lpc/lp/1446.pdf) |
| Seagram | columns 8.46 apart, five windows to a bay: module 1.69 (derived); mullion I-beam 114 x 152 mm | published | [Wikipedia](https://en.wikipedia.org/wiki/Seagram_Building) |
| Lever House | glass 2.18 high from a sill at 0.76; opaque band 1.57 (derived) of a 3.76 storey; mullions 25 mm proud | published | [Wikipedia](https://en.wikipedia.org/wiki/Lever_House) |
| 270 Park (1960) | mullions 1.52 apart; columns 6.1 x 12.2 | published | [Wikipedia](https://en.wikipedia.org/wiki/270_Park_Avenue_%281960%E2%80%932021%29) |
| 28 Liberty | glass 1.52 wide, 2.44 high; columns about 8.8 apart | published | [Wikipedia](https://en.wikipedia.org/wiki/28_Liberty_Street) |
| MetLife | panels 1.83 x 4.17 round windows 1.22 x 2.44; mullions about 0.33 proud; mechanical floor 4.88 high | published | [Wikipedia](https://en.wikipedia.org/wiki/MetLife_Building) |
| Bank of America | module 1.52; columns 6.1 apart | published | [Wikipedia](https://en.wikipedia.org/wiki/Bank_of_America_Tower_%28Manhattan%29) |
| New York Times; Hearst | panels 1.52 x 4.11 | published | [Wikipedia](https://en.wikipedia.org/wiki/The_New_York_Times_Building) ; [Wikipedia](https://en.wikipedia.org/wiki/Hearst_Tower_%28Manhattan%29) |
| 500 Park | glass 2.74 high, 3.96 wide | published | [Wikipedia](https://en.wikipedia.org/wiki/500_Park_Avenue) |
| 1271 Sixth Ave | glass 1.32 wide, 1.42 high; columns 8.53 apart | published | [Wikipedia](https://en.wikipedia.org/wiki/1271_Avenue_of_the_Americas) |

| Ratio (derived) | least | median | greatest | n |
|---|---|---|---|---|
| glass module width | 1.52 | 1.52 | 1.83 | 6 (Seagram, 270 Park, 28 Liberty, MetLife, B of A, NY Times) |
| opaque band / storey (Lever, 0.42; MetLife, 1.73 of 4.17, 0.41) | 0.41 |  | 0.42 | 2 |
| window / bay, deco (Daily News) |  | 0.53 |  | 1 |

## Rooftops and side walls

| What | Value | Kind | Source |
|---|---|---|---|
| Wooden tank, houses | 3.0 to 3.7 across and as high, about 38 m3; conical plywood roof | published | [jlconline.com](https://www.jlconline.com/how-to/watering-manhattan_o/) |
| Largest tank | 7.3 across, 6.1 high, 190 m3 | published | same |
| Tank staves, 300 West End Ave (13 storeys) | 3.05 high | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20210928/300-West-End-Avenue.pdf) |
| Tank bottom above the roof, same | 7.87 | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20210928/300-West-End-Avenue.pdf) |
| Storeys that need a tank | over six; mains pressure reaches about the 6th | published | [vitalcitynyc.org](https://www.vitalcitynyc.org/nyc-wooden-water-tanks-architecture-history.md) |
| Today | 12 storeys or fewer need no tank | published | [cooperatornews.com](https://cooperatornews.com/article/up-on-the-roof) |
| Stair bulkhead, 73 Washington Place | 2.44 high | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20260915/73-Washington-Place.pdf) |
| Stair bulkhead, 300 West End Ave | 2.82 high, 3.49 wide | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20210928/300-West-End-Avenue.pdf) |
| Stair bulkhead, 54 Morton St | 3.05 high, 4.95 long | proposed | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20181120/54%20Morton-street.pdf) |
| Bulkhead free of the height limit, tenements | at most 2.44 high and 10% of the roof | rule 1901 | [law](https://distantreader.org/stacks/trust/uc2/uc2_ark+=13960=t5p84hm8s.txt) |
| Lift bulkheads, 300 West End Ave | 2.51 x 3.05 x 3.96 high; 2.34 wide, 7.39 high; 2.54 x 3.25 x 8.94 high | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20210928/300-West-End-Avenue.pdf) |
| Roof hatch (scuttle) | at least 0.61 x 0.91 | rule | [law](https://distantreader.org/stacks/trust/uc2/uc2_ark+=13960=t94748d7h.txt) |
| Chimney above a flat roof | at least 0.91 | rule 1899 | [law](https://distantreader.org/stacks/trust/uc2/uc2_ark+=13960=t94748d7h.txt) |
| Chimney, 54 Morton St | 1.12 wide, 3.96 above the roof | proposed | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20181120/54%20Morton-street.pdf) |
| Chimney above the bulkhead, 73 Washington Place | 0.71 | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20260915/73-Washington-Place.pdf) |
| Walls of light and vent shafts above the roof | at least 0.91 | rule 1899 | [law](https://distantreader.org/stacks/trust/uc2/uc2_ark+=13960=t94748d7h.txt) |
| Packaged rooftop AC, 5 ton | 1.89 x 1.18 x 0.85 high | maker | [d36aiwq7h8e0h3.cloudfront.net](https://d36aiwq7h8e0h3.cloudfront.net/userfiles/inriver/documents/hp/1-/80/5t%20r454b%20208-1ph.pdf) |
| Through-wall AC opening | 0.81 wide, 0.46 high, 0.66 deep | survey | [drawing](https://www.nyc.gov/assets/lpc/downloads/pdf/presentation-materials/20210928/300-West-End-Avenue.pdf) |

## Not found

- Cornice projection of a real building; lintel height as a drawn number; sill heights beyond one house.
- Fire-escape balcony length, or any built fire escape measured.
- Pier and window widths of deco towers beyond the Daily News; spandrel heights of deco towers.
- Roof tank stand beyond one building, and tank diameter on a drawing.
- Skylight, vent-pipe and duct sizes; cooling towers.
- Entrance door heights, and stoop dimensions beyond one house.
- The measured drawings of the Historic American Buildings Survey, the best source for all of this: the Library of Congress site refused requests.
