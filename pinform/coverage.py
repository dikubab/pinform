"""Account for the whole brief, so a requirement is never dropped in silence.

Three outcomes: a number or feature the generator cannot honour stops the build,
a value the model invented stops the build, and any other unfamiliar word is
returned so the interface can show it.
"""

import re

KEY = r"(?:key(?:ed|ing|ways?|less|s|slots?)?|notch(?:es|ed)?|polari[sz](?:ation|ing|ed|er))"
MENTION = re.compile(rf"\b(?:un|non-?)?{KEY}\b", re.I)
_FILL = r"(?:\s+(?!and\b|but\b|with\b|or\b)[\w-]+){0,4}?\s+"
_DROP = r"omit(?:ting)?|skip|remov(?:e|ing)|exclud(?:e|ing)|drop|delete|leav(?:e|ing) (?:out|off)"
_NEGATED = [
    r"\b(?:un-?keyed|non[- ]?keyed|keyless|unnotched|unpolari[sz]ed|key[- ]free)\b",
    rf"\bleav(?:e|ing)\s+(?:[\w-]+\s+){{0,3}}?{KEY}(?:\s+{KEY})*\s+(?:out|off)\b",
    rf"\b{KEY}\s*[:=]\s*(?:no|none|false|off)\b",
    rf"\b{KEY}\s+(?:(?:is|are|be|should be|must be|to be)\s+)?(?:not\s+(?:required|needed|wanted|necessary|included)|omitted|removed|excluded|absent|dropped|skipped|left (?:out|off)|unnecessary)\b",
    rf"\b(?:no|not|without|never|lacks?|lacking|minus|free of|{_DROP}){_FILL}{KEY}\b(?:\s+{KEY}\b)*",
]


def plain(text):
    s = text.lower().replace("×", "x").replace("–", "-").replace("’", "'")
    return re.sub(r"n't\b", " not", s)


# “Single” and “double” only count rows here when the brief says rows.
ROW_COUNT = re.compile(
    r"\b(?:\d+|single|dual|double)[ -]*(?:rows?|lines?)\b|\b\d+\s*(?:x|by)\s*\d+\b"
)


def numerals(text):
    """Write number words as digits: “thirty-four” becomes 34."""
    s = re.sub(
        rf"\b({'|'.join(_TENS)})(?:[ -]({'|'.join(_WORDS[1:10])}))?\b",
        lambda m: str(_TENS[m[1]] + (_WORDS.index(m[2]) if m[2] else 0)),
        text,
    )
    return re.sub(
        rf"\b({'|'.join(_WORDS)})\b", lambda m: str(_WORDS.index(m[1])), s
    )


def metric(text):
    """Convert inches to mm, and read “a 2.54 mm header” as a 2.54 mm pitch."""
    s = re.sub(
        r"(?<![\d./])(\d*\.?\d+)[ -]*(?:inch(?:es)?\b|[\"″])",
        lambda m: f"{float(m[1]) * 25.4:.5f}".rstrip("0").rstrip(".") + " mm",
        text,
        flags=re.I,
    )
    # Only for the pitches this family has. “A 12 mm part” stays unexplained.
    return re.sub(
        r"(?<![\d.])((?:1\.27|2(?:\.0+)?|2\.54)[ -]*mm)[ -]+(?=(?:shrouded |box(?:ed)? |pin )?(?:headers?|connectors?|parts?|series|strips?)\b)",
        r"\1 pitch ",
        s,
        flags=re.I,
    )


def keying(text):
    """True, False or None for keyed, unkeyed or unmentioned. Returns "ask" if unclear."""
    s = re.sub(r"\bkey (?=requirement|dimension|parameter|spec|point|feature)", "", plain(text))
    if not MENTION.search(s):
        return None
    if re.search(rf"\b(?:not|never|without)\s+(?:\w+\s+)?(?:{_DROP}|forget)\b[^.;,]*{KEY}", s):
        return "ask"
    if re.search(rf"\b{KEY}\b[^.;,]*\boptional\b|\boptional(?:ly)?\s+(?:\w+\s+)?{KEY}\b", s):
        return "ask"
    rest, hits = s, 0
    for pattern in _NEGATED:
        rest, n = re.subn(pattern, " ", rest)
        hits += n
    positive = bool(MENTION.search(rest))
    if hits and positive:
        return "ask"
    return not hits


