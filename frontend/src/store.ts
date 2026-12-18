// Connexion au serveur et état partagé.
// Le plan est redessiné à chaque image ; les panneaux React seulement 4 fois par seconde, pour rester fluides.

import { useSyncExternalStore } from "react";
import type { Fast, Meta, SessionInfo, Slow, StaticWorld, World } from "./types";

export interface Display {
  paths: boolean;
  reservations: boolean;
  auctions: boolean;
  bubbles: boolean;
  heat: boolean;
}

interface State {
  connected: boolean;
  worlds: World[];
  session: SessionInfo | null;
  meta: Meta | null;
  error: string;
  selected: string | null; // robot sélectionné
  follow: boolean;
  narration: boolean;
  side: boolean; // panneaux de droite visibles (en écran partagé, masqués pour agrandir les plans)
  pickedTask: number | null; // Défiez l'IA : mission choisie, en attente d'un robot
  display: Display;
}

export const state: State = {
  connected: false,
  worlds: [],
  session: null,
  meta: null,
  error: "",
  selected: null,
  follow: false,
  narration: false,
  side: false,
  pickedTask: null,
  display: { paths: true, reservations: true, auctions: true, bubbles: false, heat: false },
};

const uiListeners = new Set<() => void>();
const frameListeners = new Set<() => void>();
let version = 0;
let lastUi = 0;
let socket: WebSocket | null = null;
let errorTimer = 0;

function refreshUi(): void {
  version += 1;
  lastUi = performance.now();
  uiListeners.forEach((f) => f());
}

/** S'abonne aux images (utilisé par le plan). */
export function onFrame(listener: () => void): () => void {
  frameListeners.add(listener);
  return () => frameListeners.delete(listener);
}

/** Donne l'état aux composants React et les redessine quand il change. */
export function useStore(): State {
  useSyncExternalStore(
    (f) => {
      uiListeners.add(f);
      return () => uiListeners.delete(f);
    },
    () => version,
  );
  return state;
}

/** Modifie l'état local de l'interface (sélection, affichage...). */
export function update(changes: Partial<State>): void {
  Object.assign(state, changes);
  refreshUi();
  frameListeners.forEach((f) => f());
}

export function showError(text: string): void {
  window.clearTimeout(errorTimer);
  update({ error: text });
  errorTimer = window.setTimeout(() => update({ error: "" }), 5000);
}

/** Envoie un ordre au serveur. */
export function send(command: Record<string, unknown>): void {
  if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(command));
  else showError("Serveur injoignable : relancer « make demo »");
}

/** Mode narration : au ralenti, avec les intentions de tous les robots à l'écran. */
export function toggleNarration(): void {
  if (!state.narration) send({ type: "time", speed: 0.5 });
  update({ narration: !state.narration });
}

type Message =
  | { type: "init"; worlds: StaticWorld[]; session: SessionInfo }
  | { type: "frame"; worlds: { fast: Fast; slow?: Slow }[]; session: SessionInfo }
  | { type: "error"; text: string };

let statics: StaticWorld[] = [];

function receive(message: Message): void {
  if (message.type === "error") {
    showError(message.text);
    return;
  }
  if (message.type === "init") {
    // Nouvelle scène : l'image complète qui suit reconstruira les mondes.
    statics = message.worlds;
    state.worlds = [];
    state.session = message.session;
    state.pickedTask = null;
    return;
  }
  const previous = state.session;
  if (state.worlds.length !== message.worlds.length) {
    if (!message.worlds.every((w) => w.slow)) return;
    state.worlds = message.worlds.map((w, i) => ({ info: statics[i], fast: w.fast, slow: w.slow! }));
  } else {
    message.worlds.forEach((w, i) => {
      state.worlds[i].fast = w.fast;
      if (w.slow) state.worlds[i].slow = w.slow;
    });
  }
  state.session = message.session;
  frameListeners.forEach((f) => f());
  const changed = previous?.paused !== message.session.paused || previous?.version !== message.session.version;
  if (changed || message.worlds[0]?.slow || performance.now() - lastUi > 250) refreshUi();
}

export async function loadMeta(): Promise<void> {
  const response = await fetch("/api/meta");
  if (response.ok) update({ meta: await response.json() });
}

/** Ouvre la connexion et la rétablit automatiquement si le serveur redémarre. */
export function connect(): void {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  socket = new WebSocket(`${scheme}://${location.host}/ws`);
  socket.onopen = () => {
    update({ connected: true });
    loadMeta().catch(() => undefined);
  };
  socket.onmessage = (event) => receive(JSON.parse(event.data));
  socket.onclose = () => {
    update({ connected: false });
    window.setTimeout(connect, 1500);
  };
}
