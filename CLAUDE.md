# erp-tpt — règles du projet

ERP Odoo **19.0 Community**, multi-société **TPT** et **TPT Négoce**. PixLab est l'activité impression 3D de TPT Négoce : c'est une équipe commerciale et un axe analytique, pas une société.
Architecture validée : `docs/00-architecture.md`. Avancement : `docs/phases/`.

Répondre en français, brièvement.

## Règles non négociables
- **Jamais d'accès à la base de production**, ni en SSH, ni par l'API. Travailler en local (Docker) ou sur staging, avec des données anonymisées (`scripts/backup/anonymize.sql`).
- **Aucune modification directe en production.** Tout passe par git → CI → staging (Docker local sur le PC) → prod. La prod n'est déployée que par le workflow `deploy.yml`, après approbation manuelle du gérant dans GitHub.
- **Ne pas inventer de logique comptable ou fiscale.** En cas de doute, l'écrire dans `docs/phases/*` sous « À valider par l'expert-comptable » et le signaler.
- **Aucun module payant** (Odoo Apps, Enterprise) sans accord écrit du gérant.
- Secrets uniquement dans `.env` (serveur, chmod 600) ou dans les secrets GitHub. Jamais dans git ni dans les logs. `.env.example` ne contient que des valeurs factices.
- Avancer par phases, une à la fois, avec validation du gérant entre chaque phase. Chaque phase a ses tests automatisés, sa documentation dans `docs/` et un résumé (ce qui est fait, ce qui reste à valider).

## Phases
1. Infra, Odoo, multi-société, sécurité, sauvegardes
2. Comptabilité tunisienne (`l10n_tn` + compléments validés par l'expert-comptable)
3. Migration depuis PROGIT Commercial (scripts testés sur staging)
4. Connecteurs : pixlab.tn (Express/Prisma), puis tptnegoce.tn (PHP/MariaDB)

Module de calcul du prix d'impression 3D (ancienne phase 5) : **abandonné par le gérant**. Ne rien faire sur cette partie et ne plus demander de formule.

## Stack
- Image `docker/Dockerfile` = `odoo:19.0-<date>` + modules OCA figés par commit (`docker/oca-repos.txt`) + `addons/` (modules maison).
- `compose.yaml` (commun) + `compose.dev.yaml` (local = staging) ou `compose.server.yaml` (prod sur le serveur PARTAGÉ avec les sites : nginx existant + certbot pour erp.tptnegoce.tn, Odoo sur 127.0.0.1, plafonds mémoire). `compose.caddy.yaml` : seulement pour un futur serveur dédié.
- Serveur prod : Hetzner CX23 159.69.25.234 (4 Go), partagé avec pixlab.tn et tptnegoce.tn. Installé et opéré par le gérant (`docs/runbooks/installation-serveur-partage.md`). Ne jamais rien proposer qui touche aux sites, à nginx (hors vhost erp), au pare-feu ou à SSH de ce serveur.
- `config/odoo.conf.tmpl` est rendu au démarrage à partir des variables d'environnement (`docker/render_config.py`).
- `tpt_base` : sociétés, rôles, sécurité, audit. `tpt_ui` : menu latéral + tableau de bord (page d'accueil) + aide intégrée + cachet/signature. `tpt_facturation` : timbre fiscal automatique (taxe l10n_tn « 1DT TF »), échéancier de paiement par facilité (traites, chèques, rappels). Un nouveau module maison doit aussi être ajouté à `scripts/dev/test.sh`, `.github/workflows/ci.yml` et `scripts/server/deploy.sh`. Ajouter une entrée de menu : liste `SIDEBAR` dans `addons/tpt_ui/models/tpt_ui.py`, et sa fiche d'aide dans `addons/tpt_ui/models/help_content.py` (un test l'exige). Aide : libellés de boutons Odoo exacts, rien sur la TVA/El Fatoora avant validation de la phase 2 (le timbre fiscal automatique a été demandé par le gérant le 16/12/2026 ; ses règles restent à valider par l'expert-comptable).
- Modules maison : préfixe `tpt_`, version `19.0.x.y.z`, licence LGPL-3, tests dans `tests/` (`TransactionCase`, tag `tpt`).
- API externe : **JSON-2 + clés API uniquement** (`/json/2/...`). Pas de XML-RPC ni de JSON-RPC. Un utilisateur technique par intégration, avec des droits minimaux.
- Synchronisation : événements (actions automatisées) + `queue_job` avec retry. Pas de polling.

## Odoo 19 : pièges
- `res.groups` : `user_ids` (et non `users`), `privilege_id` (`res.groups.privilege`).
- Contraintes SQL : `models.Constraint(...)` (et non `_sql_constraints`).
- `auditlog` enveloppe `create`/`write` des modèles audités (dont `account.move`) au chargement : dans le processus qui vient d'installer un module, ces surcharges ne sont pas appelées (tests compris). Garantir la logique aussi ailleurs (ex. `_post`).
- 2FA : `auth_totp_mail` + `ir.config_parameter` `auth_totp.policy = all_required`. Avec cette politique, l'API n'accepte que les clés API.
- Plan comptable : à l'installation de `account`, Odoo programme le plan générique (USD) sur la société sans pays. `tpt_base` le remplace par `l10n_tn` (`__init__.py`).
- `.env` : jamais de commentaire en fin de ligne (Compose le prend pour la valeur).

## Commandes
- Local : `cp .env.example .env`, puis `docker compose -f compose.yaml -f compose.dev.yaml up --build` → http://localhost:8069 (e-mails et codes 2FA : http://localhost:8025, Mailpit)
- Tests : `scripts/dev/test.sh` (crée une base jetable, installe `tpt_base,tpt_ui` et lance les tests tagués `tpt`).
- Ne jamais commiter `.env`, les dumps ni les sauvegardes.
