# ADR 006 — SPADE : fenêtre bornée et passage réel par le serveur
**Contexte.** La simulation avance par pas, XMPP est asynchrone. De plus, SPADE livre en mémoire les messages entre agents d'un même processus, et son client refuse de s'authentifier sans chiffrement.
**Décision.** À chaque pas, on attend au plus 0,5 s les messages en vol. `SpadeBus` envoie par le client XMPP, donc à travers Prosody, en TLS. Les connexions sont lancées en parallèle.
**Conséquences.** Un test vérifie que les deux transports donnent exactement la même simulation. Un message tardif est lu au pas suivant ; un robot sans réponse reste sur place (repli sûr).
