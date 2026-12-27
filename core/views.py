"""The named preview views, one list for every tool. Plain Python, no Blender.

A view in DIRECTIONS is the direction from the asset to the camera (the asset's front
faces -Y): the whole asset is fitted in the picture, and it works in a contact sheet.
The other two stand the camera at a place of their own (core/preview.py):

    eye-level  where a person would stand, 1.7 m up; a tall building runs out of the top
    close-up   a part of the asset, by its front, filling the picture
"""
DIRECTIONS: dict[str, tuple[float, float, float]] = {
    "front": (0.7, -1.0, 0.4),      # front three-quarter
    "side": (1.0, 0.0, 0.12),       # the asset's left side
    "rear": (0.8, 1.0, 0.45),       # rear three-quarter
    "above": (0.25, -0.35, 1.0),
    "below": (0.6, -1.0, -0.6),     # its underside, with no ground drawn
}
EYE_LEVEL, CLOSE_UP = "eye-level", "close-up"
VIEWS: tuple[str, ...] = (*DIRECTIONS, EYE_LEVEL, CLOSE_UP)
DEFAULT_VIEW = "front"
ENGINES: tuple[str, ...] = ("eevee", "cycles")    # what draws a preview, the default first
