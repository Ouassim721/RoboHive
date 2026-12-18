// Indicateurs en direct. En écran partagé, chaque tuile compare les deux entrepôts.

import { fr } from "../labels";
import { useStore } from "../store";
import type { World } from "../types";

interface Tile {
  label: string;
  hint: string;
  value: (w: World) => number;
  show: (v: number) => string;
  better?: "high" | "low";
}

const available = (w: World): number => {
  const robots = w.fast.robots;
  const ready = robots.filter((r) => !["BROKEN", "GOING_TO_CHARGE", "WAITING_CHARGER", "CHARGING"].includes(r.state));
  return robots.length ? ready.length / robots.length : 0;
};

const TILES: Tile[] = [
  { label: "Commandes emballées", hint: "Depuis le début de la simulation", value: (w) => w.slow.kpi.emballees, show: (v) => fr(v), better: "high" },
  { label: "Parties à temps", hint: "Part des commandes échues parties avec leur camion", value: (w) => w.slow.kpi.a_temps * 100, show: (v) => `${fr(v)} %`, better: "high" },
  { label: "Délai moyen", hint: "De la réception au chargement", value: (w) => (w.slow.kpi.delai_min > 0 ? w.slow.kpi.delai_min : NaN), show: (v) => (Number.isNaN(v) ? "–" : `${fr(v)} min`), better: "low" },
  { label: "Débit", hint: "Commandes emballées sur la dernière heure", value: (w) => w.slow.kpi.debit_heure, show: (v) => `${fr(v)} /h`, better: "high" },
  { label: "Missions en attente", hint: "Tâches que personne n'a encore prises", value: (w) => w.slow.open_count, show: (v) => fr(v), better: "low" },
  { label: "Flotte disponible", hint: "Robots en état de marche et hors recharge", value: (w) => available(w) * 100, show: (v) => `${fr(v)} %`, better: "high" },
  { label: "Électricité", hint: "Coût des recharges", value: (w) => w.slow.kpi.cout_energie, show: (v) => `${fr(v, 2)} €` },
  { label: "Interblocages", hint: "Robots qui se bloquent mutuellement", value: (w) => w.slow.kpi.interblocages, show: (v) => fr(v), better: "low" },
  { label: "Collisions", hint: "Comptées par un contrôle indépendant", value: (w) => w.slow.kpi.collisions, show: (v) => fr(v), better: "low" },
];

export function KpiStrip() {
  const { worlds } = useStore();
  const double = worlds.length > 1;
  return (
    <section className="kpis" aria-label="Indicateurs">
      {TILES.map((tile) => {
        const values = worlds.map(tile.value);
        const best = tile.better && double && !values.some(Number.isNaN) && values[0] !== values[1] ? (values[0] > values[1] === (tile.better === "high") ? 0 : 1) : -1;
        return (
          <div className="kpi" key={tile.label} title={tile.hint}>
            <span>{tile.label}</span>
            <div>
              {values.map((v, i) => (
                <strong key={i} className={best === i ? "best" : double ? "other" : ""}>
                  {double && <small>{i === 0 ? (worlds[0].info.title === "Vous" ? "Vous" : "Réf.") : worlds[0].info.title === "Vous" ? "IA" : "RoboHive"}</small>}
                  {tile.show(v)}
                </strong>
              ))}
            </div>
          </div>
        );
      })}
    </section>
  );
}
