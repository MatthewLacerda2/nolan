"""The kinds of car, a module each: its numbers and options as a `Kind`, and the recipe that makes a
car of them out of the tools in shape.py and dress.py. No other module asks which kind a car is.
To add one, copy the module nearest to it and list it here."""
from . import coupe, hatchback, pickup, sedan, suv, van

KINDS = {"sedan": sedan.KIND, "hatchback": hatchback.KIND, "coupe": coupe.KIND, "suv": suv.KIND,
         "pickup": pickup.KIND, "van": van.KIND}
DEFAULT = "sedan"
