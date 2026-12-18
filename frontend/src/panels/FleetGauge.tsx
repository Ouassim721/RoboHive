// Jauge « flotte et demande prévue » (F8) : la demande prévue en haut, la flotte disponible en bas.
// Deux graphiques alignés sur les mêmes heures, plutôt qu'un seul à deux échelles qui tromperait l'œil.

import { Area, AreaChart, Bar, BarChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { fr } from "../labels";
import { useStore } from "../store";

const tooltip = { background: "#0f1520", border: "1px solid #2b3648" };
const hourTick = (h: number): string => `${Math.floor(h % 24)} h`;

export function FleetGauge() {
  const { worlds } = useStore();
  const { info, fast, slow } = worlds.at(-1)!;
  const start = info.start_hour;
  const end = start + info.duration_hours;
  const forecast = info.forecast
    .flatMap((orders, i) => [
      { hour: (i + 0.5) / 2, orders },
      { hour: (i + 0.5) / 2 + 24, orders },
    ])
    .filter((p) => p.hour >= start && p.hour < end)
    .sort((a, b) => a.hour - b.hour);
  const total = fast.robots.length;
  const series = slow.series.map((p) => ({ hour: p.hour, available: p.available }));
  const [peak, delay] = slow.peak;
  const announced = peak > 1.35 && delay > 0.1;
  const now = fast.hour < start ? fast.hour + 24 : fast.hour;
  const every = info.duration_hours > 10 ? 2 : 1;
  const hours = Array.from({ length: Math.floor(info.duration_hours / every) + 1 }, (_, i) => start + i * every);
  const margin = { top: 4, right: 8, bottom: 0, left: -18 };
  return (
    <section className="gauge">
      <h3>
        Demande prévue et flotte disponible
        {announced && (
          <span className="alert warn">
            Pic prévu dans {fr(delay * 60)} min : {fr(peak, 1)} fois la moyenne
          </span>
        )}
      </h3>
      <p>Commandes prévues par demi-heure ({info.forecast_model})</p>
      <ResponsiveContainer width="100%" height={62}>
        <BarChart data={forecast} margin={margin} syncId="flotte" barCategoryGap={2}>
          <XAxis dataKey="hour" type="number" domain={[start, end]} hide />
          <YAxis width={50} tickCount={3} allowDecimals={false} stroke="#93a1b5" tick={{ fontSize: 10 }} />
          <Tooltip contentStyle={tooltip} cursor={{ fill: "#1d2736" }} labelFormatter={(h) => hourTick(Number(h))} formatter={(v) => [fr(Number(v), 1), "Commandes prévues"]} />
          <Bar dataKey="orders" fill="#d28e05" radius={[3, 3, 0, 0]} isAnimationActive={false} />
          <ReferenceLine x={now} stroke="#e8edf4" strokeWidth={1.5} />
        </BarChart>
      </ResponsiveContainer>
      <p>Robots disponibles, sur {total}</p>
      <ResponsiveContainer width="100%" height={78}>
        <AreaChart data={series} margin={margin} syncId="flotte">
          <XAxis dataKey="hour" type="number" domain={[start, end]} tickFormatter={hourTick} ticks={hours} stroke="#93a1b5" tick={{ fontSize: 10 }} allowDataOverflow />
          <YAxis width={50} domain={[0, total]} ticks={[0, Math.round(total / 2), total]} stroke="#93a1b5" tick={{ fontSize: 10 }} />
          <Tooltip contentStyle={tooltip} labelFormatter={(h) => hourTick(Number(h))} formatter={(v) => [String(v), "Robots disponibles"]} />
          <Area dataKey="available" type="stepAfter" stroke="#338ced" strokeWidth={2} fill="#338ced" fillOpacity={0.12} isAnimationActive={false} />
          <ReferenceLine x={now} stroke="#e8edf4" strokeWidth={1.5} />
        </AreaChart>
      </ResponsiveContainer>
    </section>
  );
}
