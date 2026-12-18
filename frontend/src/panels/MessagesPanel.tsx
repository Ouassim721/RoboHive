// Inspecteur FIPA-ACL : tous les messages échangés, filtrables par agent et par performative.

import { useState } from "react";
import { ACTS, fr } from "../labels";
import { useStore } from "../store";
import type { AclMessage } from "../types";

function content(message: AclMessage): string {
  return Object.entries(message.content)
    .map(([key, value]) => `${key} : ${Array.isArray(value) ? `(${value.join(", ")})` : value}`)
    .join(" · ");
}

export function MessagesPanel() {
  const { worlds } = useStore();
  const [agent, setAgent] = useState("");
  const [act, setAct] = useState("");
  const [hidden, setHidden] = useState(true); // masque le flot de positions envoyées au superviseur
  const { messages, kpi } = worlds.at(-1)!.slow;
  const agents = [...new Set(messages.flatMap((m) => [m.from, m.to]))].sort();
  const shown = messages
    .filter((m) => (!agent || m.from === agent || m.to === agent) && (!act || m.act === act) && (!hidden || m.topic !== "flotte"))
    .slice(-60)
    .reverse();
  const counts = kpi.par_performative ?? {};
  return (
    <>
      <p className="lead">
        {fr(kpi.messages)} messages envoyés, {fr(kpi.messages_perdus)} perdus
      </p>
      <div className="filters">
        <select aria-label="Agent" value={agent} onChange={(e) => setAgent(e.target.value)}>
          <option value="">Tous les agents</option>
          {agents.map((a) => (
            <option key={a}>{a}</option>
          ))}
        </select>
        <select aria-label="Performative" value={act} onChange={(e) => setAct(e.target.value)}>
          <option value="">Toutes les performatives</option>
          {Object.keys(ACTS).map((a) => (
            <option key={a} value={a}>
              {a} ({fr(counts[a] ?? 0)})
            </option>
          ))}
        </select>
        <label>
          <input type="checkbox" checked={hidden} onChange={(e) => setHidden(e.target.checked)} /> Masquer les relevés de position
        </label>
      </div>
      <ol className="messages">
        {shown.map((m) => (
          <li key={m.id}>
            <div className="row">
              <i style={{ background: ACTS[m.act]?.color }} />
              <strong>{m.act.replace("_PROPOSAL", "").replace("_", "-")}</strong>
              <span className="grow">
                {m.from} → {m.to}
              </span>
              <small>{m.conversation || m.topic}</small>
            </div>
            <p>{content(m)}</p>
          </li>
        ))}
      </ol>
      {!shown.length && <p className="empty">Aucun message ne correspond à ces filtres.</p>}
    </>
  );
}
