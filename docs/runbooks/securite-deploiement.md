# Sécurité et déploiement

## Chemin d'un changement
```
PC (Docker) → branche + pull request → CI (lint + tests Odoo) → merge sur main
  → image ghcr.io/<compte>/erp-tpt:<commit>
  → déploiement STAGING automatique
  → déploiement PROD après approbation du gérant (GitHub, environnement « production »)
     (sauvegarde juste avant, mise à jour des modules, contrôle /web/health)
```
- Personne ne modifie la prod à la main.
- Pour revenir en arrière : relancer le déploiement d'un commit précédent. Si une migration de données a mal tourné : restaurer la sauvegarde prise juste avant.

## Protections en place

| Risque | Protection |
|---|---|
| Vol de mot de passe | 2FA obligatoire pour tous (`auth_totp.policy = all_required`), mots de passe d'au moins 12 caractères |
| Accès API avec un mot de passe | Avec la 2FA imposée, Odoo n'accepte plus que des **clés API** |
| Création ou suppression de base via le web | `list_db = False` + `/web/database/*` bloqué par nginx |
| Anciennes API (XML-RPC, JSON-RPC) | Bloquées par nginx ; seule l'API JSON-2 (`/json/2/`) est ouverte |
| Écoute réseau | HTTPS uniquement (certbot sur nginx), en-tête HSTS |
| Ports exposés | Aucun nouveau port : nginx (déjà en place) relaie erp.tptnegoce.tn vers Odoo, qui écoute seulement sur 127.0.0.1. PostgreSQL de l'ERP n'est pas publié |
| SSH | Réglage existant du serveur des sites, non modifié par l'ERP. `bootstrap-shared.sh` affiche son état : à durcir si les mots de passe SSH sont autorisés |
| Correctifs système | Réglage existant du serveur (à vérifier : `unattended-upgrades`) |
| Secrets | `.env` (chmod 600) et `/etc/erp-tpt/*.pass` sur le serveur, secrets GitHub. Jamais dans git (vérifié par la CI) |
| Traçabilité | OCA `auditlog` : utilisateurs, droits, sociétés, paramètres (sans les valeurs), contacts, articles, taxes, plan comptable, factures, comptes bancaires. Connexions : `res.users.log` + journal d'accès nginx (`/var/log/nginx/erp.tptnegoce.tn.access.log`) |

## Point d'attention : le runner GitHub
- L'utilisateur `deploy`, qui fait tourner le runner, est dans le groupe `docker`. En pratique, il a donc **les droits root** sur le serveur.
- Concrètement, quiconque peut lancer un workflow sur `main` peut agir sur le serveur.
- Réglages GitHub **obligatoires** :
  - dépôt **privé** ;
  - branche `main` protégée : pull request obligatoire, CI verte, pas de force-push ;
  - environnement `production` avec approbation du gérant ;
  - 2FA sur votre compte GitHub.
- Les pull requests passent par la CI sur les serveurs de GitHub, jamais sur vos serveurs.

## Utilisateurs techniques (phase 4)
- Un utilisateur par site (`api-pixlab`, `api-tptnegoce`), dans le seul groupe « Intégration site web (technique) ». Les droits sont ajoutés modèle par modèle en phase 4.
- Clé API créée par le gérant, avec une durée limitée. Elle est copiée directement dans le `.env` du serveur du site, jamais dans le code du site ni dans le navigateur.

## Serveur partagé avec les sites (décision du 15/12/2026)
L'ERP tourne sur le même serveur que pixlab.tn et tptnegoce.tn. Ce choix a des conséquences :
- **Une faille sur l'un des sites peut atteindre l'ERP.** Le code PHP de tptnegoce.tn et le backend de pixlab.tn sont donc des points d'entrée à surveiller.
- **La mémoire est partagée.** Les conteneurs de l'ERP sont plafonnés (`ODOO_MEM_LIMIT`, `DB_MEM_LIMIT`) : s'ils débordent, c'est l'ERP qui redémarre, pas les bases des sites.
- **Pour séparer plus tard**, il suffit de passer sur un serveur dédié avec `compose.caddy.yaml` ([installation-serveur.md](installation-serveur.md)) et de restaurer la dernière sauvegarde. Aucun changement de code n'est nécessaire.
