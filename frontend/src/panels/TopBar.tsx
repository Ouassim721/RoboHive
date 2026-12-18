// Barre du haut : scénario, horloge, contrôle du temps et modes spéciaux.

import { Columns2, Gamepad2, MessageCircle, PanelRight, Pause, Play, SkipForward } from "lucide-react";
import { SCENARIOS } from "../labels";
import { send, update, useStore } from "../store";

const SPEEDS = [0.25, 0.5, 1, 2, 5, 10, 25, 50];

export function TopBar() {
  const { worlds, session, narration, side } = useStore();
  const { info, fast } = worlds[0];
  const s = session!;
  const start = (view: "single" | "split" | "challenge") => {
    const scenario = view === "challenge" ? "defiez_ia" : info.scenario;
    send({ type: "start", scenario, view, seed: info.seed });
    send({ type: "time", paused: false });
  };
  const toggleNarration = () => {
    if (!narration) send({ type: "time", speed: 0.5 });
    update({ narration: !narration });
  };
  return (
    <header className="topbar">
      <h1>
        <svg viewBox="0 0 32 32" width="26" height="26" aria-hidden="true">
          <path d="M16 2 28 9v14l-12 7L4 23V9z" fill="#f5b301" />
          <rect x="10" y="11" width="12" height="10" rx="2" fill="#0b0f16" />
        </svg>
        RoboHive
      </h1>
      <div className="scene">
        <strong>{s.replay ? `Replay : ${s.replay.name}` : (SCENARIOS[info.scenario] ?? info.scenario)}</strong>
        <span title={info.description}>{info.description}</span>
      </div>
      <time className="clock">{fast.clock}</time>
      <div className="transport">
        <button className="primary" onClick={() => send({ type: "time", paused: !s.paused })} title={s.paused ? "Lancer" : "Mettre en pause"}>
          {s.paused ? <Play size={17} /> : <Pause size={17} />}
          {s.paused ? "Lancer" : "Pause"}
        </button>
        <button onClick={() => send({ type: "time", step: 1 })} title="Avancer d'un pas (10 s simulées)">
          <SkipForward size={16} /> Pas à pas
        </button>
        <label className="speed">
          Vitesse
          <select value={s.speed} onChange={(e) => send({ type: "time", speed: Number(e.target.value) })}>
            {[...new Set([...SPEEDS, s.speed])].sort((a, b) => a - b).map((v) => (
              <option key={v} value={v}>
                ×{v.toLocaleString("fr-FR")}
              </option>
            ))}
          </select>
        </label>
        {s.replay && (
          <input
            type="range"
            aria-label="Position dans l'enregistrement"
            min={0}
            max={1}
            step={0.005}
            value={s.replay.position}
            onChange={(e) => send({ type: "replay", position: Number(e.target.value) })}
          />
        )}
      </div>
      <div className="modes">
        {s.view === "split" && (
          <button aria-pressed={side} onClick={() => update({ side: !side })} title="Afficher commandes, messages, réglages…">
            <PanelRight size={16} /> Panneaux
          </button>
        )}
        <button aria-pressed={narration} onClick={toggleNarration} title="Ralentit et affiche toutes les intentions">
          <MessageCircle size={16} /> Narration
        </button>
        <button aria-pressed={s.view === "split"} onClick={() => start(s.view === "split" ? "single" : "split")} title="Référence et RoboHive côte à côte, mêmes commandes">
          <Columns2 size={16} /> Écran partagé
        </button>
        <button aria-pressed={s.view === "challenge"} onClick={() => start(s.view === "challenge" ? "single" : "challenge")} title="Jouez le dispatcher contre l'IA">
          <Gamepad2 size={16} /> Défiez l'IA
        </button>
      </div>
    </header>
  );
}
