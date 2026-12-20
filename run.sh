#!/bin/sh
# Page statique du défi 6h00 servie par nginx:alpine dans Docker. Rejouable : supprime puis recrée le conteneur.
# Le site est monté en lecture seule ; data.json est mis à jour à distance par maj.py (SSH).
# Mettre un reverse proxy (Caddy, Traefik, nginx…) devant pour le HTTPS, ou changer BIND.
#
# Variables (toutes facultatives) :
#   NOM       nom du conteneur          (défaut : defi-6h)
#   SITE_DIR  dossier du site           (défaut : ./site à côté de ce script)
#   CONF      fichier nginx             (défaut : ./nginx.conf à côté de ce script)
#   BIND      adresse d'écoute de l'hôte (défaut : 127.0.0.1)
#   PORT      port publié sur l'hôte    (défaut : 8080)
set -e
ICI=$(cd "$(dirname "$0")" && pwd)
NOM=${NOM:-defi-6h}
SITE_DIR=${SITE_DIR:-$ICI/site}
CONF=${CONF:-$ICI/nginx.conf}
BIND=${BIND:-127.0.0.1}
PORT=${PORT:-8080}

[ -f "$SITE_DIR/index.html" ] && [ -f "$CONF" ] || { echo "Manque $SITE_DIR/index.html ou $CONF"; exit 1; }

docker rm -f "$NOM" 2>/dev/null || true
docker run -d --name "$NOM" --restart unless-stopped \
  -p "$BIND:$PORT:80" \
  -v "$SITE_DIR:/usr/share/nginx/html:ro" \
  -v "$CONF:/etc/nginx/conf.d/default.conf:ro" \
  --read-only \
  --tmpfs /var/cache/nginx --tmpfs /var/run --tmpfs /tmp \
  --cap-drop ALL --cap-add CHOWN --cap-add SETUID --cap-add SETGID --cap-add NET_BIND_SERVICE \
  --security-opt no-new-privileges \
  --memory 64m --cpus 0.25 \
  --log-opt max-size=10m --log-opt max-file=3 \
  nginx:alpine
echo "En ligne sur http://$BIND:$PORT/"
