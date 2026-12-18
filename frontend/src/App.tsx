// Composition de l'écran : barre de commande, indicateurs, légende, plan(s), panneaux et journal.

import { useEffect, useState } from "react";
import { MapPanel } from "./map/MapPanel";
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
import { connect, state, useStore } from "./store";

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
