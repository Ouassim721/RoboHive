// Forme des messages envoyés par le serveur (voir src/robohive/api/snapshot.py).

export type Cell = [number, number];

export interface Cargo {
  kind: "palette" | "articles" | "colis";
  category: string | null;
  n: number;
}

export interface Robot {
  id: string;
  x: number;
  y: number;
  state: string;
  soc: number;
  say: string;
  cargo: Cargo | null;
  path: Cell[];
  safety: string;
  working: boolean;
  blocked_by: string | null;
  task: string | null;
  free: boolean;
}

export interface Human {
  id: string;
  role: string;
  x: number;
  y: number;
  say: string;
  walking: boolean;
  fatigue: number;
  cargo: Cargo | null;
}

export interface Auction {
  id: string;
  task: number;
  label: string;
  cell: Cell;
  tick: number;
  bids: Record<string, number>;
  refusals: Record<string, string>;
  winner: string | null;
  status: string;
}

export interface Fast {
  tick: number;
  clock: string;
  hour: number;
  ended: boolean;
  robots: Robot[];
  humans: Human[];
  trucks: {
    in: ({ dock: number; name: string; left: number; total: number } | null)[];
    waiting: number;
    next_in: number | null;
    out: { dock: number; name: string; present: boolean; parcels: number; leaves_in: number }[];
  };
  pallets: { cell: Cell; category: string }[];
  reserved: [number, number, number, string][];
  spills: Cell[];
  auctions: Auction[];
  negotiations: { a: string; b: string; text: string; tick: number }[];
  stations: { id: string; cells: Cell[]; online: boolean; busy: number; queue: string[] }[];
  packing: { id: string; cell: Cell; waiting: number; current: number | null; output: number; human: boolean }[];
  central_down: boolean;
  initiator: string;
  emergency: boolean;
  loss: number;
  strategy: { allocation: string; planning: string; energy: string; mode: string };
}

export interface Order {
  id: number;
  status: string;
  priority: string;
  robot: string | null;
  units: number;
  lines: number;
  station: number | null;
  late: boolean;
  deadline: string;
  left: number;
}

export interface OpenTask {
  id: number;
  label: string;
  kind: string;
  cell: Cell;
  end: Cell;
  units: number;
  left: number;
}

export interface AclMessage {
  id: number;
  tick: number;
  act: string;
  from: string;
  to: string;
  topic: string;
  content: Record<string, unknown>;
  conversation: string;
}

export interface SeriesPoint {
  hour: number;
  available: number;
  working: number;
  charging: number;
  broken: number;
  soc: number;
  open_tasks: number;
  packed: number;
  demand: number;
}

export interface Reception {
  tick: number;
  palette: number;
  sku: string;
  categorie: string;
  label: string;
  confidence: number;
  methode: string;
  correct: boolean;
  image: string | null;
}

export interface RobotDetail {
  beliefs: Record<string, unknown>;
  desires: string[];
  queue: string[];
  soc_history: [number, number][];
  distance_km: number;
  tasks_done: number;
  charge: string | null;
}

export type Kpi = Record<string, number> & { par_performative?: Record<string, number> };

export interface Slow {
  fill: number[];
  reserved_stock: number[];
  orders: Order[];
  tasks: OpenTask[];
  open_count: number;
  events: { id: number; clock: string; tick: number; kind: string; text: string }[];
  messages: AclMessage[];
  kpi: Kpi;
  series: SeriesPoint[];
  heat: [number, number, number][];
  receptions: Reception[];
  details: Record<string, RobotDetail>;
  demand_ratio: number;
  peak: [number, number];
}

export interface StaticWorld {
  title: string;
  scenario: string;
  description: string;
  seed: number;
  start_hour: number;
  duration_hours: number;
  tick_seconds: number;
  halo: [number, number];
  forecast: number[];
  forecast_model: string;
  staffing: { hour: number; commandes_par_heure: number; operateurs: number; preparateurs: number }[];
  layout: {
    name: string;
    width: number;
    height: number;
    rows: string[];
    shelves: { id: string; cell: Cell; category: string; sku: string; capacity: number }[];
    categories: Record<string, string>;
  };
}

export interface SessionInfo {
  view: "single" | "split" | "challenge";
  paused: boolean;
  speed: number;
  version: number;
  chapter: number | null;
  captions: { tick: number; text: string }[];
  finished: boolean;
  replay: { name: string; position: number } | null;
}

export interface World {
  info: StaticWorld;
  fast: Fast;
  slow: Slow;
}

export interface Meta {
  figures: { file: string; title: string }[];
  scenarios: { name: string; description: string }[];
  replays: string[];
  chapters: { title: string; minutes: number | null; notes: string; tab: string | null }[];
}
