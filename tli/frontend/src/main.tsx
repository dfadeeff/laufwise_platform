import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { Link, BrowserRouter, Route, Routes } from "react-router-dom";
import "./index.css";
import Shell from "./components/Shell";
import Kalender from "./pages/Kalender";
import Installation from "./pages/Installation";
import Aushang from "./pages/Aushang";
import Objekte from "./pages/Objekte";
import Anmelden from "./pages/oeffentlich/Anmelden";
import Buchung from "./pages/oeffentlich/Buchung";
import Tag from "./pages/oeffentlich/Tag";
import Altlink from "./pages/oeffentlich/Altlink";
import Postausgang from "./pages/Postausgang";
import Excel from "./pages/Excel";
import Benutzer from "./pages/Benutzer";
import Projekte from "./pages/Projekte";
import Sperren from "./pages/Sperren";
import Import from "./pages/Import";
import Tagesreport from "./pages/Tagesreport";
import Team from "./pages/Team";
import Playbook from "./pages/Playbook";
import Einstellungen from "./pages/Einstellungen";
import Support from "./pages/Support";
import Terminplan from "./pages/Terminplan";
import Uebersicht from "./pages/Uebersicht";
import Heute from "./pages/Heute";
import Klaerfaelle from "./pages/Klaerfaelle";
import Assistent from "./pages/Assistent";
import Anrufliste from "./pages/Anrufliste";
import Posteingang from "./pages/Posteingang";
import Protokoll from "./pages/Protokoll";

function NichtGefunden() {
  return (
    <div className="mx-auto grid max-w-md gap-3 py-24 text-center">
      <h1 className="font-display text-3xl">Seite nicht gefunden</h1>
      <p className="text-sm text-text-2">Diese Adresse gibt es in der Terminierung nicht. Vielleicht ein alter Link?</p>
      <Link to="/" className="mx-auto rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950">Zu „Heute“</Link>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<Shell />}>
          <Route index element={<Heute />} />
          <Route path="uebersicht" element={<Uebersicht />} />
          <Route path="klaerfaelle" element={<Klaerfaelle />} />
          <Route path="assistent" element={<Assistent />} />
          <Route path="anrufliste" element={<Anrufliste />} />
          <Route path="posteingang" element={<Posteingang />} />
          <Route path="protokoll" element={<Protokoll />} />
          <Route path="objekte" element={<Objekte />} />
          <Route path="kalender" element={<Kalender />} />
          <Route path="installation" element={<Installation />} />
          <Route path="aushang" element={<Aushang />} />
          <Route path="projekte" element={<Projekte />} />
          <Route path="sperren" element={<Sperren />} />
          <Route path="import" element={<Import />} />
          <Route path="tagesreport" element={<Tagesreport />} />
          <Route path="terminplan" element={<Terminplan />} />
          <Route path="playbook" element={<Playbook />} />
          <Route path="postausgang" element={<Postausgang />} />
          <Route path="excel" element={<Excel />} />
          <Route path="benutzer" element={<Benutzer />} />
          <Route path="team" element={<Team />} />
          <Route path="einstellungen" element={<Einstellungen />} />
          <Route path="einstellungen/:bereich" element={<Einstellungen />} />
          <Route path="support" element={<Support />} />
          <Route path="*" element={<NichtGefunden />} />
        </Route>
        {/* Public pages behind a token: no navigation, no office data */}
        <Route path="anmelden" element={<Anmelden />} />
        <Route path="b/:token" element={<Buchung />} />
        <Route path="booking/*" element={<Altlink />} />
        <Route path="t/:token" element={<Tag />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
