// Composition de l'écran : barre de commande, indicateurs, légende, plan(s), panneaux et journal.

import { useEffect, useState } from "react";
import { MapPanel } from "./map/MapPanel";
import { CaptionBar, moveChapter } from "./panels/CaptionBar";
import { ChallengePanel } from "./panels/ChallengePanel";
import { ChaptersPanel } from "./panels/ChaptersPanel";
import { ChartsPanel } from "./panels/ChartsPanel";
import { ControlPanel } from "./panels/ControlPanel";
import { EventLog } from "./panels/EventLog";
import { FleetGauge } from "./panels/FleetGauge";
import { KpiStrip } from "./panels/KpiStrip";
import { Legend } from "./panels/Legend";
import { MessagesPanel } from "./panels/MessagesPanel";
import { OrdersPanel } from "./panels/OrdersPanel";
import { ReceptionPanel } from "./panels/ReceptionPanel";
import { ResultsPanel } from "./panels/ResultsPanel";
import { RobotPanel } from "./panels/RobotPanel";
import { TopBar } from "./panels/TopBar";
import { connect, send, state, toggleNarration, useStore } from "./store";

const TABS = {
  commandes: { label: "Commandes", view: OrdersPanel },
  robot: { label: "Robot", view: RobotPanel },
  messages: { label: "Messages", view: MessagesPanel },
  courbes: { label: "Courbes", view: ChartsPanel },
  reception: { label: "Réception", view: ReceptionPanel },
  resultats: { label: "Résultats", view: ResultsPanel },
  reglages: { label: "Réglages", view: ControlPanel },
  soutenance: { label: "Soutenance", view: ChaptersPanel },
} as const;

type Tab = keyof typeof TABS;

export function App() {
  const { worlds, session, connected, error, selected, side } = useStore();
  const [tab, setTab] = useState<Tab>("commandes");
  useEffect(() => connect(), []);
  // Choisir un robot sur le plan ouvre sa fiche.
  useEffect(() => {
    if (selected && state.session?.view !== "challenge") setTab("robot");
  }, [selected]);
  // Chaque chapitre de la soutenance ouvre l'onglet dont il parle.
  const chapter = session?.chapter ?? null;
  useEffect(() => {
    const wanted = chapter === null ? undefined : state.meta?.chapters[chapter]?.tab;
    if (wanted && wanted in TABS) setTab(wanted as Tab);
  }, [chapter, session?.version]);
  // Raccourcis pour présenter sans chercher les boutons : P pause, N narration, flèche droite un pas,
  // Page suivante et précédente (télécommande de présentation) pour changer de chapitre.
  useEffect(() => {
    const press = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey || (e.target as HTMLElement).closest("input, select, textarea")) return;
      const key = e.key.toLowerCase();
      if (key === "p") send({ type: "time", paused: !state.session?.paused });
      else if (key === "n") toggleNarration();
      else if (e.key === "ArrowRight") send({ type: "time", step: 1 });
      else if (e.key === "PageDown" || e.key === "PageUp") {
        e.preventDefault();
        moveChapter(e.key === "PageDown" ? 1 : -1);
      }
    };
    window.addEventListener("keydown", press);
    return () => window.removeEventListener("keydown", press);
  }, []);

  if (!worlds.length || !session) {
    return (
      <main className="waiting">
        <h1>RoboHive</h1>
        <p>{connected ? "Préparation de l'entrepôt…" : "Connexion au serveur… Lancer « make demo » si rien ne s'affiche."}</p>
      </main>
    );
  }
  const Panel = TABS[tab].view;
  const double = worlds.length > 1;
  const panels = session.view !== "split" || side;
  return (
    <div className="app">
      <TopBar />
      <KpiStrip />
      <main className={`stage ${double ? "double" : ""} ${panels ? "" : "alone"}`}>
        {!double && <Legend />}
        <div className="center">
          <div className="maps">
            {worlds.map((_, i) => (
              <MapPanel key={`${session.view}-${i}`} index={i} />
            ))}
          </div>
          <CaptionBar />
          {double && <Legend compact />}
          <div className="bottom">
            <EventLog />
            <FleetGauge />
          </div>
        </div>
        {panels && <aside className="side">
          {session.view === "challenge" ? (
            <ChallengePanel />
          ) : (
            <>
              <div className="tabs" role="tablist">
                {(Object.keys(TABS) as Tab[]).map((key) => (
                  <button key={key} role="tab" aria-selected={tab === key} onClick={() => setTab(key)}>
                    {TABS[key].label}
                  </button>
                ))}
              </div>
              <div className="panel" role="tabpanel">
                <Panel />
              </div>
            </>
          )}
        </aside>}
      </main>
      {!connected && <div className="toast">Connexion perdue, nouvelle tentative…</div>}
      {error && (
        <div className="toast" role="alert">
          {error}
        </div>
      )}
    </div>
  );
}
