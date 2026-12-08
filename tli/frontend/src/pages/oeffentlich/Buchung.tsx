import { FaserNetz } from "../../components/FaserNetz";
import { FaserLinie } from "../../components/Faser";
import { useEffect, useMemo, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { CalendarCheck2, CalendarX2, Check, Clock, Home, Phone } from "lucide-react";
import { ApiFehler, holeOeffentlich, sende, type Slot } from "../../lib/api";
import { tagKurz, tagVoll, uhr } from "../../lib/format";
import { KontaktWege, useKontakt } from "./Kontakt";

// The owner's page. Light and plain on purpose: many owners are older, many open it on a phone from a
// mail they did not expect. Nothing happens on page load — mail scanners open links automatically, so a
// confirmation always needs a tap (Cockpit's one-click link could be confirmed by a virus scanner).

type Termin = { beginnt: string; endet: string; status: string; reserviert_bis: string | null; text: string | null };
type Seite = {
  adresse: string; we: number; referenz: string; zustand: string; satz: string; termin: Termin | null;
  tage: { tag: string; slots: Slot[]; in_der_naehe: boolean }[]; absender: string; telefon: string | null; dauer_minuten: number; anschrift?: string | null; impressum_url?: string | null; datenschutz_url?: string | null;
  art: "erkundung" | "installation"; zugang_noetig: boolean;
};

export default function Buchung() {
  const { token = "" } = useParams();
  const [params] = useSearchParams();
  const [seite, setSeite] = useState<Seite | null>(null);
  const [fehler, setFehler] = useState<ApiFehler | null>(null);
  const kontakt = useKontakt();
  const [meldung, setMeldung] = useState<string | null>(null);
  const [waehlen, setWaehlen] = useState(false);
  const [arbeitet, setArbeitet] = useState(false);
  const [absageFrage, setAbsageFrage] = useState(false);
  const [rueckruf, setRueckruf] = useState<"zu" | "offen" | "gesendet">("zu");
  const [nachricht, setNachricht] = useState("");
  const [zugang, setZugang] = useState(false);

  useEffect(() => {
    holeOeffentlich<Seite>(`buchung/${token}`).then(setSeite, (e) => setFehler(e instanceof ApiFehler ? e : new ApiFehler(0, "netz", "Die Seite konnte nicht geladen werden. Bitte später noch einmal versuchen.")));
  }, [token]);

  async function tun(pfad: string, body: unknown, erfolg: string) {
    setArbeitet(true);
    setMeldung(null);
    try {
      const neu = await sende<Seite>("POST", `buchung/${token}/${pfad}`, body, "/api/public");
      setSeite(neu);
      setWaehlen(false);
      setAbsageFrage(false);
      setMeldung(erfolg);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      setMeldung(e instanceof ApiFehler ? e.message : "Das hat nicht geklappt. Bitte noch einmal versuchen.");
      holeOeffentlich<Seite>(`buchung/${token}`).then(setSeite, () => undefined);
    } finally {
      setArbeitet(false);
    }
  }

  const offenBuchbar = seite && ["offen", "vorgeschlagen", "bestaetigt"].includes(seite.zustand);
  const inst = seite?.art === "installation";
  const zugangFehlt = !!seite?.zugang_noetig && !zugang;
  const zugangFrage = seite?.zugang_noetig && (
    <label className="mt-4 flex items-start gap-3 rounded-xl bg-[#fff8e8] p-4 text-[15px]">
      <input type="checkbox" checked={zugang} onChange={(e) => setZugang(e.target.checked)} className="mt-1 size-5 shrink-0 accent-[#8a7350]" />
      <span>In diesem Haus führt die Leitung durch die Wohnungen. Ich bestätige, dass <b>alle betroffenen Wohnungen</b> vom Erdgeschoss bis zum obersten Geschoss an diesem Termin zugänglich sind.</span>
    </label>
  );

  return (
    <div className="relative min-h-dvh overflow-hidden bg-[#f6f3ee] text-[#1c2230]" style={{ colorScheme: "light" }}>
      <FaserNetz hell />
      <div className="relative z-10 mx-auto max-w-xl px-5 pb-16 pt-8 sm:pt-14">
        <header className="mb-7">
          <div className="text-xs font-medium uppercase tracking-[0.18em] text-[#8a7350]">{seite?.absender ?? "Glasfaser-Ausbau"}</div>
          <h1 className="mt-2 text-[1.7rem] font-semibold leading-tight tracking-tight sm:text-3xl">{!seite ? "Ihr Glasfaser-Termin" : inst ? "Termin für die Glasfaser-Installation" : "Termin für die technische Auskundung"}</h1>
          <FaserLinie className="mt-3 opacity-80" />
          {!seite ? null : inst ? (
            <p className="mt-2 text-[15px] text-[#4d5566]">
              Unsere Techniker verlegen das Glasfaserkabel im Haus und setzen in jeder Wohnung eine Anschlussdose.
              Bitte informieren Sie Ihre Mieter: Der Ausbau ist mit Ihnen als Eigentümer vereinbart, für die Mieter entstehen keine neuen Verträge und keine Kosten.
              Zusätzlich hängen wir vor dem Termin einen Aushang im Haus aus.
            </p>
          ) : (
            <p className="mt-2 text-[15px] text-[#4d5566]">
              Wir sehen uns kurz an, wie das Glasfaserkabel im Haus verlegt werden kann. Das dauert etwa {seite?.dauer_minuten ?? 30} Minuten.
              Statt Ihnen kann auch eine beauftragte Person öffnen, zum Beispiel der Hausmeister.
            </p>
          )}
        </header>

        {fehler && (
          <Kasten>
            <div className="text-lg font-semibold">Dieser Link funktioniert nicht</div>
            <p className="mt-2 text-[15px] text-[#4d5566]">{fehler.message}</p>
            <p className="mt-3 text-[15px] text-[#4d5566]">Sie erreichen uns so:</p>
            <KontaktWege k={kontakt} />
          </Kasten>
        )}

        {seite && (
          <div className="grid grid-cols-[minmax(0,1fr)] gap-5">
            <Kasten>
              <div className="flex items-start gap-3">
                <Home className="mt-0.5 size-5 shrink-0 text-[#8a7350]" />
                <div>
                  <div className="text-[17px] font-semibold">{seite.adresse}</div>
                  <div className="text-sm text-[#6b7280]">{seite.we} Wohneinheiten · Referenz {seite.referenz}</div>
                </div>
              </div>
            </Kasten>

            {meldung && <div role="status" className="rounded-2xl border border-[#c9b48a] bg-[#fff8e8] px-5 py-4 text-[15px]">{meldung}</div>}

            {seite.termin && (
              <Kasten hervor={seite.termin.status === "bestaetigt"}>
                <div className="flex items-center gap-2 text-sm font-medium text-[#8a7350]">
                  {seite.termin.status === "bestaetigt" ? <><CalendarCheck2 className="size-4" />Ihr Termin ist bestätigt</> : <><Clock className="size-4" />Für Sie reserviert</>}
                </div>
                {seite.termin.text ? (
                  <div className="mt-2 text-xl font-semibold tracking-tight sm:text-2xl">{seite.termin.text}</div>
                ) : (
                  <>
                    <div className="mt-2 text-2xl font-semibold tracking-tight">{tagVoll(seite.termin.beginnt)}</div>
                    <div className="text-xl text-[#3b4252]">{uhr(seite.termin.beginnt)} – {uhr(seite.termin.endet)} Uhr</div>
                  </>
                )}
                {seite.termin.status === "vorgeschlagen" && (
                  <>
                    {seite.termin.reserviert_bis && <p className="mt-2 text-sm text-[#6b7280]">Wir halten den Termin bis {tagKurz(seite.termin.reserviert_bis)} für Sie frei.</p>}
                    {!waehlen && zugangFrage}
                    <div className="mt-5 grid gap-2 sm:grid-cols-2">
                      <button disabled={arbeitet || zugangFehlt} onClick={() => tun("bestaetigen", inst ? { zugang } : undefined, "Danke! Ihr Termin ist bestätigt. Sie bekommen gleich eine E-Mail mit dem Kalendereintrag.")}
                        className={`inline-flex items-center justify-center gap-2 rounded-full bg-[#1c2230] px-5 py-3.5 text-[15px] font-medium text-white hover:bg-[#2c3445] disabled:opacity-50 ${params.get("bestaetigen") ? "ring-4 ring-[#d4b07a]/50" : ""}`}>
                        <Check className="size-4" />Diesen Termin bestätigen
                      </button>
                      <button onClick={() => setWaehlen(true)} className="rounded-full border border-[#cfc6b6] bg-white px-5 py-3.5 text-[15px] hover:border-[#8a7350]">Anderen Termin wählen</button>
                    </div>
                  </>
                )}
                {seite.termin.status === "bestaetigt" && (
                  <div className="mt-5 grid gap-2 sm:grid-cols-2">
                    <button onClick={() => setWaehlen(true)} className="rounded-full border border-[#cfc6b6] bg-white px-5 py-3 text-[15px] hover:border-[#8a7350]">Termin verschieben</button>
                    <button onClick={() => setAbsageFrage(true)} className="rounded-full border border-[#e3c4c4] bg-white px-5 py-3 text-[15px] text-[#9b2c2c] hover:border-[#9b2c2c]">Termin absagen</button>
                  </div>
                )}
                {absageFrage && (
                  <div className="mt-4 rounded-xl bg-[#fbf1f1] p-4 text-[15px]">
                    <p>Möchten Sie den Termin wirklich absagen? Wir melden uns dann, um einen neuen zu finden.</p>
                    <div className="mt-3 flex flex-wrap gap-2">
                      <button disabled={arbeitet} onClick={() => tun("absagen", undefined, "Ihr Termin ist abgesagt. Sie können hier jederzeit einen neuen wählen.")}
                        className="rounded-full bg-[#9b2c2c] px-5 py-2.5 text-white disabled:opacity-50"><CalendarX2 className="mr-1.5 inline size-4" />Ja, absagen</button>
                      <button onClick={() => setAbsageFrage(false)} className="rounded-full border border-[#cfc6b6] bg-white px-5 py-2.5">Nein</button>
                    </div>
                  </div>
                )}
              </Kasten>
            )}

            {!offenBuchbar && <Kasten><p className="text-[15px]">{seite.satz}</p></Kasten>}

            {offenBuchbar && (waehlen || seite.zustand === "offen") && (
              <Auswahl tage={seite.tage} arbeitet={arbeitet} inst={inst} zugangFrage={zugangFrage} gesperrt={zugangFehlt}
                waehle={(s) => tun("waehlen", { beginnt: s.beginnt, ressource_id: s.ressource_id, endet: s.endet, zugang },
                  "Danke! Ihr Termin ist gebucht. Sie bekommen gleich eine E-Mail mit dem Kalendereintrag.")} />
            )}

            {offenBuchbar && (
              <Kasten>
                <div className="text-[15px] font-medium">Kein Termin passt?</div>
                {rueckruf === "gesendet" ? <p className="mt-1 text-[15px] text-[#4d5566]">Danke, wir rufen Sie zurück.</p> : rueckruf === "zu" ? (
                  <button onClick={() => setRueckruf("offen")} className="mt-2 inline-flex items-center gap-2 text-[15px] text-[#8a7350] underline underline-offset-4"><Phone className="size-4" />Bitte rufen Sie mich an</button>
                ) : (
                  <div className="mt-3 grid gap-2">
                    <textarea value={nachricht} onChange={(e) => setNachricht(e.target.value)} rows={3} maxLength={1000}
                      placeholder="Wann sind Sie gut erreichbar? (freiwillig)" className="w-full rounded-xl border border-[#cfc6b6] bg-white p-3 text-base outline-none focus:border-[#8a7350]" />
                    <button disabled={arbeitet} onClick={async () => {
                      setArbeitet(true);
                      try { await sende("POST", `buchung/${token}/rueckruf`, { nachricht: nachricht.trim() || null }, "/api/public"); setRueckruf("gesendet"); }
                      catch (e) { setMeldung(e instanceof ApiFehler ? e.message : "Das hat nicht geklappt."); }
                      finally { setArbeitet(false); }
                    }} className="justify-self-start rounded-full bg-[#1c2230] px-5 py-2.5 text-white disabled:opacity-50">Rückruf erbitten</button>
                  </div>
                )}
                {seite.telefon && <p className="mt-3 text-sm text-[#6b7280]">Oder rufen Sie uns an: <a className="underline" href={`tel:${seite.telefon}`}>{seite.telefon}</a></p>}
              </Kasten>
            )}
          </div>
        )}
        {!seite && !fehler && <div className="h-40 animate-pulse rounded-2xl bg-white/70" />}
        {seite && (
          <footer className="mt-10 border-t border-[#e6dfd3] pt-5 text-xs leading-relaxed text-[#6b7280]">
            <div>{seite.absender}{seite.anschrift ? ` · ${seite.anschrift}` : ""}</div>
            <div className="mt-1 flex flex-wrap gap-x-4">
              {seite.impressum_url && <a href={seite.impressum_url} target="_blank" rel="noreferrer" className="underline">Impressum</a>}
              {seite.datenschutz_url && <a href={seite.datenschutz_url} target="_blank" rel="noreferrer" className="underline">Datenschutz</a>}
            </div>
          </footer>
        )}
      </div>
    </div>
  );
}

function Kasten({ children, hervor = false }: { children: React.ReactNode; hervor?: boolean }) {
  return <section className={`min-w-0 rounded-2xl border bg-white p-5 shadow-[0_1px_2px_rgba(0,0,0,.04)] sm:p-6 ${hervor ? "border-[#c9b48a]" : "border-[#e6dfd3]"}`}>{children}</section>;
}

function Auswahl({ tage, waehle, arbeitet, inst = false, zugangFrage, gesperrt = false }: {
  tage: { tag: string; slots: Slot[]; in_der_naehe: boolean }[]; waehle: (s: Slot) => void; arbeitet: boolean;
  inst?: boolean; zugangFrage?: React.ReactNode; gesperrt?: boolean;
}) {
  const [tag, setTag] = useState(tage[0]?.tag ?? "");
  const [slot, setSlot] = useState<Slot | null>(null);
  const aktuell = useMemo(() => tage.find((t) => t.tag === tag), [tage, tag]);
  if (tage.length === 0) return <Kasten><p className="text-[15px]">Zurzeit ist kein freier Termin zu sehen. Bitte erbitten Sie unten einen Rückruf.</p></Kasten>;
  return (
    <Kasten>
      <div className="text-[15px] font-medium">Wählen Sie einen Tag</div>
      {tage.some((t) => t.in_der_naehe) && <p className="mt-1 text-xs text-[#6b7280]">Vorne stehen die Tage, an denen unser Techniker ohnehin in Ihrer Straße oder Nachbarschaft ist.</p>}
      <div className="-mx-1 mt-3 flex gap-2 overflow-x-auto px-1 pb-2">
        {tage.map((t) => (
          <button key={t.tag} onClick={() => { setTag(t.tag); setSlot(null); }} aria-pressed={t.tag === tag}
            className={`shrink-0 rounded-xl border px-3.5 py-2.5 text-left ${t.tag === tag ? "border-[#1c2230] bg-[#1c2230] text-white" : "border-[#e6dfd3] bg-white hover:border-[#8a7350]"}`}>
            <div className="text-sm font-medium">{tagKurz(`${t.tag}T12:00:00`)}</div>
            <div className={`text-xs ${t.tag === tag ? "text-white/70" : "text-[#6b7280]"}`}>{t.slots.length} frei</div>
            {t.in_der_naehe && <div className={`mt-1 text-[11px] font-medium ${t.tag === tag ? "text-[#f3dfb3]" : "text-[#8a7350]"}`}>Techniker in der Nähe</div>}
          </button>
        ))}
      </div>
      <div className="mt-4 text-[15px] font-medium">{inst ? "Zeitfenster" : "Uhrzeit"}</div>
      {inst ? (
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {aktuell?.slots.map((s) => {
            const an = slot?.beginnt === s.beginnt && slot?.endet === s.endet;
            return (
              <button key={`${s.beginnt}${s.endet}`} onClick={() => setSlot(s)} aria-pressed={an}
                className={`rounded-xl border px-4 py-3 text-left ${an ? "border-[#8a7350] bg-[#fff8e8]" : "border-[#e6dfd3] bg-white hover:border-[#8a7350]"}`}>
                <div className="text-[15px] font-semibold">{s.grund}</div>
                <div className="text-sm tabular-nums text-[#4d5566]">{uhr(s.beginnt)} – {uhr(s.endet)} Uhr</div>
              </button>
            );
          })}
        </div>
      ) : (
        <div className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-4">
          {aktuell?.slots.map((s) => (
            <button key={s.beginnt} onClick={() => setSlot(s)} aria-pressed={slot?.beginnt === s.beginnt}
              className={`rounded-xl border py-3 text-[15px] tabular-nums ${slot?.beginnt === s.beginnt ? "border-[#8a7350] bg-[#fff8e8] font-semibold" : "border-[#e6dfd3] bg-white hover:border-[#8a7350]"}`}>
              {uhr(s.beginnt)}
            </button>
          ))}
        </div>
      )}
      {slot && zugangFrage}
      {slot && (
        <div className="sticky bottom-3 mt-5 rounded-2xl bg-[#1c2230] p-4 text-white shadow-xl">
          <div className="text-sm text-white/70">Ihre Wahl</div>
          <div className="text-[17px] font-semibold">{inst ? `${tagVoll(slot.beginnt)}, ${slot.grund}, ${uhr(slot.beginnt)}–${uhr(slot.endet)} Uhr` : `${tagVoll(slot.beginnt)}, ${uhr(slot.beginnt)} Uhr`}</div>
          <button disabled={arbeitet || gesperrt} onClick={() => waehle(slot)} className="mt-3 w-full rounded-full bg-[#e5c88f] py-3 text-[15px] font-semibold text-[#1c2230] disabled:opacity-50">
            {arbeitet ? "Wird gebucht …" : "Diesen Termin buchen"}
          </button>
        </div>
      )}
    </Kasten>
  );
}
