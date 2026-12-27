"""What a vase for cut flowers is, as plain data: a kind of pot (`pots.py`), with its own forms and materials.

A vase is sold by its **height**, so that leads: its widest is a share of it, and its mouth, its foot and its
wall are shares of the widest. No soil hides its inside, which goes down to its base. The proportions are
those of real vases (REFERENCES.md).
"""
from .pots import WAVES, Grip, PotForm, PotMaterial

GLAZED = ("plain", "square", "collar", "rolled", "lip")

VASE_MATERIALS: dict[str, PotMaterial] = {
    "ceramic": PotMaterial(
        "Glazed ceramic", (0.0030, 0.018), GLAZED, ("none", "bands", "grooves", *WAVES), 0.42,
        schemes={"solid": 7, "dipped": 2.5, "rim": 0.7},
        palette={"#f1eee6": 5, "#26415f": 4, "#2f5d57": 4, "#1f2123": 3, "#7d9a86": 4, "#c98d7b": 2.5, "#6d2f2a": 2,
                 "#c79a3f": 2, "#3d6f8e": 3, "#d8b9a8": 2, "#8f9bb0": 1.5},
        inside=("#efe9dc", "#cdbfa8", "#8a5f49"), dips=("#c4a386", "#b7825f", "#d9cbb4"), base=(0.005, 0.009)),
    "stoneware": PotMaterial(
        "Stoneware, matt or bare", (0.0035, 0.022), GLAZED, ("none", "bands", "grooves", *WAVES), 0.38,
        schemes={"solid": 6, "dipped": 3, "rim": 0.6},
        palette={"#cfc4b0": 5, "#a8957c": 4, "#4a4643": 4, "#8c5f45": 3, "#dcd6c9": 4, "#7a7a70": 3, "#5d6a5e": 2, "#b98a68": 2},
        inside=("#6d5a4a", "#b3a58f"), dips=("#efeae0", "#2f3436", "#6d8790", "#9b6b4e"), base=(0.006, 0.011)),
    "porcelain": PotMaterial(
        "Porcelain", (0.0024, 0.012), GLAZED, ("none", "bands", "grooves", *WAVES), 0.45,
        schemes={"solid": 9, "rim": 1},
        palette={"#f5f4f0": 8, "#b9cdbf": 4, "#1f3f86": 3, "#7c1f22": 2.5, "#e9e3cf": 2, "#9fb9c9": 2, "#dfc65a": 1},
        inside=("#f5f4f0",), dips=("#b8964c", "#1f3f86", "#5c3a2a"), base=(0.004, 0.008)),
    # as a cup's: opaque, so darker than clear glass is said to be, and read by what it reflects
    "glass": PotMaterial(
        "Glass, clear and tinted (opaque surface by convention)", (0.0030, 0.012), ("plain", "square", "lip"), ("none", *WAVES), 0.42,
        schemes={"solid": 1},
        palette={"#8fa3a6": 9, "#7b9094": 5, "#a4b5b4": 3, "#5f8069": 2.5, "#42618f": 2, "#9c6a35": 2.5, "#565d61": 2, "#96606c": 1.5},
        inside=(), base=(0.011, 0.024), handle=0.9),
    "metal": PotMaterial(
        "Metal: brass, copper, pewter, blackened steel", (0.0014, 0.0025), ("rolled", "lip"), ("none", "bands", "grooves"), 0.42,
        schemes={"solid": 1},
        palette={"#b8964c": 5, "#a9adb0": 4, "#b5754f": 3, "#4a4745": 3, "#8b9093": 2},
        inside=(), base=(0.0025, 0.0035), handle=0.75),
}

