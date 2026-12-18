-- Serveur XMPP local pour les agents SPADE (démonstration uniquement).
-- Les échanges sont chiffrés avec le certificat auto-signé « localhost » fourni par l'image.
-- L'enregistrement libre des comptes n'est acceptable que parce que le port n'est publié que
-- sur 127.0.0.1 (voir docker-compose.yml).
modules_enabled = { "disco"; "roster"; "saslauth"; "tls"; "register"; "ping"; }
allow_registration = true
c2s_require_encryption = true
authentication = "internal_hashed"
certificates = "certs"
-- Beaucoup de petits messages : pas de limitation de débit en local.
limits = { }
log = { info = "*console" }
VirtualHost "localhost"
    ssl = { key = "/etc/prosody/certs/localhost.key"; certificate = "/etc/prosody/certs/localhost.crt"; }
