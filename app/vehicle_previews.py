"""Choose verified photos or clearly labelled, paint-matched illustrations."""

from dataclasses import dataclass
import re

from .register_import import normalise_make
from .repository import vehicle_field_correction


@dataclass(frozen=True)
class ReferencePhoto:
    filename: str
    photographed_colour: str
    author: str
    source_url: str
    license_name: str
    license_url: str


_REFERENCES = {
    "G12": ReferencePhoto(
        "bmw-g12.png", "black", "Ki hoon",
        "https://commons.wikimedia.org/wiki/File:BMW_7_Series(G12)_LWB_Front-side.png",
        "CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/",
    ),
    "G30": ReferencePhoto(
        "bmw-g30.jpg", "silver", "Herranderssvensson",
        "https://commons.wikimedia.org/wiki/File:BMW_G30_fr.jpg",
        "CC BY-SA 3.0", "https://creativecommons.org/licenses/by-sa/3.0/",
    ),
}


@dataclass(frozen=True)
class Preview:
    reference: ReferencePhoto | None
    paint: str | None
    recorded_colour: str
    illustration: str


_SWATCHES = {
    "#292c32": ("black", "charcoal", "اسود", "سوداء"),
    "#e1e4e9": ("white", "off white", "pearl white", "ابيض", "بيضاء"),
    "#74808c": ("grey", "gray", "metallic grey", "metallic gray", "رمادي", "رصاصي"),
    "#555c66": ("dark grey", "dark gray", "رمادي غامق"),
    "#a8aeb8": ("light grey", "light gray", "رمادي فاتح"),
    "#b7c1cc": ("silver", "فضي", "فضية"),
    "#315da4": ("blue", "ازرق", "زرقاء"),
    "#7eb5de": ("sky blue", "skyblue", "light blue", "navy light", "سماوي", "ازرق فاتح"),
    "#203b68": ("dark blue", "navy", "كحلي", "ازرق غامق"),
    "#398164": ("green", "اخضر", "خضراء"),
    "#2b5445": ("dark green", "اخضر غامق"),
    "#7ba466": ("light green", "اخضر فاتح"),
    "#788359": ("olive", "زيتي"),
    "#b73c43": ("red", "احمر", "حمراء"),
    "#772d47": ("dark red", "maroon", "burgundy", "wine", "عنابي", "خمري"),
    "#85604a": ("brown", "بني", "بنية"),
    "#c5ac8e": ("beige", "champagne", "sand", "tan", "بيج", "رملي"),
    "#e3d6bd": ("ivory", "cream", "عاجي", "كريمي"),
    "#c9a650": ("gold", "golden", "ذهبي", "ذهبية"),
    "#bb895a": ("bronze", "copper", "برونزي", "نحاسي"),
    "#dc943f": ("orange", "برتقالي"),
    "#ddbd4a": ("yellow", "اصفر", "صفراء"),
    "#8859a1": ("purple", "بنفسجي"),
    "#d27eaa": ("pink", "وردي", "زهر"),
    "#36a6a5": ("turquoise", "تركواز", "فيروزي"),
}
_PAINT = {label: value for value, labels in _SWATCHES.items() for label in labels}
_ARABIC_ALEF = str.maketrans("أإآ", "ااا")


def _paint(colour: str) -> str | None:
    text = colour.casefold().translate(_ARABIC_ALEF).replace("-", " ")
    name = " ".join(text.split())
    return _PAINT.get(name) or _PAINT.get(name.removeprefix("metallic ").removesuffix(" metallic"))



_MODEL_FAMILIES = {
    "BMW": (
        (r"\b(?:F01|F02|E65|E66|[7][3456]0(?:LI|I|D|LD)?)\b", "bmw-7"),
        (r"\b(?:F10|F11|[5][2345]0(?:I|D|E)?)\b", "bmw-5"),
        (r"\b(?:F30|F31|F34|[3][123345]0(?:I|D|E)?)\b", "bmw-3"),
        (r"\b(?:F32|F33|F36|[4][234]0(?:I|D)?)\b", "bmw-4"),
        *((rf"\bX{series}(?![0-9])", f"bmw-x{series}") for series in (1, 3, 5, 6, 7)),
    ),
    "Mercedes-Benz": (
        (r"\b(?:W21[23]|E[ -]?(?:CLASS|[2-6]\d{2}))", "mercedes-e"),
        (r"\b(?:W22[123]|S[ -]?(?:CLASS|[3-6]\d{2}))", "mercedes-s"),
    ),
    "Audi": ((r"\bA[ -]?8(?:L)?\b", "audi-a8"),),
}


def _illustration(make: str, model: str) -> str:
    for pattern, image in _MODEL_FAMILIES.get(make, ()):
        if re.search(pattern, model.upper()):
            return image
    return "generic"


def describe(vehicle) -> Preview:
    make = normalise_make(vehicle["make"] or "")
    model = (vehicle["model"] or "").strip()
    colour = (vehicle["colour"] or "").strip()
    correction = vehicle_field_correction(model, colour)
    if correction:
        _, model, colour = correction

    # A trade name such as 740Li covers several generations. A verified
    # reference is only shown when the record identifies its body code.
    code = re.search(r"\b(G12|G30)\b", model.upper()) if make == "BMW" else None
    reference = _REFERENCES[code.group(1)] if code else None
    return Preview(reference, _paint(colour), colour, _illustration(make, model))