VASES: dict[str, PotForm] = {
    "bottle": PotForm(
        "Bottle: a body under a long narrow neck",
        height=(0.16, 0.40), aspect=(1.45, 2.50), mouth=(0.17, 0.32), opening=(0.020, 0.080),
        shapes=("flask", "flask", "mallet", "pear", "pear", "gourd"), under=("flat", "ring", "ring"), rims=("lip", "rolled", "plain", "plain", "collar"),
        features={"none": 5, "bands": 1, "grooves": 1.5, "ribs": 1.5},
        materials={"ceramic": 0.32, "porcelain": 0.26, "stoneware": 0.18, "glass": 0.16, "metal": 0.08}, table=VASE_MATERIALS,
        spans={"height / widest": (1.25, 2.75), "mouth / widest": (0.10, 0.45), "foot / widest": (0.38, 1.0)}),
    "cylinder": PotForm(
        "Cylinder: straight-sided, round, square or with flat faces",
        height=(0.12, 0.36), aspect=(1.13, 3.0), mouth=(0.90, 0.90), opening=(0.055, 0.200),
        shapes=("straight", "straight", "leaning", "keg"), under=("flat", "flat", "flat", "plinth", "ring"), rims=("plain", "square", "square", "lip", "rolled"),
        footprints=("round", "round", "round", "square", "square", "hexagon", "octagon"),
        features={"none": 4, "ribs": 2, "flutes": 2, "grooves": 1.5, "bands": 0.8},
        materials={"glass": 0.46, "ceramic": 0.24, "stoneware": 0.18, "metal": 0.06, "porcelain": 0.06}, table=VASE_MATERIALS,
        spans={"height / widest": (0.98, 3.3), "mouth / widest": (0.66, 0.97), "foot / widest": (0.60, 1.02)}),
    "trumpet": PotForm(
        "Trumpet: narrow low down, and opening to a wide mouth",
        height=(0.16, 0.40), aspect=(1.54, 2.70), mouth=(0.92, 0.92), opening=(0.060, 0.200),
        shapes=("flare", "lily", "gu"), under=("flat", "flat", "ring"), rims=("plain", "plain", "square", "lip", "rolled"),
        features={"none": 5, "ribs": 2, "flutes": 1.5, "bands": 1, "grooves": 1},
        materials={"glass": 0.50, "ceramic": 0.22, "porcelain": 0.10, "stoneware": 0.08, "metal": 0.10}, table=VASE_MATERIALS,
        spans={"height / widest": (1.30, 3.3), "mouth / widest": (0.70, 1.0), "foot / widest": (0.44, 1.05)}),
    "bellied": PotForm(
        "Bellied: a full body under a short neck",
        height=(0.12, 0.36), aspect=(1.05, 1.85), mouth=(0.30, 0.60), opening=(0.035, 0.150),
        shapes=("meiping", "ovoid", "orb", "baluster"), under=("flat", "ring", "ring"), rims=("rolled", "plain", "lip", "collar"),
        footprints=("round", "round", "round", "round", "round", "octagon", "square"),
        features={"none": 5, "bands": 1, "grooves": 1.5, "ribs": 1.5, "flutes": 1},
        materials={"ceramic": 0.32, "stoneware": 0.24, "porcelain": 0.22, "glass": 0.16, "metal": 0.06}, table=VASE_MATERIALS,
        spans={"height / widest": (0.90, 2.1), "mouth / widest": (0.20, 0.82), "foot / widest": (0.40, 0.80)}),
    "jug": PotForm(
        "Jug: a wide neck, and a handle from it to the belly",
        height=(0.16, 0.32), aspect=(1.25, 1.75), mouth=(0.52, 0.70), opening=(0.050, 0.130),
        shapes=("pitcher", "pitcher", "churn", "ewer"), under=("flat", "flat", "ring"), rims=("plain", "rolled", "lip"),
        features={"none": 1},
        materials={"ceramic": 0.42, "stoneware": 0.30, "porcelain": 0.10, "metal": 0.10, "glass": 0.08}, table=VASE_MATERIALS,
        handles=("ear", "ear", "ear", "d", "loop"),
        grip=Grip(half=(0.0052, 0.0068), past=(0.030, 0.045), span=(0.20, 0.45), room=900e-6, under=0.13, low=(0.34, 0.46)),
        spans={"height / widest": (1.10, 2.0), "mouth / widest": (0.38, 0.85), "foot / widest": (0.45, 0.96)}),
    "bud": PotForm(
        "Bud vase: small, its mouth for a stem or two",
        height=(0.10, 0.20), aspect=(1.0, 2.2), mouth=(0.18, 0.30), opening=(0.012, 0.030),
        shapes=("cone", "drop", "pebble", "column"), under=("flat", "flat", "ring"), rims=("plain", "plain", "rolled", "lip"),
        features={"none": 5, "grooves": 1.5, "ribs": 1.5, "bands": 1},
        materials={"ceramic": 0.36, "stoneware": 0.24, "glass": 0.24, "porcelain": 0.10, "metal": 0.06}, table=VASE_MATERIALS,
        spans={"height / widest": (0.85, 2.5), "mouth / widest": (0.10, 0.45), "foot / widest": (0.45, 1.05)}),
    "footed": PotForm(
        "Footed: a cup or a bell on a turned pedestal",
        height=(0.15, 0.36), aspect=(1.05, 1.62), mouth=(0.80, 0.92), opening=(0.065, 0.220),
        shapes=("chalice", "campana", "krater", "thistle"), under=("pedestal",), pedestal=(0.47, 0.54), rims=("plain", "lip", "rolled"),
        features={"none": 5, "ribs": 1.5, "flutes": 1.5, "bands": 1},
        materials={"glass": 0.32, "ceramic": 0.30, "metal": 0.20, "porcelain": 0.18}, table=VASE_MATERIALS,
        spans={"height / widest": (0.86, 1.95), "mouth / widest": (0.60, 0.97), "foot / widest": (0.42, 0.64)}),
}
