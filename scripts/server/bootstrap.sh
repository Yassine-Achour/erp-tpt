#!/usr/bin/env bash
# Préparation d'une VM Hetzner Ubuntu 24.04 neuve (staging ou prod).
# À lancer UNE fois, en root, par le gérant (ou sur staging par Claude) :
#   ADMIN_IP=<votre IP publique> bash bootstrap.sh
# Effets : utilisateur « deploy », SSH par clé uniquement, pare-feu, mises à jour de sécurité
# automatiques, fail2ban, Docker, restic, dossiers /opt/erp-tpt et /etc/erp-tpt.
set -euo pipefail

: "${ADMIN_IP:?ADMIN_IP requis (IP autorisée en SSH)}"
DEPLOY_PUBKEY=${DEPLOY_PUBKEY:-}   # optionnel : le déploiement passe par un runner GitHub auto-hébergé

[ "$(id -u)" -eq 0 ] || { echo "À lancer en root" >&2; exit 1; }

export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get -y -q upgrade
apt-get -y -q install ca-certificates curl gnupg ufw fail2ban unattended-upgrades restic jq msmtp-mta

# --- Mises à jour de sécurité automatiques
dpkg-reconfigure -f noninteractive unattended-upgrades

# --- Utilisateur de déploiement (pas de mot de passe, clé uniquement)
id deploy >/dev/null 2>&1 || adduser --disabled-password --gecos "" deploy
install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
if [ -n "$DEPLOY_PUBKEY" ]; then
  grep -qxF "$DEPLOY_PUBKEY" /home/deploy/.ssh/authorized_keys 2>/dev/null \
    || echo "$DEPLOY_PUBKEY" >> /home/deploy/.ssh/authorized_keys
  chown deploy:deploy /home/deploy/.ssh/authorized_keys
  chmod 600 /home/deploy/.ssh/authorized_keys
fi
# Le runner (utilisateur deploy) peut lancer la sauvegarde avant déploiement, et rien d'autre en root
echo "deploy ALL=(root) NOPASSWD: /opt/erp-tpt/scripts/backup/backup.sh" > /etc/sudoers.d/erp-deploy
chmod 440 /etc/sudoers.d/erp-deploy

# --- SSH : clés uniquement, pas de root par mot de passe
cat > /etc/ssh/sshd_config.d/10-erp-hardening.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin prohibit-password
X11Forwarding no
MaxAuthTries 3
EOF
systemctl reload ssh

# --- Pare-feu : 80/443 pour tous, SSH seulement depuis ADMIN_IP.
# Le déploiement passe par un runner GitHub auto-hébergé (connexion sortante) : pas de SSH entrant pour GitHub.
ufw default deny incoming
ufw default allow outgoing
ufw allow 80/tcp
ufw allow 443/tcp
ufw allow from "$ADMIN_IP" to any port 22 proto tcp
ufw --force enable
# Docker contourne ufw pour les ports publiés : seuls 80/443 (Caddy) sont publiés, Odoo et PostgreSQL non.

# --- fail2ban (SSH)
systemctl enable --now fail2ban

# --- Docker (dépôt officiel)
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
  > /etc/apt/sources.list.d/docker.list
apt-get update -q
apt-get -y -q install docker-ce docker-ce-cli containerd.io docker-compose-plugin
usermod -aG docker deploy

# --- Dossiers
install -d -m 750 -o deploy -g deploy /opt/erp-tpt
install -d -m 700 -o root -g root /etc/erp-tpt
echo "Terminé. Étapes suivantes : docs/runbooks/installation-serveur.md (§ .env, restic, timers)."
