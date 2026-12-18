// Légende permanente : tout ce qui est dessiné sur le plan y figure, avec l'effectif par état.

import { CATEGORIES, LEGEND_STATES, ROLES } from "../labels";
import { update, useStore, type Display } from "../store";

const LAYERS: { key: keyof Display; label: string; hint: string }[] = [
  { key: "paths", label: "Chemins prévus", hint: "Pointillés de la couleur du robot" },
  { key: "reservations", label: "Cases réservées", hint: "Table de réservations : plus c'est clair, plus c'est lointain" },
  { key: "auctions", label: "Enchères", hint: "Appels d'offres, coûts proposés et gagnant" },
  { key: "bubbles", label: "Bulles d'intention", hint: "Ce que chaque robot veut faire" },
  { key: "heat", label: "Trafic cumulé", hint: "Cases les plus empruntées" },
];

export function Legend({ compact = false }: { compact?: boolean }) {
  const { worlds, display } = useStore();
  const robots = worlds.at(-1)!.fast.robots;
  const roles = [...new Set(worlds[0].fast.humans.map((h) => h.role))];
  return (
    <aside className={compact ? "legend compact" : "legend"} aria-label="Légende">
      <div>
        <h3>Robots</h3>
        <ul>
          {LEGEND_STATES.map((s) => (
            <li key={s.label}>
              <i className="robot" style={{ background: s.color }} />
              <span>{s.label}</span>
              {!compact && <b>{robots.filter((r) => s.states.includes(r.state)).length}</b>}
            </li>
          ))}
        </ul>
      </div>
      {!compact && (
        <div>
          <h3>Personnes</h3>
          <ul>
            {roles.map((role) => (
              <li key={role}>
                <i className="person" style={{ background: ROLES[role]?.color }} />
                <span>{ROLES[role]?.label ?? role}</span>
                <b>{worlds[0].fast.humans.filter((h) => h.role === role).length}</b>
              </li>
            ))}
            <li>
              <i className="halo" />
              <span>Halo de sécurité</span>
            </li>
          </ul>
        </div>
      )}
      {!compact && (
        <div>
          <h3>Rayonnages</h3>
          <ul>
            {Object.entries(worlds[0].info.layout.categories).map(([key, name]) => (
              <li key={key}>
                <i style={{ background: CATEGORIES[key] }} />
                <span>{name}</span>
              </li>
            ))}
            <li>
              <i className="stock" />
              <span>Jauge : stock (rouge si bas)</span>
            </li>
          </ul>
        </div>
      )}
      <div>
        <h3>Afficher</h3>
        {LAYERS.map((layer) => (
          <label key={layer.key} title={layer.hint}>
            <input type="checkbox" checked={display[layer.key]} onChange={(e) => update({ display: { ...display, [layer.key]: e.target.checked } })} />
            {layer.label}
          </label>
        ))}
      </div>
    </aside>
  );
}
