"""Load the Cockpit archive into an EMPTY tli database.

    python -m scripts.import_cockpit_archive ~/Documents/TLI_Cockpit_Export_2026-12-07

Refuses to run once the database holds work done in this system (any protokoll row with
quelle='tli'): the archive must never overwrite real state. Before that, it replaces the earlier
archive import, so it can be re-run while the system is being built.

After loading it recomputes every object's lage with our own rules and prints how far that agrees with
Cockpit's — differences are listed by code so each one is explained, not silently absorbed.
"""

from __future__ import annotations

import asyncio
import sys
from collections import Counter
from datetime import datetime
from itertools import islice
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, insert, select

from app.archiv.cockpit import Archiv, markiere_konflikte, problem_klaerfaelle
from app.db.models import (
    Abwesenheit, Anruf, Buchung, Buchungslink, Eingang, Einsatzfenster, Einstellungen, Erkundung, Feiertag, Klaerfall, Kontakt, Leiter,
    Objekt, Postausgang, PostausgangObjekt, Projekt, Protokoll, Ressource, Tageslink, Vorlage,
)
from app.db.session import get_sessionmaker
from app.domain.einstellungen import mit_standard
from app.vorgang.zustand import aktualisiere_lage


def _bloecke(rows, n=2000):
    it = iter(rows)
    while block := list(islice(it, n)):
        yield block


async def main(wurzel: Path) -> None:
    archiv = Archiv(wurzel)
    einstellungen = archiv.einstellungen()
    jetzt = datetime.now(ZoneInfo(einstellungen["zeitzone"]))
    async with get_sessionmaker()() as s, s.begin():
        live = await s.scalar(select(func.count()).select_from(Protokoll).where(Protokoll.quelle == "tli"))
        if live:
            raise SystemExit(f"Abbruch: die Datenbank enthält {live} eigene Protokolleinträge — kein Archiv-Import mehr.")
        for model in (Protokoll, Tageslink, Buchungslink, Leiter, PostausgangObjekt, Postausgang, Anruf, Klaerfall, Eingang, Erkundung, Buchung,
                      Einsatzfenster, Abwesenheit, Kontakt, Objekt, Ressource, Projekt, Vorlage, Feiertag, Einstellungen):
            await s.execute(delete(model))

        objekte, kontakte = archiv.objekte_und_kontakte()
        cockpit_lage = {o["id"]: o["lage"] for o in objekte}
        ids = {o["id"] for o in objekte}
        abwesenheiten = archiv.abwesenheiten()
        feiertage = archiv.feiertage()
        buchungen = markiere_konflikte(archiv.erkundungs_buchungen())
        postausgang, postausgang_links = archiv.postausgang()
        eingang = archiv.eingang(ids)
        abstand = einstellungen["terminart"]["erkundung"]["stufen_abstand_tage"]
        schritte = [
            (Einstellungen, [{"id": 1, "werte": einstellungen, "version": 1}]),
            (Feiertag, feiertage), (Vorlage, archiv.vorlagen()),
            (Projekt, archiv.projekte()), (Objekt, objekte), (Kontakt, kontakte),
            (Ressource, archiv.ressourcen()), (Abwesenheit, abwesenheiten), (Einsatzfenster, archiv.einsatzfenster()),
            (Buchung, buchungen), (Erkundung, archiv.erkundungen()),
            (Postausgang, postausgang), (PostausgangObjekt, postausgang_links),
            (Leiter, archiv.leitern(objekte, postausgang, postausgang_links, abstand)),
            (Eingang, eingang),
            (Klaerfall, archiv.klaerfaelle(ids, {m["id"] for m in eingang}) + [
                {"version": 1, "zurueck_bis": None, "nachricht_id": None, **k} for k in problem_klaerfaelle(
                buchungen, abwesenheiten, {f["datum"] for f in feiertage}, jetzt)]),
            (Protokoll, archiv.protokoll(ids)),
        ]
        for model, rows in schritte:
            n = 0
            for block in _bloecke(rows):
                await s.execute(insert(model), block)
                n += len(block)
            print(f"{model.__tablename__:<14} {n:>6}")

        werte = mit_standard(einstellungen)
        await aktualisiere_lage(s, None, jetzt, werte["erstkontakt_ab_we"])
        unsere = dict((await s.execute(select(Objekt.id, Objekt.lage))).all())
        gleich = sum(1 for i, l in cockpit_lage.items() if unsere[i] == l)
        print(f"\nLage wie in Cockpit: {gleich} von {len(cockpit_lage)}")
        for (alt, neu), n in Counter((cockpit_lage[i], unsere[i]) for i in cockpit_lage if unsere[i] != cockpit_lage[i]).most_common():
            print(f"  {n:>5}  {alt} → {neu}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    asyncio.run(main(Path(sys.argv[1]).expanduser()))
