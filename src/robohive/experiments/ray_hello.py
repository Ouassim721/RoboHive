"""« Hello world » distribué : reprise de `cours/test_seq.py` et `cours/test_ray.py`.

[Cours Architectures — Ray Tasks] Même fonction, deux exécutions : l'une après l'autre, puis en parallèle.
`@ray.remote` transforme une fonction en tâche distante ; `.remote(i)` la lance sans attendre ; `ray.get`
attend les résultats. Huit tâches d'une seconde : environ 8 s en séquentiel contre un peu plus d'1 s avec Ray.
"""

from __future__ import annotations

import json
import time

import ray

from robohive.core.config import ROOT


def process_data(i: int) -> str:
    """Tâche du cours : une seconde de travail simulé."""
    time.sleep(1)
    return f"Hello de la tâche {i}"


def main() -> dict[str, float]:
    """Mesure les deux exécutions et enregistre le résultat."""
    start = time.perf_counter()
    sequential = [process_data(i) for i in range(8)]
    sequential_time = time.perf_counter() - start

    ray.init(num_cpus=8, include_dashboard=False, log_to_driver=False)
    remote = ray.remote(process_data)
    ray.get([remote.remote(i) for i in range(8)])  # échauffement : démarrage des processus, non mesuré
    start = time.perf_counter()
    parallel = ray.get([remote.remote(i) for i in range(8)])
    parallel_time = time.perf_counter() - start
    ray.shutdown()
    assert parallel == sequential
    result = {"sequentiel_s": round(sequential_time, 2), "ray_s": round(parallel_time, 2),
              "acceleration": round(sequential_time / parallel_time, 2)}
    (ROOT / "experiments" / "results" / "ray_hello.json").write_text(json.dumps(result), encoding="utf-8")
    return result


if __name__ == "__main__":
    print(main())