# Features that change the part but have no parameter here.
UNSUPPORTED = {
    "housing size": r"tall(?:er)?|heights?|depth|widths?|low[- ]profile|high[- ]profile",
    "mounting or locking features": r"ears?|flanges?|latch(?:es|ing)?|locks?|locking|ejectors?|pegs?|boss(?:es)?|standoffs?|screws?|brackets?|strain relief|board ?locks?|mounting (?:holes?|tabs?|posts?)",
    "electrical rating": r"amps?|amperes?|volts?|voltage|rated|ratings?|impedance|ohms?|current rating",
    "material or plating": r"gold|tin|tinned|plated|plating|nickel|brass|phosphor|nylon|lcp|pbt|materials?",
    "colour": r"colou?r(?:s|ed)?|red|blue|white|green|yellow|beige|gr[ae]y",
    "environment or compliance": r"temperatures?|waterproof|sealed|flame|flammability|ul ?94|ip\d\d|rohs|halogen",
    "tolerance": r"toleranc(?:e|es|ed)|±",
    "pin style": r"round pins?|press[- ]?fit|staggered|stacking|pass[- ]?through|gull[- ]?wing",
}
_WORDS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = dict(twenty=20, thirty=30, forty=40)
# Words that carry no extra requirement, or that the extractors already use.
KNOWN = set(
    """a an the and or of in on at to for with by from as is are be it its this that these those each per all both one i we you
    my our your us me need needs want wants would like please can could should must will make build create design generate place
    arrange use using set give add include including have has having do does not fit draw model part product new simple basic
    standard compact small ordinary typical nominal version type style kind unit header headers connector connectors shrouded
    shroud housing box boxed male vertical straight upright through hole holes tht pcb board boards printed circuit pin pins
    contact contacts terminal terminals position positions way ways pole poles connection connections electrical post posts
    circuits row rows line lines column columns grid array single dual double parallel across along between over split evenly
    equally equal distributed distribute carrying containing holding total number count pitch spacing spaced space apart center
    centers centre centres centered centred middle wall walls thickness thick tail tails solder soldering length lengths long
    extend extends drill drilled diameter finished size sized dimension dimensions mm millimeter millimeters millimetre
    millimetres mil mils inch inches dozen half square cad step file solid key keyed keyway keyways unkeyed keyless notch polarization
    polarizing polarisation slot no without leave out off omit remove skip front side which where them they also just so then
    than into up only same exactly about there here be been being""".split()
)


def _numbers(text):
    s = plain(metric(text))
    s = re.sub(r"\b[23]-?d\b|\bap ?2\d\d\b", " ", s)
    s = re.sub(r"\bpin[- ]?(?:1|one)\b(?=\s*(?:mark|index|indicat|triangle))", " ", s)
    s = re.sub(r"\bhalf(?: a|-)? ?dozen\b", "6", s)
    s = re.sub(r"\btwo dozen\b", "24", s)
    s = re.sub(r"\b(?:a |one )?dozen\b", "12", s)
    unit = "|".join(_WORDS[1:10])
    s = re.sub(
        rf"\b({'|'.join(_TENS)})(?:[- ]({unit}))?\b",
        lambda m: str(_TENS[m[1]] + (_WORDS.index(m[2]) if m[2] else 0)),
        s,
    )
    # “one” is usually an article (“I need one”), so it is not treated as a count.
    s = re.sub(
        rf"\b({'|'.join(_WORDS[2:])})\b", lambda m: str(_WORDS.index(m[1])), s
    )
    s = re.sub(
        r"(\d+(?:\.\d+)?)\s*mils?\b", lambda m: f"{float(m[1]) * 0.0254:.5f} mm", s
    )
    found = []
    for m in re.finditer(r"(?<![\d.])(\d*\.?\d+)\s*-?(mm\b|millimet)?", s):
        found.append((float(m[1]), bool(m[2]), m.end(), m.start()))
    # “100 mil (2.54 mm)” states one value twice.
    kept = []
    for item in found:
        if (
            kept
            and item[1]
            and kept[-1][1]
            and abs(item[0] - kept[-1][0]) < 1e-4
            and re.fullmatch(r"\s*[(/=]\s*", s[kept[-1][2] : item[3]])
        ):
            continue
        kept.append(item)
    return [(value, is_mm) for value, is_mm, *_ in kept]


# A dimension counts only if the brief names it. Otherwise a model can file
# “4 mm mating length” under the tail and build a plausible, wrong part.
NAMED = {
    "pitch": r"pitch|spac(?:ed|ing)|apart|cent(?:er|re)s|between",
    "wall": r"walls?",
    "tail": r"tails?|solder|leads?|legs?",
    "hole": r"holes?|drill(?:ed|s)?",
}


def _same(a, b):
    return abs(a - b) < 1e-4


def unsupported(text):
    """Named features with no parameter, unless the brief asks for their absence."""
    s, found = plain(text), []
    for label, pattern in UNSUPPORTED.items():
        for m in re.finditer(rf"(?<!\w)(?:{pattern})(?!\w)", s):
            before = re.split(r"[.,;:]|\bbut\b|\bwith\b", s[: m.start()])[-1]
            if re.search(r"\b(?:no|without|omit)\b(?:\s+\S+){0,4}\s*$", before):
                continue
            found.append(f"{label} (“{m[0]}”)")
            break
    return found


def account(text, fields, pins, rows):
    """Return (problems, unused words). Any problem must stop the build."""
    problems = unsupported(text)
    dims = [
        v for k in ("pitch", "wall", "tail", "hole") if (v := fields.get(k)) is not None
    ]
    counts = [pins, rows, pins / rows if rows else pins]
    numbers = _numbers(text)
    spare = list(dims)
    for value, is_mm in numbers:
        match = next((d for d in spare if _same(d, value)), None)
        if is_mm:
            if match is None:
                problems.append(f"{value:g} mm")
            else:
                spare.remove(match)
        elif not any(_same(value, v) for v in counts + dims):
            problems.append(f"{value:g}")
    for value in dims:
        if not any(_same(value, n) for n, _ in numbers):
            problems.append(f"{value:g} mm (proposed, but not in the brief)")
    for name, pattern in NAMED.items():
        if fields.get(name) is not None and not re.search(
            rf"\b(?:{pattern})\b", plain(metric(text))
        ):
            problems.append(f"{fields[name]:g} mm (the brief does not call this a {name})")
    unused = []
    for word in re.findall(r"[^\W\d_]{3,}", plain(text)):
        if word not in KNOWN and word not in _WORDS and word not in _TENS:
            if word not in unused and not MENTION.fullmatch(word):
                unused.append(word)
    return list(dict.fromkeys(problems)), unused
