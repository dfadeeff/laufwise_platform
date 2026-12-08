"""Audit 06 #10: the installation Terminplan — a draft that writes nothing, a release that only goes through
for the plan the admin saw, and the continuous run. Each object goes through the same single-object action
(installation.vorschlag_senden), so every rule of a single proposal holds for the plan too."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app.db.models import Buchung, Klaerfall, Kontakt, Leiter, Postausgang
from app.vorgang import terminplan_installation as tpi
from app.vorgang.basis import Abgelehnt
from tests.test_installation import ERSTER, frei, trupp  # noqa: F401
from tests.test_vorgang import MONTAG, anyio_backend, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio


async def _zahl(s, modell, *bed):
    return (await s.execute(select(func.count()).select_from(modell).where(*bed))).scalar_one()


async def test_entwurf_schreibt_nichts_und_freigabe_folgt_ihm(s, welt, trupp):
    w, pid = welt["werte"], welt["projekt"].id
    a, b, c = [await frei(s, welt, f"Birkenweg {i}", we=4, leitungsweg="schacht") for i in (1, 2, 3)]
    ohne = await frei(s, welt, "Birkenweg 9", we=4, leitungsweg="schacht")
    await s.execute(Kontakt.__table__.update().where(Kontakt.objekt_id == ohne.id).values(email=None))
    vorher = (await _zahl(s, Buchung), await _zahl(s, Postausgang))
    a, b, c, ohne = a.id, b.id, c.id, ohne.id  # the dry run's rollback expires the objects

    e = await tpi.entwurf(s, pid, w, MONTAG)
    assert (await _zahl(s, Buchung), await _zahl(s, Postausgang)) == vorher  # a draft writes nothing
    assert [z.objekt_id for z in e.plan] == [a, b, c] and e.anrufliste == [ohne]
    assert [z.slot.beginnt.astimezone(MONTAG.tzinfo).date() for z in e.plan] == [ERSTER, ERSTER, ERSTER + timedelta(days=1)]

    with pytest.raises(Abgelehnt) as x:
        await tpi.freigeben(s, pid, w, MONTAG, "Chef", plan_hash="anders")
    assert x.value.code == "veraltet"
    r = await tpi.freigeben(s, pid, w, MONTAG, "Chef", plan_hash=e.plan_hash)
    assert (r.angelegt, r.mails, r.anrufliste) == (3, 3, 1)
    ls = (await s.execute(select(Leiter).where(Leiter.art == "installation", Leiter.objekt_id.in_([a, b, c])))).scalars().all()
    assert {l.lauf for l in ls} == {r.lauf}  # „Terminplan stoppen“ reaches them
    assert await _zahl(s, Klaerfall, Klaerfall.objekt_id == ohne, Klaerfall.grund == "kein_mailkontakt", Klaerfall.offen.is_(True)) == 1
    nochmal = await tpi.entwurf(s, pid, w, MONTAG)
    assert not nochmal.plan and nochmal.uebersprungen["leiter_laeuft_bereits"] == 3


async def test_ohne_freien_trupp_keine_mail(s, welt, trupp):
    w = {**welt["werte"], "installation_tag": {**welt["werte"]["installation_tag"], "horizont_tage": 1}}
    await frei(s, welt, "Eschenweg 1", we=4, leitungsweg="schacht")
    e = await tpi.entwurf(s, welt["projekt"].id, w, MONTAG)
    assert not e.plan and e.uebersprungen["kein_freier_trupp"] == 1  # no mass mail without a date


async def test_dauerlauf_einmal_je_werktag(s, welt, trupp, monkeypatch):
    from sqlalchemy.ext.asyncio import async_sessionmaker
    sm = async_sessionmaker(bind=s.bind, expire_on_commit=False, join_transaction_mode="create_savepoint")
    pid = str(welt["projekt"].id)
    for i in (1, 2, 3):
        await frei(s, welt, f"Kiefernweg {i}", we=4, leitungsweg="schacht")
    await s.commit()  # savepoint scope; the outer test transaction still rolls back
    w = {**welt["werte"], "terminplan_nachschub_installation": {pid: {"max_je_tag": 2, "horizont_tage": 60, "freigegeben_von": "Chef"}}}
    neun = MONTAG.replace(hour=9)
    assert (await tpi.dauerlauf_tick(sm, w, neun)) == {pid: 2}
    w2 = {**w, "terminplan_nachschub_installation": {pid: {**w["terminplan_nachschub_installation"][pid], "letzter_lauf": neun.date().isoformat()}}}
    assert (await tpi.dauerlauf_tick(sm, w2, neun)) == {}


async def test_api_mit_art(s, welt, trupp):
    from httpx import ASGITransport, AsyncClient

    from app.db.session import get_session
    from app.main import app

    async def sitzung():
        yield s
    app.dependency_overrides[get_session] = sitzung
    try:
        for i in (1, 2):
            await frei(s, welt, f"Lärchenweg {i}", we=4, leitungsweg="schacht")
        pid = str(welt["projekt"].id)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
            e = (await c.post("/api/v1/terminplan/entwurf", json={"projekt_id": pid, "art": "installation", "max_objekte": 500})).json()
            assert e["geplant"] >= 2 and all(z["erkunder"] for z in e["plan"]), e
            r = await c.post("/api/v1/terminplan/freigeben", json={"projekt_id": pid, "art": "installation", "max_objekte": 500,
                                                                    "plan_hash": e["plan_hash"]}, headers={"X-TLI": "1"})
            assert r.status_code == 200 and r.json()["angelegt"] == e["geplant"], r.text
            d = await c.put("/api/v1/terminplan/dauerlauf", json={"projekt_id": pid, "an": True, "art": "installation", "max_je_tag": 5}, headers={"X-TLI": "1"})
            assert pid in d.json() and pid in (await c.get("/api/v1/terminplan/dauerlauf?art=installation")).json()
            assert pid not in (await c.get("/api/v1/terminplan/dauerlauf")).json()
    finally:
        app.dependency_overrides.clear()
