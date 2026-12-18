import time
import ray

ray.init() 

@ray.remote
def process_data(i):
    print(f"Début tâche {i}...")
    time.sleep(1)
    print(f"Fin tâche {i}.")
    return f"Hello de la tâche {i}"

start_time = time.time()

futures = []
for i in range(8):
    futures.append(process_data.remote(i))

results = ray.get(futures)
end_time = time.time()

print(f"Résultats: {results}")
print(f"Temps total : {end_time - start_time:.2f} secondes")