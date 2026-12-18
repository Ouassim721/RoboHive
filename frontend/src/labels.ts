// Couleurs et textes partagés par le plan, la légende et les panneaux : un état = une couleur, partout.

export interface StateStyle {
  label: string;
  color: string;
  effect?: "pulse" | "blink";
}

export const STATES: Record<string, StateStyle> = {
  IDLE: { label: "Libre", color: "#8b98a9" },
  MOVING_TO_PICK: { label: "Va prélever", color: "#338ced" },
  PICKING: { label: "Prélève", color: "#338ced" },
  CARRYING: { label: "Transporte", color: "#22c06a" },
  DROPPING: { label: "Dépose", color: "#22c06a" },
  UNLOADING_TRUCK: { label: "Décharge un camion", color: "#9887ef" },
  PUTTING_AWAY: { label: "Range une palette", color: "#9887ef" },
  GOING_TO_CHARGE: { label: "Va se recharger", color: "#f08030" },
  WAITING_CHARGER: { label: "Attend une borne", color: "#f08030" },
  CHARGING: { label: "En charge", color: "#fbd015", effect: "pulse" },
  BROKEN: { label: "En panne", color: "#e5484d" },
  YIELDING: { label: "Cède le passage", color: "#ffffff", effect: "blink" },
};

// Regroupement pour la légende : une ligne par couleur.
export const LEGEND_STATES: { label: string; color: string; states: string[] }[] = [
  { label: "Libre", color: STATES.IDLE.color, states: ["IDLE"] },
  { label: "Va prélever", color: STATES.MOVING_TO_PICK.color, states: ["MOVING_TO_PICK", "PICKING"] },
  { label: "Transporte", color: STATES.CARRYING.color, states: ["CARRYING", "DROPPING"] },
  { label: "Décharge ou range", color: STATES.PUTTING_AWAY.color, states: ["UNLOADING_TRUCK", "PUTTING_AWAY"] },
  { label: "Va se recharger", color: STATES.GOING_TO_CHARGE.color, states: ["GOING_TO_CHARGE", "WAITING_CHARGER"] },
  { label: "En charge", color: STATES.CHARGING.color, states: ["CHARGING"] },
  { label: "Cède le passage", color: STATES.YIELDING.color, states: ["YIELDING"] },
  { label: "En panne", color: STATES.BROKEN.color, states: ["BROKEN"] },
];

// Catégories : teintes sourdes, pour que les robots restent l'élément le plus visible.
export const CATEGORIES: Record<string, string> = {
  electronique: "#3f6f9f",
  livres: "#8a6a3f",
  mode: "#8f5078",
  maison: "#4d7f6a",
  epicerie: "#8f7f35",
  jouets: "#6a5fa3",
};

export const ROLES: Record<string, { label: string; color: string }> = {
  preparateur: { label: "Préparateur", color: "#ffb38a" },
  technicien: { label: "Technicien", color: "#ff8a8a" },
  qualite: { label: "Contrôle qualité", color: "#8ae0d0" },
  operateur: { label: "Opérateur d'emballage", color: "#ffd9a0" },
  superviseur: { label: "Superviseur", color: "#d0c0ff" },
};

export const ORDER_STEPS = ["recue", "attribuee", "prelevee", "emballee", "chargee", "expediee"];
export const ORDER_LABELS: Record<string, string> = {
  attente_stock: "Attend le stock",
  recue: "Reçue",
  attribuee: "Attribuée",
  prelevee: "Prélevée",
  emballee: "Emballée",
  chargee: "Chargée",
  expediee: "Expédiée",
};

export const ALLOCATIONS: Record<string, string> = {
  fifo: "FIFO (central)",
  nearest: "Au plus proche (central)",
  hungarian: "Hongrois optimal (central)",
  cnp: "Contract Net (négocié)",
  batch_auction: "Enchères groupées (négocié)",
  human_dispatcher: "Dispatcher humain simulé",
  manual: "Manuelle : vous décidez",
};
export const PLANNINGS: Record<string, string> = {
  reactive: "Réactif (chacun pour soi)",
  negotiation: "Réactif + négociation",
  cooperative: "Coopératif (réservations)",
};
export const ENERGIES: Record<string, string> = {
  threshold: "Seuil fixe à 20 %",
  opportunistic: "Opportuniste",
  predictive: "Prédictive",
  rl: "Apprise (Q-Learning)",
};
export const MODES: Record<string, string> = { manual: "Manuel", hybrid: "Hybride", robots: "Robotisé" };

export const SCENARIOS: Record<string, string> = {
  journee_type: "Journée type",
  black_friday: "Black Friday",
  pic_energie: "Pic et énergie",
  arrivee_massive: "Arrivée massive",
  panne_robot: "Panne de robot",
  panne_serveur_central: "Panne du serveur central",
  reseau_degrade: "Réseau dégradé",
  allee_bloquee: "Allée bloquée",
  nuit_heures_creuses: "Nuit, heures creuses",
  manuel_vs_hybride_vs_robots: "Manuel, hybride, robotisé",
  defiez_ia: "Défiez l'IA",
  interblocage: "Interblocage",
};

// Performatives FIPA-ACL : sens en clair, pour lire l'inspecteur sans connaître la norme.
export const ACTS: Record<string, { label: string; color: string }> = {
  CFP: { label: "appel d'offres", color: "#338ced" },
  PROPOSE: { label: "proposition", color: "#9887ef" },
  ACCEPT_PROPOSAL: { label: "offre acceptée", color: "#22c06a" },
  REJECT_PROPOSAL: { label: "offre rejetée", color: "#8b98a9" },
  REQUEST: { label: "demande", color: "#f08030" },
  AGREE: { label: "accord", color: "#22c06a" },
  REFUSE: { label: "refus", color: "#e5484d" },
  INFORM: { label: "information", color: "#8b98a9" },
  QUERY_IF: { label: "question", color: "#fbd015" },
  CANCEL: { label: "annulation", color: "#e5484d" },
  FAILURE: { label: "échec", color: "#e5484d" },
};

export const EVENT_COLORS: Record<string, string> = {
  panne: "#e5484d",
  conflit: "#ffffff",
  recharge: "#fbd015",
  camion: "#9887ef",
  commande: "#338ced",
  tache: "#22c06a",
  qualite: "#8ae0d0",
  serveur: "#e5484d",
  securite: "#e5484d",
  maintenance: "#ff8a8a",
};

export const num = (color: string): number => parseInt(color.slice(1), 16);

export const batteryColor = (soc: number): string => (soc > 50 ? "#22c06a" : soc > 22 ? "#fbb315" : "#e5484d");

export const fr = (value: number, digits = 0): string =>
  value.toLocaleString("fr-FR", { minimumFractionDigits: digits, maximumFractionDigits: digits });

/** Noms courts des simulations affichées côte à côte, d'après le titre du premier plan. */
export function sideNames(titles: string[]): string[] {
  if (titles.length < 2) return ["RoboHive"];
  if (titles[0] === "Vous") return ["Vous", "IA"];
  return [titles[0].startsWith("Référence") ? "Référence" : titles[0].replace("Serveur central", "Central"), "RoboHive"];
}
