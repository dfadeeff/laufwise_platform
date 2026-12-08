"""What the network operator's list says already happened on site (audit 06 #2, spec 04 „Laut Liste“).

Pure: from the extra columns of one row (as imported, original header names) to "surveyed per list" and a
lock. Column logic agreed with TLI in Cockpit: NE3b columns are the street side and are ignored;
NE4_Begehung = ja ⇒ surveyed; NE4_Abnahme = ja ⇒ done, no invitation; „gebaut“ for all units ⇒ installed;
Build Out NO_BUILD ⇒ no build. Colours are not read here: the colour files are not in hand yet.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# normalised header -> "yes/no" column (only "ja" counts) or "filled" column (any real value counts)
ERKUNDET_JA = {"ne4begehung"}
ERKUNDET_GEFUELLT = {"ne4sitevisit", "akausgefuehrt", "akabgerechnet", "datumauskundung", "installationsdatum", "installkw"}
BEARBEITET_JA = {"ne4abnahme"}
BEARBEITET_GEFUELLT = {"ne4inspection", "baustellenenddatum"}
AUSBAU = {"buildoutdecision", "buildout"}
LEER = {"", "nein", "no", "n", "0", "-", "--", "x"}


def _norm(x: str) -> str:
    t = x.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return re.sub(r"[^a-z0-9]", "", t)


@dataclass
class Listenstand:
    erkundet: list[str] = field(default_factory=list)  # "Spalte: Wert" that say surveyed
    sperre: str | None = None                          # bereits_bearbeitet | kein_ausbau
    gruende: list[str] = field(default_factory=list)

    @property
    def grund(self) -> str:
        return " · ".join(self.gruende)

    @property
    def leer(self) -> bool:
        return not self.erkundet and self.sperre is None


def auswerten(extern: dict[str, str], we: int) -> Listenstand:
    st = Listenstand()
    bearbeitet: list[str] = []
    for spalte, wert in extern.items():
        k, v = _norm(spalte), (wert or "").strip()
        satz = f"{spalte}: {v}"
        ja, gefuellt = v.lower() == "ja", v.lower() not in LEER
        if (k in ERKUNDET_JA and ja) or (k in ERKUNDET_GEFUELLT and gefuellt):
            st.erkundet.append(satz)
        elif (k in BEARBEITET_JA and ja) or (k in BEARBEITET_GEFUELLT and gefuellt):
            bearbeitet.append(satz)
        elif k == "gebaut":
            try:
                n = int(float(v.replace(",", ".")))
            except ValueError:
                continue
            if n >= max(we, 1):
                bearbeitet.append(satz)
            elif n > 0:
                st.erkundet.append(satz)
        elif k in AUSBAU and v.upper().replace(" ", "_") == "NO_BUILD":
            st.sperre, st.gruende = "kein_ausbau", [satz]
    if st.sperre is None and bearbeitet:
        st.sperre, st.gruende = "bereits_bearbeitet", bearbeitet
    return st
