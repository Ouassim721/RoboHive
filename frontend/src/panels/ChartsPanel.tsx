// Courbes de la journée. Une seule échelle par graphique ; même axe des heures partout.

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { sideNames } from "../labels";
import { useStore } from "../store";
import type { SeriesPoint } from "../types";

interface Curve {
  key: keyof SeriesPoint;
  name: string;
}

const CHARTS: { title: string; curve: Curve }[] = [
  { title: "Robots disponibles", curve: { key: "available", name: "Disponibles" } },
  { title: "Robots en recharge", curve: { key: "charging", name: "En recharge" } },
  { title: "Batterie moyenne (%)", curve: { key: "soc", name: "Batterie" } },
  { title: "Missions en attente", curve: { key: "open_tasks", name: "En attente" } },
  { title: "Commandes emballées, par 5 minutes", curve: { key: "packed", name: "Emballées" } },
];

const time = (h: number): string => `${Math.floor(h % 24)} h ${String(Math.round((h % 1) * 60)).padStart(2, "0")}`;

/** Équipe à prévoir selon la prévision : la même prédiction sert aux robots et aux humains. */
function Staffing() {
  const { worlds } = useStore();
  const { staffing } = worlds.at(-1)!.info;
  return (
    <>
      <h3>Équipe à prévoir</h3>
      <table>
        <thead>
          <tr>
            <th>Tranche</th>
            <th>Commandes/h</th>
            <th>Opérateurs d'emballage</th>
            <th>Préparateurs, sans robots</th>
          </tr>
        </thead>
        <tbody>
          {staffing.map((row, i) => (
            <tr key={row.hour}>
              <td>
                {Math.floor(row.hour % 24)} h – {Math.floor((staffing[i + 1]?.hour ?? row.hour + 2) % 24)} h
              </td>
              <td>{Math.round(row.commandes_par_heure)}</td>
              <td>{row.operateurs}</td>
              <td>{row.preparateurs}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="hint">Au plus fort de chaque tranche, d'après la prévision.</p>
    </>
  );
}

export function ChartsPanel() {
  const { worlds } = useStore();
  const double = worlds.length > 1;
  const names = sideNames(worlds.map((w) => w.info.title));
  // L'entité garde sa couleur : RoboHive (ou l'IA) en bleu, la référence en orange.
  const colors = double ? ["#e76624", "#338ced"] : ["#338ced"];
  const length = Math.max(...worlds.map((w) => w.slow.series.length));
  if (length < 2) return <p className="empty">Les courbes apparaissent après quelques minutes simulées.</p>;
  return (
    <>
      {double && (
        <p className="series-key">
          {names.map((n, i) => (
            <span key={n}>
              <i style={{ background: colors[i] }} /> {n}
            </span>
          ))}
        </p>
      )}
      {CHARTS.map(({ title, curve }) => {
        const rows = Array.from({ length }, (_, i) => {
          const row: Record<string, number> = { hour: worlds[0].slow.series[i]?.hour ?? worlds.at(-1)!.slow.series[i]?.hour };
          worlds.forEach((w, k) => {
            const point = w.slow.series[i];
            if (point) row[names[k]] = point[curve.key];
          });
          return row;
        });
        return (
          <figure key={title}>
            <figcaption>{title}</figcaption>
            <ResponsiveContainer width="100%" height={120}>
              <LineChart data={rows} syncId="jour" margin={{ top: 6, right: 8, bottom: 0, left: -22 }}>
                <CartesianGrid vertical={false} stroke="#232d3d" />
                <XAxis dataKey="hour" type="number" domain={["dataMin", "dataMax"]} tickFormatter={(h: number) => `${Math.floor(h % 24)} h`} stroke="#93a1b5" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} stroke="#93a1b5" tick={{ fontSize: 11 }} />
                <Tooltip contentStyle={{ background: "#0f1520", border: "1px solid #2b3648" }} labelFormatter={(h) => time(Number(h))} />
                {names.map((n, k) => (
                  <Line key={n} dataKey={n} stroke={colors[k]} strokeWidth={2} dot={false} isAnimationActive={false} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </figure>
        );
      })}
      <Staffing />
    </>
  );
}
