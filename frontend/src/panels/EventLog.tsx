// Journal en langage clair : qui a fait quoi, et pourquoi.

import { useState } from "react";
import { EVENT_COLORS } from "../labels";
import { useStore } from "../store";

const KINDS: Record<string, string> = {
  "": "Tout",
  tache: "Missions",
  conflit: "Passages",
  recharge: "Recharges",
  camion: "Camions",
  panne: "Pannes",
};

export function EventLog() {
  const { worlds } = useStore();
  const [kind, setKind] = useState("");
  const events = worlds
    .at(-1)!
    .slow.events.filter((e) => !kind || e.kind === kind || (kind === "panne" && ["maintenance", "serveur", "allee", "station"].includes(e.kind)))
    .slice(-60)
    .reverse();
  return (
    <section className="log">
      <div className="row">
        <h3>Journal</h3>
        {Object.entries(KINDS).map(([key, name]) => (
          <button key={key} className="chip" aria-pressed={kind === key} onClick={() => setKind(key)}>
            {name}
          </button>
        ))}
      </div>
      <ol>
        {events.map((e) => (
          <li key={e.id}>
            <time>{e.clock}</time>
            <i style={{ background: EVENT_COLORS[e.kind] ?? "#8b98a9" }} />
            {e.text}
          </li>
        ))}
      </ol>
      {!events.length && <p className="empty">Rien à signaler pour l'instant.</p>}
    </section>
  );
}
