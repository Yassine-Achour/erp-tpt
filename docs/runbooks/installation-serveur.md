# Installation d'un serveur DÉDIÉ à l'ERP (option future)

> Situation actuelle : l'ERP est sur le serveur partagé avec les sites. Suivre [installation-serveur-partage.md](installation-serveur-partage.md). Ce document sert pour un futur serveur dédié (avec `compose.caddy.yaml`) et pour les sections communes (§3 accès Storage Box, §6 premier démarrage).

À faire **d'abord pour staging**. La prod se fait ensuite, de la même façon, **par le gérant** : Claude n'a aucun accès à la prod.

## 1. Chez Hetzner (console web)
1. **Cloud → Nouveau serveur** : Ubuntu 24.04, emplacement Falkenstein ou Nuremberg.
   - prod : 4 vCPU / 8 Go ;
   - staging : 2 vCPU / 4 Go.
   Ajoutez votre clé SSH personnelle. Activez les **sauvegardes Hetzner** de la VM : c'est un filet en plus de restic.
2. **Firewall Hetzner** attaché au serveur : entrées 80 et 443 depuis partout, 22 depuis votre IP seulement.
3. **Storage Box** (BX11 suffit), **dans un autre emplacement** (ex. Helsinki). Créez deux sous-comptes :
   - `erp-prod` : lecture et écriture, pour le serveur prod uniquement ;
   - `staging-feed` : écriture pour la prod, lecture pour staging.
   Activez l'accès SSH/SFTP (port 23).
4. **DNS** : un enregistrement A `erp.<votre domaine>` vers l'IP prod, et `erp-staging.<domaine>` vers l'IP staging.

## 2. Sur le serveur (en root)
```bash
git clone https://github.com/<compte>/erp-tpt.git /opt/erp-tpt
ADMIN_IP=<votre IP> bash /opt/erp-tpt/scripts/server/bootstrap.sh
chown -R deploy:deploy /opt/erp-tpt
```

## 3. Secrets (jamais dans git)
```bash
cp /opt/erp-tpt/.env.example /opt/erp-tpt/.env && chmod 600 /opt/erp-tpt/.env && chown deploy /opt/erp-tpt/.env
nano /opt/erp-tpt/.env
```
- Mots de passe longs et aléatoires : `openssl rand -base64 32`.
- `ERP_ENV` vaut `prod` ou `staging`.
- `ODOO_DB_NAME` vaut **`tpt`** en prod et **`tpt_staging`** en staging. Ce nom sert de garde-fou au script d'anonymisation.
- `ODOO_WORKERS` : 4 en prod, 2 en staging.
- **SMTP obligatoire** : les codes de double authentification partent par e-mail tant que l'utilisateur n'a pas activé son application TOTP.

Mots de passe restic (à **noter aussi dans un coffre hors du serveur** : sans eux, les sauvegardes sont illisibles) :
```bash
openssl rand -base64 32 > /etc/erp-tpt/restic.pass          # prod seulement
openssl rand -base64 32 > /etc/erp-tpt/staging-feed.pass    # même valeur à copier sur staging
chmod 600 /etc/erp-tpt/*.pass
```
Accès SFTP à la Storage Box (clé SSH root → Storage Box), dans `/root/.ssh/config` :
```
Host storagebox
  HostName uXXXXX-subN.your-storagebox.de
  User uXXXXX-subN
  Port 23
  IdentityFile /root/.ssh/storagebox
```
- Sur **staging**, `RESTIC_REPOSITORY` pointe vers `staging-feed` et `RESTIC_PASSWORD_FILE` vers `staging-feed.pass`.
- Staging ne doit **jamais** recevoir `restic.pass`.

## 4. Runner GitHub (déploiement sans SSH entrant)
- Dans GitHub, ouvrez **Settings → Actions → Runners → New self-hosted runner** (Linux).
- Lancez les commandes indiquées **en tant que `deploy`**, avec le label `erp-staging` ou `erp-prod`. Installez-le comme service (`sudo ./svc.sh install deploy`).
- Dans **Settings → Environments**, réglez :
  - `production` : *Required reviewers* = le gérant, branche `main` uniquement ;
  - `staging` : branche `main` uniquement.

## 5. Planification des sauvegardes (prod)
```bash
cp /opt/erp-tpt/scripts/server/systemd/erp-*.{service,timer} /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now erp-backup.timer erp-weekly-check.timer
systemctl start erp-backup.service && journalctl -u erp-backup -n 30   # premier essai
```
Sur staging, rien à planifier. Pour rafraîchir la copie anonymisée : `bash /opt/erp-tpt/scripts/backup/restore.sh latest --anonymize`.

## 6. Premier démarrage
Le premier déploiement GitHub installe `tpt_base` dans une base neuve. Ensuite :
1. Connectez-vous avec `admin`, **changez son mot de passe** et activez sa 2FA.
2. Dans **Paramètres → Sociétés**, remplissez pour TPT et TPT Négoce : matricule fiscal, adresse, RNE, logo.
3. Dans **Paramètres → Langues**, ajoutez Français et mettez-le par défaut.
4. Dans **Paramètres → Utilisateurs**, créez les trois comptes. Pour chacun, choisissez un « Rôle TPT » et ses sociétés autorisées :

   | Compte | Rôle TPT | Sociétés autorisées |
   |---|---|---|
   | Gérant | Gérant | les deux |
   | Resp. finance | Responsable finance | les deux |
   | Resp. vente | Responsable vente | selon les besoins |
