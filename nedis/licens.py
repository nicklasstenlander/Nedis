"""Tolkar licensuppgifter från yt-dlp. Resultatet är bara information till användaren.

Allt som inte uttryckligen är Creative Commons eller public domain räknas
som upphovsrättsskyddat ("ej fri"), även när licensuppgift saknas.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Licensbeslut:
    fri: bool  # sant om eget, Creative Commons eller public domain
    typ: str  # "cc", "public_domain", "eget" eller "ej_fri"
    namn: str  # läsbart namn, t.ex. "CC BY-SA"
    ratt_text: str  # licenstexten som källan angav
    villkor: list[str] = field(default_factory=list)


# Kortkoder som Vimeo m.fl. använder, t.ex. "by-sa" eller "cc-by-nc-nd".
_KORTKOD = re.compile(r"^(?:cc[-_ ]?)?by(?P<rest>(?:[-_ ](?:nc|sa|nd))*)(?:[-_ ]?\d\.\d)?$")

_PUBLIC_DOMAIN_MONSTER = (
    "public domain",
    "publicdomain",
    "public-domain",
    "cc0",
    "cc-zero",
    "zero/1.0",
    "/mark/1.0",
)


def _cc_delar(text: str) -> set[str]:
    """Plockar ut NC/SA/ND ur en CC-licens oavsett skrivsätt."""
    t = text.lower()
    delar: set[str] = set()
    # URL-form: creativecommons.org/licenses/by-nc-sa/4.0
    m = re.search(r"creativecommons\.org/licenses/([a-z-]+)", t)
    if m:
        delar.update(p for p in m.group(1).split("-") if p in {"nc", "sa", "nd"})
        return delar
    # Kortkod
    m = _KORTKOD.match(t.strip())
    if m:
        delar.update(re.findall(r"nc|sa|nd", m.group("rest")))
        return delar
    # Fritext: "Creative Commons Attribution-NonCommercial-ShareAlike"
    if "noncommercial" in t or "non-commercial" in t or re.search(r"\bnc\b", t):
        delar.add("nc")
    if "sharealike" in t or "share-alike" in t or "share alike" in t or re.search(r"\bsa\b", t):
        delar.add("sa")
    if "noderiv" in t or "no deriv" in t or "no-deriv" in t or re.search(r"\bnd\b", t):
        delar.add("nd")
    return delar


def _ar_cc(text: str) -> bool:
    t = text.lower().strip()
    return (
        "creative commons" in t
        or "creativecommons.org/licenses/" in t
        or bool(_KORTKOD.match(t))
    )


def bedom_licens(licens: str | None) -> Licensbeslut:
    """Avgör om en licenstext från yt-dlp tillåter nedladdning."""
    if not licens or not str(licens).strip():
        return Licensbeslut(
            False, "ej_fri", "Ingen licens angiven", "",
            ["Källan anger ingen licens, så materialet räknas som upphovsrättsskyddat."],
        )

    text = str(licens).strip()
    lag = text.lower()

    if any(m in lag for m in _PUBLIC_DOMAIN_MONSTER):
        namn = "CC0" if ("cc0" in lag or "zero" in lag) else "Public domain"
        return Licensbeslut(True, "public_domain", namn, text, [
            "Inga upphovsrättsliga villkor, men ange gärna källan.",
        ])

    if _ar_cc(text):
        delar = _cc_delar(text)
        ordning = [d for d in ("nc", "sa", "nd") if d in delar]
        namn = "CC BY" + ("-" + "-".join(d.upper() for d in ordning) if ordning else "")
        villkor = ["Du måste ange upphovsperson och licens när du använder materialet (BY)."]
        if "nc" in delar:
            villkor.append("Får inte användas kommersiellt (NC).")
        if "sa" in delar:
            villkor.append("Bearbetningar måste delas under samma licens (SA).")
        if "nd" in delar:
            villkor.append("Får inte bearbetas, bara spridas oförändrat (ND).")
        return Licensbeslut(True, "cc", namn, text, villkor)

    return Licensbeslut(
        False, "ej_fri", "Ej fri licens", text,
        [f"Licensen \"{text}\" är inte Creative Commons eller public domain."],
    )
