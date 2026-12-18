// Réception : ce que le réseau de neurones a vu, ce qu'il en a conclu et avec quelle confiance (F10).

import { useEffect, useRef } from "react";
import { fr } from "../labels";
import { useStore } from "../store";

function Photo({ data }: { data: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const context = canvas.current?.getContext("2d");
    if (!context) return;
    const bytes = atob(data);
    const image = context.createImageData(28, 28);
    for (let i = 0; i < 784; i++) {
      const v = bytes.charCodeAt(i);
      image.data.set([v, v, v, 255], i * 4);
    }
    context.putImageData(image, 0, 0);
  }, [data]);
  return <canvas ref={canvas} width={28} height={28} aria-label="Photo de l'article" />;
}

export function ReceptionPanel() {
  const { worlds } = useStore();
  const { receptions, kpi } = worlds.at(-1)!.slow;
  return (
    <>
      <p className="lead">
        {kpi.controles_qualite} palettes envoyées au contrôle qualité, {kpi.palettes_mal_rangees} mal rangées
      </p>
      <ol className="receptions">
        {[...receptions].reverse().map((r) => (
          <li key={r.palette}>
            {r.image ? <Photo data={r.image} /> : <div className="barcode" aria-label="Code-barres" />}
            <div>
              <strong>{r.label}</strong>
              <p>
                {r.methode === "CNN" ? `Reconnu par le réseau à ${fr(r.confidence * 100)} %` : "Lu sur le code-barres"}
              </p>
              {r.methode === "CNN" && (
                <p className={r.correct ? "" : "wrong"}>{r.correct ? `Article réel : ${r.sku}` : `Erreur : c'était ${r.sku}`}</p>
              )}
              {r.methode === "CNN" && r.confidence < 0.8 && <p className="doubt">Doute : vérification par une personne</p>}
            </div>
          </li>
        ))}
      </ol>
      {!receptions.length && <p className="empty">Les articles apparaissent ici quand un camion est déchargé.</p>}
    </>
  );
}
