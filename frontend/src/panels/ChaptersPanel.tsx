// Scénario de soutenance : un bouton par chapitre, avec l'aide-mémoire de l'orateur.

import { send, useStore } from "../store";

export function ChaptersPanel() {
  const { meta, session } = useStore();
  return (
    <>
      <p className="lead">Chaque chapitre prépare la bonne scène, à la bonne heure et à la bonne vitesse.</p>
      <ol className="chapters">
        {meta?.chapters.map((chapter, index) => (
          <li key={chapter.title} className={session!.chapter === index ? "current" : ""}>
            <div className="row">
              <strong className="grow">
                {index + 1}. {chapter.title}
              </strong>
              {chapter.minutes && <small>{chapter.minutes.toLocaleString("fr-FR")} min</small>}
              <button onClick={() => send({ type: "chapter", index })}>{session!.chapter === index ? "Rejouer" : "Lancer"}</button>
            </div>
            <p>{chapter.notes}</p>
          </li>
        ))}
      </ol>
    </>
  );
}
