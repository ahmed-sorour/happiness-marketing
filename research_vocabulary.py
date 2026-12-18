"""Versioned wire keys. Display labels are outside all revision digests."""
import unicodedata

from director import require

REVISION = 1
LABELS = {
    "dialect": {
        "none": ("No specific dialect", "دون لهجة محددة"),
        "msa": ("Modern Standard Arabic", "العربية الفصحى المعاصرة"),
        "gulf": ("Gulf Arabic", "اللهجة الخليجية"),
        "egyptian": ("Egyptian Arabic", "اللهجة المصرية"),
        "levantine": ("Levantine Arabic", "اللهجة الشامية"),
        "other": ("Other dialect", "لهجة أخرى"),
    },
    "intended_use": {
        "pre_proposal": ("Pre-proposal research", "بحث قبل إعداد المقترح"),
        "discovery": ("Discovery", "بحث استكشافي"),
        "proposal_support": ("Proposal support", "دعم المقترح"),
        "other": ("Other intended use", "غرض آخر"),
    },
}
LIMITS = {"dialect": 64, "intended_use": 240}


def languages(field, key):
    return ["ar"] if field == "dialect" and key not in ("none","other") else []


def catalog():
    return dict(revision=REVISION, custom_limits=LIMITS.copy(), options={
        field: [dict(key=key, labels=dict(en=en, ar=ar), primary_languages=languages(field,key))
                for key,(en,ar) in options.items()] for field,options in LABELS.items()
    })


def selection(document, language, *, legacy):
    values: dict[str, int | str] = {"vocabulary_revision": REVISION}
    for field, options in LABELS.items():
        raw = document[field]
        key = raw.casefold() if legacy else raw
        require(isinstance(key,str),400,"invalid_"+field)
        custom = field+"_custom"
        if legacy and key not in options.keys()-{"other"}:
            key = "other"
            text = raw
        else:
            text = document.get(custom)
        require(key in options and (not languages(field,key) or language in languages(field,key)),
                400,"invalid_"+field)
        values[field] = key
        if key == "other":
            require(isinstance(text,str),400,"invalid_"+custom)
            text = unicodedata.normalize("NFC",text.strip())
            require(0 < len(text) <= LIMITS[field] and
                    all(unicodedata.category(c) not in ("Cc","Cs","Cf") for c in text),
                    400,"invalid_"+custom)
            values[custom] = text
        else:
            require(custom not in document,400,"invalid_"+custom)
    return values
