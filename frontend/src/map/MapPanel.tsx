// Cadre d'une vue de l'entrepôt : plan, titre, alertes et légende de narration.

import { Maximize } from "lucide-react";
import { useEffect, useRef } from "react";
import { onFrame, send, state, update, useStore } from "../store";
import { WarehouseView } from "./WarehouseView";

function pickRobot(index: number, id: string): void {
  // Défiez l'IA : si une mission est choisie, cliquer un robot la lui confie.
  if (state.session?.view === "challenge" && index === 0 && state.pickedTask !== null) {
    send({ type: "assign", task: state.pickedTask, robot: id });
    update({ pickedTask: null, selected: id });
    return;
  }
  update({ selected: state.selected === id ? null : id, follow: false });
}

export function MapPanel({ index }: { index: number }) {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<WarehouseView | null>(null);
  const { worlds, session, narration } = useStore();
  const world = worlds[index];

  useEffect(() => {
    const instance = new WarehouseView(host.current!, () => state.worlds[index], (id) => pickRobot(index, id));
    view.current = instance;
    instance.start().catch((error) => console.error("Affichage du plan impossible", error));
    const stop = onFrame(() => instance.refresh());
    return () => {
      stop();
      instance.destroy();
    };
  }, [index]);

  const fast = world?.fast;
  const caption = session?.captions.filter((c) => fast && c.tick <= fast.tick).at(-1);
  const spoken = narration && index === worlds.length - 1 ? world?.slow.events.at(-1) : undefined;
  return (
    <section className="map">
      <div className="map-frame">
        <div className="map-canvas" ref={host} />
      </div>
      {session?.view !== "single" && <h2 className="map-title">{world?.info.title}</h2>}
      <div className="map-alerts">
        {fast?.central_down && <span className="alert">Serveur central en panne</span>}
        {fast?.central_down && fast.initiator !== "commandes" && (
          <span className="alert good">{fast.initiator.split("@").at(-1)}, élu par les robots, reprend les enchères</span>
        )}
        {fast?.emergency && <span className="alert">Arrêt d'urgence : tous les robots sont immobilisés</span>}
        {fast && fast.loss > 0 && <span className="alert warn">Réseau : {Math.round(fast.loss * 100)} % de messages perdus</span>}
      </div>
      <button className="icon-button map-fit" title="Vue d'ensemble (double-clic sur le plan)" onClick={() => view.current?.reset()}>
        <Maximize size={16} />
      </button>
      {index === worlds.length - 1 && (caption || narration) && (
        <div className="caption" aria-live="polite">
          {caption && <p>{caption.text}</p>}
          {spoken && (
            <p className="caption-event">
              {spoken.clock} · {spoken.text}
            </p>
          )}
        </div>
      )}
    </section>
  );
}
