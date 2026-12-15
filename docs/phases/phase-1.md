# Phase 1 : infra, Odoo, multi-société, sécurité, sauvegardes

Statut au 15/12/2026 : **code écrit, rien d'exécuté.** Docker n'est pas installé sur le poste de développement et aucun serveur n'existe encore. Les tests tourneront dans GitHub Actions au premier push.

## Ce qui est fait (dans le dépôt)

| Élément | Fichiers |
|---|---|
| Image Odoo 19.0 (figée au 03/12/2026) + 9 dépôts OCA figés par commit | `docker/Dockerfile`, `docker/oca-repos.txt` |
| Configuration générée au démarrage, sans secret dans l'image ; refus des mots de passe d'exemple hors dev | `config/odoo.conf.tmpl`, `docker/render_config.py` |
| Compose local et serveur ; Caddy (HTTPS, en-têtes de sécurité, blocage de `/web/database` et des anciennes API) | `compose*.yaml`, `config/Caddyfile` |
| Module `tpt_base` : sociétés **TPT** et **TPT Négoce** (TND, Tunisie), 5 rôles + groupe technique, 2FA obligatoire, mots de passe ≥ 12 caractères, 10 règles d'audit | `addons/tpt_base/` |
| 10 tests automatisés : sociétés, isolement entre sociétés, 2FA, API par clé seulement, droits des rôles, taxes non modifiables par la vente, audit (sans valeurs secrètes) | `addons/tpt_base/tests/test_setup.py` |
| Préparation du serveur : SSH par clé, pare-feu, fail2ban, mises à jour auto, Docker | `scripts/server/bootstrap.sh` |
| Sauvegarde quotidienne chiffrée hors site ; test de restauration hebdomadaire ; export anonymisé pour staging | `scripts/backup/*`, `scripts/server/systemd/*` |
| CI (lint, recherche de secrets, tests Odoo, image) et déploiement staging → prod avec approbation | `.github/workflows/*`, `scripts/server/deploy.sh` |
| Documentation d'exploitation | `docs/runbooks/*` |

## Choix faits pendant la phase (différences avec l'architecture v1)
- **2FA sans module maison.** `auth_totp_mail`, inclus dans Community 19, impose la 2FA à tous avec le paramètre `auth_totp.policy`. Le petit module prévu est donc inutile.
- **Anonymisation côté prod.** Staging ne restaure plus directement les sauvegardes de prod : il aurait fallu lui donner la clé des données réelles. La prod produit chaque semaine une copie anonymisée, sans pièces jointes, dans un dépôt séparé. Staging ne lit que celui-là.
- **Déploiement par runner auto-hébergé** plutôt que par SSH : aucun port ouvert à GitHub.
- Applications installées dès la phase 1 : Ventes, Achats, Stock, Facturation, Point de Vente, `l10n_tn`. Les rôles s'appuient sur leurs droits. **Plan comptable, taxes et journaux ne sont pas configurés : c'est la phase 2.**

## Ce qui reste à faire avant de valider la phase 1

### Vous (je n'ai pas d'accès, et ce sont des actions sur vos comptes)
1. Créer le dépôt **privé** `erp-tpt` sur GitHub, puis me donner son adresse. Je pousserai le code et la CI lancera les tests.
2. Commander chez Hetzner :
   - la VM staging (2 vCPU / 4 Go) ;
   - la VM prod (4 vCPU / 8 Go) ;
   - la Storage Box (autre emplacement).

   Créer les entrées DNS `erp.` et `erp-staging.`. Suivre [installation-serveur.md](../runbooks/installation-serveur.md).
3. Choisir l'adresse d'envoi des e-mails de l'ERP (SMTP), indispensable pour la 2FA.
4. Installer Docker Desktop si vous voulez voir l'ERP sur votre PC (facultatif : staging suffit).

### Moi, une fois le dépôt et staging disponibles
1. Push → CI verte (corriger ce que les tests révéleront à la première exécution).
2. Déploiement sur staging, contrôle de bout en bout : HTTPS, 2FA, rôles, audit, sauvegarde puis restauration.
3. Compte rendu de validation avec captures.

## Points à vérifier à la première exécution
Ce code n'a pas encore tourné. Ce sont les endroits les plus susceptibles de demander une correction :
- **Chargement du plan comptable.** Odoo charge `l10n_tn` à la création des sociétés : l'ordre d'installation peut demander un ajustement. Le contenu comptable sera de toute façon revu en phase 2.
- **Paramètres SMTP** de `odoo.conf` en version 19 (`smtp_ssl`).
- **Exécution de `odoo neutralize`** sur la copie temporaire en prod.

## À valider par vous
- [ ] Hébergement : 2 VM + Storage Box chez Hetzner (quelques dizaines d'euros par mois, tarif exact à vérifier sur hetzner.com).
- [ ] Les 5 rôles et leurs droits (tableau dans `addons/tpt_base/security/roles.xml`).
- [ ] Rétention des sauvegardes : 7 jours, 4 semaines, 12 mois.
- [ ] Liste de ce qui est journalisé (`addons/tpt_base/data/auditlog_rules.xml`).
