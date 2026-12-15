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
| Création ou suppression de base via le web | `list_db = False` + `/web/database/*` bloqué par Caddy |
| Anciennes API (XML-RPC, JSON-RPC) | Bloquées par Caddy ; seule l'API JSON-2 (`/json/2/`) est ouverte |
| Écoute réseau | HTTPS uniquement (Let's Encrypt automatique), en-tête HSTS |
| Ports exposés | 80 et 443 (Caddy). PostgreSQL et Odoo ne sont pas joignables depuis Internet |
| SSH | Clé uniquement, depuis votre IP seulement, fail2ban |
| Correctifs système | `unattended-upgrades` |
| Secrets | `.env` (chmod 600) et `/etc/erp-tpt/*.pass` sur le serveur, secrets GitHub. Jamais dans git (vérifié par la CI) |
| Traçabilité | OCA `auditlog` : utilisateurs, droits, sociétés, paramètres (sans les valeurs), contacts, articles, taxes, plan comptable, factures, comptes bancaires. Connexions : `res.users.log` + journal d'accès Caddy |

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
