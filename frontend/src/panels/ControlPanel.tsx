// Réglages : scénario, stratégies et incidents déclenchés en direct.

import { useState } from "react";
import { ALLOCATIONS, ENERGIES, MODES, PLANNINGS, SCENARIOS } from "../labels";
import { send, useStore } from "../store";

const action = (name: string, extra: Record<string, unknown> = {}) => send({ type: "action", action: name, ...extra });

function Choice({ label, value, options, onChange }: { label: string; value: string; options: Record<string, string>; onChange: (v: string) => void }) {
  return (
    <label className="field">
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {Object.entries(options).map(([key, name]) => (
          <option key={key} value={key}>
            {name}
          </option>
        ))}
      </select>
    </label>
  );
}

export function ControlPanel() {
  const { worlds, session, meta } = useStore();
  const { info, fast } = worlds.at(-1)!;
  const [scenario, setScenario] = useState(info.scenario);
  const [seed, setSeed] = useState(info.seed);
  const [mode, setMode] = useState("");
  const strategy = fast.strategy;
  const online = fast.stations.every((s) => s.online);
  const begin = () => {
    send({ type: "start", scenario, seed, view: session!.view, ...(mode ? { mode } : {}) });
    send({ type: "time", paused: false });
  };
  const { manual: _manual, ...automatic } = ALLOCATIONS;
  return (
    <div className="controls">
      <h3>Nouvelle simulation</h3>
      <Choice label="Scénario" value={scenario} options={Object.fromEntries((meta?.scenarios ?? []).map((s) => [s.name, SCENARIOS[s.name] ?? s.name]))} onChange={setScenario} />
      <p className="hint">{meta?.scenarios.find((s) => s.name === scenario)?.description}</p>
      <Choice label="Organisation" value={mode} options={{ "": "Celle du scénario", ...MODES }} onChange={setMode} />
      <label className="field">
        Graine aléatoire
        <input type="number" min={0} max={10000} value={seed} onChange={(e) => setSeed(Number(e.target.value))} />
      </label>
      <button className="primary wide" onClick={begin}>
        Démarrer ce scénario
      </button>
      {meta && meta.replays.length > 0 && (
        <Choice label="Revoir un enregistrement" value="" options={{ "": "Choisir…", ...Object.fromEntries(meta.replays.map((r) => [r, r])) }} onChange={(name) => name && send({ type: "replay", name })} />
      )}

      <h3>Stratégies, modifiables en direct</h3>
      <Choice label="Qui fait quoi" value={strategy.allocation} options={automatic} onChange={(v) => send({ type: "strategy", allocation: v })} />
      <Choice label="Chemins" value={strategy.planning} options={PLANNINGS} onChange={(v) => send({ type: "strategy", planning: v })} />
      <Choice label="Recharge" value={strategy.energy} options={ENERGIES} onChange={(v) => send({ type: "strategy", energy: v })} />

      <h3>Provoquer un événement</h3>
      <div className="actions">
        <button onClick={() => action("order_burst", { value: 25 })}>Pic de 25 commandes</button>
        <button onClick={() => action("truck_arrival")}>Arrivée d'un camion</button>
        <button onClick={() => action("robot_breakdown")}>Panne d'un robot</button>
        <button onClick={() => action("aisle_blocked")}>Bloquer une allée</button>
        <button onClick={() => action(fast.central_down ? "central_up" : "central_down")}>{fast.central_down ? "Rétablir le serveur central" : "Couper le serveur central"}</button>
        <button onClick={() => action(online ? "station_down" : "station_up")}>{online ? "Couper une borne" : "Rétablir la borne"}</button>
        <button onClick={() => action("add_robot")}>Ajouter un robot</button>
        <button onClick={() => action("remove_robot")}>Retirer un robot</button>
      </div>
      <label className="field">
        Messages perdus sur le réseau : {Math.round(fast.loss * 100)} %
        <input type="range" min={0} max={0.6} step={0.05} value={fast.loss} onChange={(e) => action("network_loss", { value: Number(e.target.value) })} />
      </label>
      <button className="danger wide" aria-pressed={fast.emergency} onClick={() => action(fast.emergency ? "emergency_off" : "emergency_on")}>
        {fast.emergency ? "Lever l'arrêt d'urgence" : "Arrêt d'urgence"}
      </button>
    </div>
  );
}
