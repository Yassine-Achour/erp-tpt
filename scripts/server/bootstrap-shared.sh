#!/usr/bin/env bash
# Préparation du serveur PARTAGÉ existant (pixlab.tn + tptnegoce.tn) pour accueillir l'ERP.
# À lancer UNE fois, en root, par le gérant :  bash bootstrap-shared.sh
#
# Conçu pour ne RIEN casser sur les sites :
# - ne touche ni à nginx, ni au pare-feu, ni à SSH, ni aux bases existantes ;
# - n'arrête et ne redémarre aucun service existant ;
# - s'arrête AVANT toute modification si une vérification échoue.
# - ne redémarre pas un Docker déjà installé ; s'arrête si la mémoire ou le disque manquent.
# Docker ajoute ses propres règles iptables à son installation ; l'ERP n'écoute que sur 127.0.0.1
# (compose.server.yaml) et la base n'est pas publiée : rien de nouveau n'est exposé sur Internet.
# Ce qu'il ajoute : Docker (si absent), restic, msmtp, swap de 4 Go (si aucun swap),
# l'utilisateur « deploy », les dossiers /opt/erp-tpt et /etc/erp-tpt.
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "À lancer en root" >&2; exit 1; }

echo "== Vérifications (aucune modification à ce stade)"
. /etc/os-release
echo "Système : $PRETTY_NAME"
free -h
df -h /
for port in 8069 8072; do
  if ss -ltn "( sport = :$port )" | grep -q LISTEN; then
    echo "ARRÊT : le port $port est déjà utilisé sur ce serveur." >&2; exit 1
  fi
done
systemctl is-active --quiet nginx || { echo "ARRÊT : nginx n'est pas actif (attendu sur ce serveur)." >&2; exit 1; }
AVAIL_GB=$(df -BG --output=avail / | tail -1 | tr -dc '0-9')
# 12 Go : image Odoo (~4 Go) + swap (4 Go) + données et marge, sans remplir le disque des sites.
[ "$AVAIL_GB" -ge 12 ] || { echo "ARRÊT : moins de 12 Go libres sur le disque ($AVAIL_GB Go)." >&2; exit 1; }
# Mémoire : l'ERP peut prendre jusqu'à ~2,4 Go. Si les sites laissent moins de 2,5 Go libres,
# on s'arrête : passer d'abord en 8 Go (Rescale CX33) pour ne pas ralentir pixlab.tn et tptnegoce.tn.
MEM_AVAIL_MB=$(awk '/^MemAvailable:/ {print int($2/1024)}' /proc/meminfo)
if [ "$MEM_AVAIL_MB" -lt 2500 ] && [ "${FORCE_LOW_MEMORY:-0}" != "1" ]; then
  echo "ARRÊT : seulement $MEM_AVAIL_MB Mo de mémoire disponible. Passez le serveur en 8 Go avant d'installer l'ERP." >&2
  exit 1
fi
echo "Mémoire disponible : $MEM_AVAIL_MB Mo"
echo "Vérifications OK"

echo "== Paquets (ajouts uniquement)"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
# « msmtp » seul (et non msmtp-mta) : ne remplace pas le sendmail du serveur, utilisé par les sites.
apt-get -y -q install --no-upgrade ca-certificates curl gnupg restic jq msmtp

DOCKER_FRESH=0
if ! command -v docker >/dev/null 2>&1; then
  echo "== Installation de Docker (dépôt officiel)"
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -q
  apt-get -y -q install docker-ce docker-ce-cli containerd.io docker-compose-plugin
  DOCKER_FRESH=1
else
  echo "Docker déjà présent : $(docker --version)"
fi
# Journaux Docker plafonnés (protège le disque de 40 Go). Seulement sur un Docker tout neuf :
# un Docker déjà présent n'est ni modifié ni redémarré (ses conteneurs continuent de tourner).
# Les journaux de l'ERP sont de toute façon plafonnés dans compose.server.yaml.
if [ "$DOCKER_FRESH" = "1" ] && [ ! -f /etc/docker/daemon.json ]; then
  printf '{\n  "log-driver": "json-file",\n  "log-opts": {"max-size": "20m", "max-file": "5"}\n}\n' > /etc/docker/daemon.json
  systemctl restart docker
fi

echo "== Swap (filet de sécurité mémoire, seulement s'il n'y en a pas)"
if [ "$(swapon --show --noheadings | wc -l)" -eq 0 ]; then
  fallocate -l 4G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile >/dev/null
  swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
  sysctl -w vm.swappiness=10 >/dev/null
  echo 'vm.swappiness=10' > /etc/sysctl.d/90-erp-swap.conf
  echo "Swap de 4 Go créé"
else
  echo "Swap déjà présent :"; swapon --show
fi

echo "== Utilisateur de déploiement et dossiers"
id deploy >/dev/null 2>&1 || adduser --disabled-password --gecos "" deploy
usermod -aG docker deploy
echo "deploy ALL=(root) NOPASSWD: /opt/erp-tpt/scripts/backup/backup.sh" > /etc/sudoers.d/erp-deploy
chmod 440 /etc/sudoers.d/erp-deploy
visudo -cf /etc/sudoers.d/erp-deploy >/dev/null
install -d -m 750 -o deploy -g deploy /opt/erp-tpt
install -d -m 700 -o root -g root /etc/erp-tpt

echo "== État de la sécurité existante (information seulement, rien n'est modifié)"
ufw status 2>/dev/null | head -5 || echo "ufw absent"
sshd -T 2>/dev/null | grep -E '^(passwordauthentication|permitrootlogin) ' || true
echo
echo "Terminé. Suite : docs/runbooks/installation-serveur-partage.md, étape 3."
