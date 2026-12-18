// Résultats mesurés (D1 à D8) et impact sur l'emploi (F19), consultables pendant la démonstration.

import { useEffect, useState } from "react";
import { fr } from "../labels";
import { useStore } from "../store";

interface Jobs {
  roles: Record<string, string>;
  capacite: Record<string, number>;
  modes: { nom: string; postes: Record<string, number>; total: number; penibilite: number }[];
  volume_supplementaire: number;
  volume_equilibre: number;
  sensibilite: { hypothese: string; moins: number; plus: number }[];
}

// Ordre fixe : chaque métier garde sa couleur dans tous les modes.
const COLORS: Record<string, string> = {
  preparateur: "#e76624",
  operateur: "#338ced",
  technicien: "#00a888",
  superviseur: "#d28e05",
  qualite: "#e24d8b",
  quais: "#9887ef",
  planification: "#0aac23",
  encadrement: "#8793a5",
};
const ASSUMPTIONS: Record<string, string> = {
  part_fixe_reference: "Encadrement",
  quais_pour_100_commandes_h: "Postes de quai et de transport",
  robots_par_technicien: "Robots par technicien",
  robots_par_superviseur: "Robots par superviseur",
  qualite_pour_100_commandes_h: "Postes de contrôle qualité",
  planification_et_donnees: "Planification et données",
  part_capacite_utilisee: "Capacité gagnée réellement remplie",
};
const signed = (v: number): string => (v > 0 ? `+${fr(v)}` : fr(v));

function JobsView({ jobs }: { jobs: Jobs }) {
  const largest = Math.max(...jobs.modes.map((m) => m.total));
  return (
    <section className="jobs">
      <h3>Emplois selon l'organisation</h3>
      <p className="hint">
        Base : un entrepôt manuel de {fr(jobs.modes[0].total)} postes. « Volume accru » : la capacité gagnée est remplie,
        soit {signed(jobs.volume_supplementaire * 100)} % de commandes en hybride. Productivités mesurées en simulation, autres valeurs supposées.
      </p>
      {jobs.modes.map((mode) => (
        <div key={mode.nom} className="mode">
          <div className="row">
            <strong className="grow">{mode.nom}</strong>
            <span>{fr(mode.total)} postes</span>
            <small>pénibilité {fr(mode.penibilite, 1)}/10</small>
          </div>
          <div className="stack" style={{ width: `${(100 * mode.total) / largest}%` }}>
            {Object.entries(mode.postes).map(
              ([role, n]) => n > 0.2 && <i key={role} style={{ flexGrow: n, background: COLORS[role] }} title={`${jobs.roles[role]} : ${fr(n, 1)} postes`} />,
            )}
          </div>
        </div>
      ))}
      <ul className="job-key">
        {Object.entries(jobs.roles).map(([role, name]) => (
          <li key={role}>
            <i style={{ background: COLORS[role] }} /> {name}
          </li>
        ))}
      </ul>
      <p>
        L'automatisation réduit le nombre de postes. En mode hybride, il faudrait {fr(jobs.volume_equilibre, 1)} fois plus de commandes pour
        retrouver les {fr(jobs.modes[0].total)} postes de départ.
      </p>
      <h4>Solde d'emplois du mode hybride si une hypothèse varie de ±50 %</h4>
      <table>
        <thead>
          <tr>
            <th>Hypothèse</th>
            <th>−50 %</th>
            <th>+50 %</th>
          </tr>
        </thead>
        <tbody>
          {jobs.sensibilite.map((row) => (
            <tr key={row.hypothese}>
              <td>{ASSUMPTIONS[row.hypothese] ?? row.hypothese}</td>
              <td>{signed(row.moins)}</td>
              <td>{signed(row.plus)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

export function ResultsPanel() {
  const { meta } = useStore();
  const [jobs, setJobs] = useState<Jobs | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  useEffect(() => {
    fetch("/api/jobs")
      .then((r) => (r.ok ? r.json() : null))
      .then(setJobs)
      .catch(() => setJobs(null));
  }, []);
  useEffect(() => {
    const close = (e: KeyboardEvent) => e.key === "Escape" && setOpen(null);
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, []);
  return (
    <>
      <h3>Résultats mesurés</h3>
      <p className="hint">Moyennes sur plusieurs journées simulées. Cliquez pour agrandir.</p>
      <div className="figures">
        {meta?.figures.map((f) => (
          <button key={f.file} onClick={() => setOpen(f.file)}>
            <img src={`/figures/${f.file}`} alt="" loading="lazy" />
            <span>{f.title}</span>
          </button>
        ))}
      </div>
      {!meta?.figures.length && <p className="empty">Lancez « make experiments » pour produire les figures.</p>}
      {jobs && <JobsView jobs={jobs} />}
      {open && (
        <div className="overlay" role="dialog" aria-modal="true" onClick={() => setOpen(null)}>
          <img src={`/figures/${open}`} alt={meta?.figures.find((f) => f.file === open)?.title} />
          <p>{meta?.figures.find((f) => f.file === open)?.title}</p>
        </div>
      )}
    </>
  );
}
