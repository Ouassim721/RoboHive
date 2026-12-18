// Fiche d'un robot : état, croyances / désirs / intention (BDI), batterie et derniers messages.

import { Crosshair } from "lucide-react";
import { Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ACTS, STATES, batteryColor, fr } from "../labels";
import { update, useStore } from "../store";

const BELIEFS: Record<string, string> = {
  batterie: "Batterie",
  robots_voisins: "Robots à côté",
  humains_proches: "Humains à côté",
  taches_ouvertes: "Missions ouvertes",
};

function show(key: string, value: unknown): string {
  if (Array.isArray(value)) return value.length ? value.join(", ") : "aucun";
  return key === "batterie" ? `${fr(Number(value))} %` : String(value);
}

export function RobotPanel() {
  const { worlds, selected, follow } = useStore();
  const world = worlds.at(-1)!;
  const robot = world.fast.robots.find((r) => r.id === selected);
  if (!robot) {
    return (
      <>
        <p className="empty">Cliquez un robot sur le plan, ou choisissez-le ici.</p>
        <div className="chips">
          {world.fast.robots.map((r) => (
            <button key={r.id} onClick={() => update({ selected: r.id })}>
              <i style={{ background: STATES[r.state]?.color }} /> {r.id} <small>{Math.round(r.soc)} %</small>
            </button>
          ))}
        </div>
      </>
    );
  }
  const detail = world.slow.details[robot.id];
  const messages = world.slow.messages.filter((m) => m.from === robot.id || m.to === robot.id).slice(-8).reverse();
  const { start_hour, tick_seconds } = world.info;
  const history = (detail?.soc_history ?? []).map(([tick, soc]) => ({ hour: start_hour + (tick * tick_seconds) / 3600, soc }));
  return (
    <div className="sheet">
      <div className="row">
        <h3>{robot.id}</h3>
        <span className="state">
          <i style={{ background: STATES[robot.state]?.color }} /> {STATES[robot.state]?.label}
        </span>
        <button aria-pressed={follow} onClick={() => update({ follow: !follow })} title="La caméra suit ce robot">
          <Crosshair size={15} /> Suivre
        </button>
        <button onClick={() => update({ selected: null, follow: false })}>Fermer</button>
      </div>
      <blockquote>{robot.say}</blockquote>
      <div className="meter" title="Batterie">
        <i style={{ width: `${robot.soc}%`, background: batteryColor(robot.soc) }} />
        <span>{fr(robot.soc)} %</span>
      </div>
      <dl className="facts">
        <dt>Mission</dt>
        <dd>{robot.task ?? "aucune"}</dd>
        <dt>Ensuite</dt>
        <dd>{detail?.queue.join(", ") || "rien de prévu"}</dd>
        <dt>Porte</dt>
        <dd>{robot.cargo ? `${robot.cargo.n} ${robot.cargo.kind}` : "rien"}</dd>
        <dt>Bilan</dt>
        <dd>
          {detail?.tasks_done ?? 0} missions, {fr(detail?.distance_km ?? 0, 1)} km
        </dd>
        {robot.blocked_by && (
          <>
            <dt>Bloqué par</dt>
            <dd>{robot.blocked_by}</dd>
          </>
        )}
      </dl>
      <h4>Croyances (ce qu'il perçoit)</h4>
      <dl className="facts">
        {Object.entries(detail?.beliefs ?? {}).map(([key, value]) => (
          <div key={key} style={{ display: "contents" }}>
            <dt>{BELIEFS[key] ?? key}</dt>
            <dd>{show(key, value)}</dd>
          </div>
        ))}
      </dl>
      <h4>Désirs (ce qu'il cherche)</h4>
      <ul className="desires">
        {detail?.desires.map((d) => (
          <li key={d}>{d}</li>
        ))}
      </ul>
      {history.length > 2 && (
        <>
          <h4>Batterie au cours de la journée (%)</h4>
          <ResponsiveContainer width="100%" height={110}>
            <LineChart data={history} margin={{ top: 6, right: 8, bottom: 0, left: -22 }}>
              <XAxis dataKey="hour" type="number" domain={["dataMin", "dataMax"]} tickFormatter={(h: number) => `${Math.floor(h % 24)} h`} stroke="#93a1b5" tick={{ fontSize: 11 }} />
              <YAxis domain={[0, 100]} ticks={[0, 50, 100]} stroke="#93a1b5" tick={{ fontSize: 11 }} />
              <ReferenceLine y={20} stroke="#93a1b5" strokeDasharray="6 4" />
              <Tooltip contentStyle={{ background: "#0f1520", border: "1px solid #2b3648" }} labelFormatter={(h) => `${Math.floor(Number(h) % 24)} h ${String(Math.floor((Number(h) % 1) * 60)).padStart(2, "0")}`} formatter={(v) => [`${Math.round(Number(v))} %`, "Batterie"]} />
              <Line dataKey="soc" stroke="#338ced" strokeWidth={2} dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </>
      )}
      <h4>Derniers messages</h4>
      <ul className="mini-messages">
        {messages.map((m) => (
          <li key={m.id}>
            <i style={{ background: ACTS[m.act]?.color }} />
            {m.from === robot.id ? `à ${m.to}` : `de ${m.from}`} : {ACTS[m.act]?.label ?? m.act}
          </li>
        ))}
        {!messages.length && <li>Aucun échange récent</li>}
      </ul>
    </div>
  );
}
