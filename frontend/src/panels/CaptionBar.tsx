// Bandeau sous le plan : la phrase du chapitre en cours, le dernier événement en mode narration,
// et le passage au chapitre suivant (bouton, touche Page suivante ou télécommande de présentation).

import { ChevronLeft, ChevronRight } from "lucide-react";
import { send, state, useStore } from "../store";

/** Change de chapitre ; hors chapitre, « suivant » lance le premier. */
export function moveChapter(step: 1 | -1): void {
  const count = state.meta?.chapters.length ?? 0;
  const index = (state.session?.chapter ?? (step > 0 ? -1 : 0)) + step;
  if (index >= 0 && index < count) send({ type: "chapter", index });
}

export function CaptionBar() {
  const { worlds, session, narration, meta } = useStore();
  const world = worlds.at(-1)!;
  const caption = session!.captions.filter((c) => c.tick <= world.fast.tick).at(-1);
  const spoken = narration ? world.slow.events.at(-1) : undefined;
  const chapter = session!.chapter;
  if (!caption && !narration && chapter === null) return null;
  return (
    <div className="caption">
      {chapter !== null && (
        <button disabled={chapter === 0} onClick={() => moveChapter(-1)} title="Chapitre précédent (Page précédente)" aria-label="Chapitre précédent">
          <ChevronLeft size={18} />
        </button>
      )}
      <div aria-live="polite">
        {chapter !== null && (
          <small>
            {chapter + 1}/{meta?.chapters.length} · {meta?.chapters[chapter]?.title}
          </small>
        )}
        {caption && <p>{caption.text}</p>}
        {spoken && (
          <p className="caption-event">
            {spoken.clock} · {spoken.text}
          </p>
        )}
      </div>
      {chapter !== null && (
        <button disabled={chapter + 1 === meta?.chapters.length} onClick={() => moveChapter(1)} title="Chapitre suivant (Page suivante)" aria-label="Chapitre suivant">
          <ChevronRight size={18} />
        </button>
      )}
    </div>
  );
}
