// Courbes de la journée. Une seule échelle par graphique ; même axe des heures partout.

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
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

export function ChartsPanel() {
  const { worlds } = useStore();
  const double = worlds.length > 1;
  const names = double ? (worlds[0].info.title === "Vous" ? ["Vous", "IA"] : ["Référence", "RoboHive"]) : ["RoboHive"];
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
    </>
  );
}
