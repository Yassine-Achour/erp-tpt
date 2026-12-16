# Installation de l'ERP sur le serveur actuel (partagé avec les sites)

Serveur : Hetzner CX23, 159.69.25.234 (2 vCPU, 4 Go, 40 Go), Nuremberg. Il héberge déjà pixlab.tn et tptnegoce.tn.
Adresse de l'ERP : **https://erp.tptnegoce.tn**

**Ne commencez qu'après la validation en local** (Odoo testé sur votre PC). Ces étapes sont faites **par vous** : Claude n'a pas d'accès à ce serveur de production.
Durée : environ 1 heure. Aucune coupure des sites n'est prévue.

## 0. Avant de commencer
1. Dans la console Hetzner, ouvrez **Snapshots → Create snapshot**. C'est un retour arrière complet si quelque chose tourne mal.
2. Prévenez la session qui travaille sur pixlab.tn : pas de déploiement des sites pendant l'installation.

## 1. DNS
Chez le gestionnaire du domaine tptnegoce.tn, créez un enregistrement **A** : `erp` → `159.69.25.234`.
Vérification : `nslookup erp.tptnegoce.tn` doit renvoyer 159.69.25.234.

## 2. Préparation du serveur (non destructive)
```bash
git clone https://github.com/Yassine-Achour/erp-tpt.git /opt/erp-tpt
bash /opt/erp-tpt/scripts/server/bootstrap-shared.sh
chown -R deploy:deploy /opt/erp-tpt
```
Le script vérifie d'abord trois choses : les ports 8069 et 8072 sont libres, nginx tourne, et il reste au moins 8 Go de disque. **Il s'arrête sans rien modifier** si l'une d'elles échoue. Il s'arrête aussi s'il reste moins de 12 Go de disque ou moins de 2,5 Go de mémoire libre (dans ce cas, passez d'abord en 8 Go). Ensuite, il ajoute Docker (un Docker déjà présent n'est ni modifié ni redémarré), restic, msmtp (sans remplacer le sendmail utilisé par les sites), un swap de 4 Go et l'utilisateur `deploy`. Il ne touche ni à nginx, ni au pare-feu, ni à SSH, ni aux bases des sites.

## 3. Secrets (jamais dans git)
```bash
cd /opt/erp-tpt
cp .env.example .env && chmod 600 .env && chown deploy .env
nano .env
```
Valeurs pour ce serveur :
- `ERP_ENV=prod`
- `ERP_DOMAIN=erp.tptnegoce.tn`
- `ODOO_DB_NAME=tpt`
- `ODOO_WORKERS=2` et `ODOO_MAX_CRON_THREADS=1` : réglages pour 4 Go de RAM.
- `POSTGRES_PASSWORD` et `ODOO_ADMIN_PASSWD` : générés avec `openssl rand -base64 32`.
- SMTP : `EMAIL_FROM=contact@tptnegoce.tn`, `SMTP_SERVER=smtp.mail.ovh.net`, `SMTP_PORT=587`, `SMTP_SSL=True`, `SMTP_USER=contact@tptnegoce.tn`, et le mot de passe de cette boîte mail dans `SMTP_PASSWORD`.

Mots de passe des sauvegardes. **Copiez-les aussi dans votre gestionnaire de mots de passe** : sans eux, les sauvegardes sont illisibles.
```bash
openssl rand -base64 32 > /etc/erp-tpt/restic.pass
openssl rand -base64 32 > /etc/erp-tpt/staging-feed.pass
chmod 600 /etc/erp-tpt/*.pass
```

## 4. Stockage des sauvegardes hors du serveur
Une sauvegarde rangée sur le même disque ne protège pas d'une panne du serveur. Il faut donc une **Storage Box Hetzner** (BX11), dans un autre emplacement (ex. Helsinki). Vous la commandez dans la console Hetzner.
Ensuite :
- créez une clé `ssh-keygen -t ed25519 -f /root/.ssh/storagebox -N ""` et ajoutez sa partie publique dans la Storage Box ;
- configurez `/root/.ssh/config` : voir [installation-serveur.md](installation-serveur.md) §3.

## 5. nginx + HTTPS pour erp.tptnegoce.tn (fichier séparé, les sites ne sont pas touchés)
```bash
cp /opt/erp-tpt/config/nginx-erp.conf /etc/nginx/sites-available/erp.tptnegoce.tn
ln -s /etc/nginx/sites-available/erp.tptnegoce.tn /etc/nginx/sites-enabled/
nginx -t && systemctl reload nginx          # reload : aucune coupure
certbot --nginx -d erp.tptnegoce.tn         # ajoute le HTTPS à ce seul site
```
Si `nginx -t` affiche une erreur, **ne rechargez pas**. Supprimez le lien et envoyez-moi le message.

## 6. Runner GitHub (déploiement sans ouvrir SSH à GitHub)
1. Sur GitHub, dans le dépôt, ouvrez **Settings → Actions → Runners → New self-hosted runner** (Linux x64).
2. Exécutez les commandes affichées **en tant que deploy** (`su - deploy`), avec le label `erp-prod`.
3. Installez le runner comme service : `sudo ./svc.sh install deploy && sudo ./svc.sh start`.
4. Dans **Settings → Environments → New environment** `production`, réglez *Required reviewers* = vous, et *Deployment branches* = `main`.
5. Dans **Settings → Branches**, protégez `main` : pull request obligatoire, CI verte.

## 7. Premier déploiement
Sur GitHub, ouvrez **Actions → Déploiement**. Plusieurs déploiements attendent depuis les derniers envois : **annulez les anciens** (« Cancel workflow ») et **approuvez seulement le plus récent**. Cela :
- installe Odoo ;
- crée les deux sociétés ;
- vérifie que https://erp.tptnegoce.tn répond.

Ensuite, faites la configuration initiale décrite dans [installation-serveur.md](installation-serveur.md) §6 : mot de passe et 2FA de l'admin, données des sociétés, français, comptes utilisateurs.

## 8. Sauvegardes automatiques
```bash
cp /opt/erp-tpt/scripts/server/systemd/erp-*.{service,timer} /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now erp-backup.timer erp-weekly-check.timer
systemctl start erp-backup.service && journalctl -u erp-backup -n 30
```

## Surveillance pendant la période d'essai (4 Go)
Une fois par jour la première semaine, puis une fois par semaine :
```bash
free -h                                    # « available » doit rester > 500 Mo
docker stats --no-stream                   # mémoire de l'ERP
journalctl -k | grep -i "out of memory"    # doit être vide
```
**Il faudra passer en 8 Go** (console Hetzner → Rescale → CX33, environ 2 minutes de coupure) dans trois cas :
- des « out of memory » apparaissent ;
- le swap est utilisé en continu ;
- les sites ralentissent.

## Retour arrière
- **Désactiver l'ERP sans toucher aux sites :** `cd /opt/erp-tpt && docker compose -f compose.yaml -f compose.server.yaml down`, puis supprimez le lien nginx `erp.tptnegoce.tn` et rechargez nginx.
- **Retour complet du serveur :** restaurez le snapshot de l'étape 0.
