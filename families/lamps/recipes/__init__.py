"""How each base is made: a function of (variants, sizes, streams, far) that gives the lamp's parts and its lights. `far` asks for a
lamp whose arm moves to be made with it stretched out, which is how the rules try whether it tips."""
from .column import column
from .desk import desk
from .hanging import hanging
from .reach import reach
from .wall import wall

RECIPES = {"column": column, "reach": reach, "desk": desk, "hanging": hanging, "wall": wall}
