// Défiez l'IA (F17) : la personne affecte les missions à la main, l'IA fait de même à côté.

import { STATES, fr } from "../labels";
import { send, state, update, useStore } from "../store";

const KINDS: Record<string, string> = {
  prelever: "Préparer",
  charger: "Charger le camion",
  decharger: "Décharger",
  ranger: "Ranger",
  reapprovisionner: "Réapprovisionner",
};

function assign(robot: string): void {
  if (state.pickedTask === null) return;
  send({ type: "assign", task: state.pickedTask, robot });
  update({ pickedTask: null });
}

/** Score simple et lisible : une commande emballée vaut 10 points, un retard en coûte 5. */
const score = (kpi: Record<string, unknown>): number => Number(kpi.emballees) * 10 - Number(kpi.retards) * 5;

export function ChallengePanel() {
  const { worlds, pickedTask, session } = useStore();
  const [you, ai] = worlds;
  const tasks = you.slow.tasks;
  const picked = tasks.find((t) => t.id === pickedTask);
  const distance = (x: number, y: number): number => (picked ? Math.abs(x - picked.cell[0]) + Math.abs(y - picked.cell[1]) : 0);
  const robots = [...you.fast.robots].sort((a, b) => Number(b.free) - Number(a.free) || distance(a.x, a.y) - distance(b.x, b.y));
  const mine = score(you.slow.kpi);
  const theirs = score(ai.slow.kpi);
  return (
    <div className="panel challenge">
      <h3>Vous contre l'IA</h3>
      <div className="score">
        <div>
          <span>Vous</span>
          <strong>{fr(mine)}</strong>
        </div>
        <div>
          <span>IA</span>
          <strong>{fr(theirs)}</strong>
        </div>
      </div>
      <p className="hint">Même flux de commandes des deux côtés. 10 points par commande emballée, 5 de moins par retard.</p>
      {session!.finished && <p className="result">{mine > theirs ? "Vous avez battu l'IA !" : mine === theirs ? "Égalité !" : "L'IA l'emporte."}</p>}
      <h4>1. Choisissez une mission</h4>
      <ol className="tasks">
        {tasks.slice(0, 9).map((t) => (
          <li key={t.id}>
            <button aria-pressed={t.id === pickedTask} onClick={() => update({ pickedTask: t.id === pickedTask ? null : t.id })}>
              <span>
                {KINDS[t.kind] ?? t.kind} {t.label.replace(/^\S+ /, "")}
              </span>
              <small className={t.left < 20 ? "wrong" : ""}>{t.left} min</small>
            </button>
          </li>
        ))}
        {!tasks.length && <li className="empty">Aucune mission en attente. Profitez-en !</li>}
      </ol>
      <h4>2. Confiez-la à un robot</h4>
      <div className="chips">
        {robots.map((r) => (
          <button key={r.id} disabled={!picked} onClick={() => assign(r.id)} title={r.say}>
            <i style={{ background: STATES[r.state]?.color }} /> {r.id} <small>{picked ? `${distance(r.x, r.y)} cases, ${Math.round(r.soc)} %` : `${Math.round(r.soc)} %`}</small>
          </button>
        ))}
      </div>
      <p className="hint">Vous pouvez aussi cliquer directement un robot sur votre plan.</p>
    </div>
  );
}
