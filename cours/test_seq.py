import time

def process_data(i):
    print(f"Début tâche {i}...")
    time.sleep(1) 
    print(f"Fin tâche {i}.")
    return f"Hello de la tâche {i}"


start_time = time.time()

results = []
for i in range(8):
    results.append(process_data(i))

end_time = time.time()

print(f"Résultats: {results}")
print(f"Temps total : {end_time - start_time:.2f} secondes")