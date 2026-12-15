# Architecture ERP TPT / TPT Négoce — proposition v1 (à valider)

Date : 15/12/2026 · Statut : **proposition, rien n'est installé**

## 1. Choix du logiciel : Odoo 19.0 Community (et non 20.0 pour l'instant)

| Critère | Odoo 19.0 | Odoo 20.0 (sorti en sept. 2026) |
|---|---|---|
| API JSON-2 + clés API | oui (introduite en 19) | oui |
| Localisation `l10n_tn` officielle (LGPL, gratuite) | oui | oui |
| OCA `queue_job` (file d'attente + retry) | porté | porté |
| OCA `auditlog` (journal des modifications) | porté | **pas encore** |
| OCA `account_financial_report` (grand livre, balance) | porté | **pas encore** |
| OCA `purchase_sale_inter_company` | porté | **pas encore** |

Vérifié le 15/12/2026 sur les dépôts GitHub d'Odoo et d'OCA.
**Recommandation : démarrer en 19.0.** Odoo assure en général le support d'une version pendant 3 ans (source : blog tiers, non confirmé par Odoo). On passera en 20.0 avec OpenUpgrade une fois les modules OCA portés, probablement en 2027.
XML-RPC/JSON-RPC sont dépréciés mais toujours présents en 19 et 20. Leur retrait a été repoussé, selon la documentation Odoo. Nous ne les utilisons pas.

Alternatives écartées :
- **ERPNext** : pas de localisation tunisienne aussi avancée et pas de module El Fatoora.
- **Odoo Enterprise** : payant par utilisateur. Les manques de Community sont couverts par OCA ou par un peu de code.

## 2. Schéma

```
                         Internet (HTTPS uniquement)
        ┌──────────────────────┬───────────────────────────┐
        │                      │                           │
  pixlab.tn / api.pixlab.tn   tptnegoce.tn          erp.<domaine> (3 utilisateurs, 2FA)
  (React + Express + PG)      (PHP + MariaDB)               │
        │  VPS actuel 159.69.25.234 (inchangé)              │
        │                      │                           │
        │ commandes ─► (outbox + retry)                    │
        │ ◄─ stock/prix (webhook signé HMAC)               │
        └──────────── JSON-2 + clé API ───────►  ┌──────────────────────────────┐
                                                 │ VM Hetzner « erp-prod »      │
                                                 │ Docker Compose :             │
                                                 │  caddy (TLS auto)            │
                                                 │  odoo 19 + addons OCA/maison │
                                                 │  queue_job (envoi + retry)   │
                                                 │  postgres 16 (non exposé)    │
                                                 └──────────────┬───────────────┘
                                                                │ chaque nuit : pg_dump + filestore
                                                                │ chiffrés (restic)
                                                                ▼
                                                 Hetzner Storage Box (autre datacenter)
                                                                │ chaque semaine : restauration
                                                                │ automatique + anonymisation
                                                                ▼
                                                 VM « erp-staging » ◄── Claude travaille ici
                                                                        (et en local, Docker)
```

## 3. Hébergement (Hetzner, comme demandé)

> **Décision du gérant (15/12/2026) : l'ERP est installé sur le serveur actuel des sites** (CX23, 159.69.25.234, 4 Go), adresse **https://erp.tptnegoce.tn**, pour une période d'essai. Passage en 8 Go plus tard si nécessaire.
> - Le nginx existant fait le HTTPS et relaie vers Odoo, qui écoute sur 127.0.0.1. Caddy n'est pas utilisé.
> - Staging = Docker sur le PC de développement. Il n'y a pas de VM staging.
> - Les sauvegardes restent chiffrées et hors serveur (Storage Box).
> - Le texte ci-dessous (VM dédiées) reste l'option cible si l'ERP doit être séparé des sites.
> - Procédure : `docs/runbooks/installation-serveur-partage.md`.

- **erp-prod** : une VM séparée du VPS des sites (env. 4 vCPU / 8 Go). Si un site est compromis, l'ERP reste à part.
- **erp-staging** : une VM plus petite (2 vCPU / 4 Go), qu'on peut éteindre hors des tests.
- **Storage Box** pour les sauvegardes, dans un autre datacenter.
- Budget : quelques dizaines d'euros par mois au total. **Tarifs exacts à vérifier sur hetzner.com.** Aucun logiciel payant.
- Pare-feu Hetzner : ports 80 et 443 seulement ; SSH par clé, limité à votre IP. PostgreSQL n'est pas exposé. Gestionnaire de bases Odoo désactivé (`list_db = False`).

## 4. Organisation dans Odoo
- **Société 1 : TPT** et **Société 2 : TPT Négoce**, avec un matricule fiscal chacune, dans une seule base.
- **PixLab** n'est pas une société. C'est, dans TPT Négoce :
  - une équipe commerciale « PixLab » ;
  - un axe analytique « Activité » (Textile / PixLab), pour suivre le chiffre d'affaires et la marge par activité ;
  - éventuellement un emplacement de stock dédié.
- **Inter-sociétés** (réponse 2 : oui) : modules OCA `account_invoice_inter_company` et `purchase_sale_inter_company`. Une vente de l'une crée automatiquement l'achat chez l'autre.
- **Consolidation direction** : tableaux de bord multi-sociétés avec OCA `mis_builder` (CA, marge, stock, encaissements des deux sociétés côte à côte). La consolidation comptable légale reste chez l'expert-comptable.
- **Magasin physique** (réponse 4) : Point de Vente d'Odoo Community (`point_of_sale`).
- **Prix de vente** (réponse 20) : on gère les frais d'approche (taxes et transport) avec `stock_landed_costs`, inclus dans Community. Une liste de prix calcule ensuite « coût × 1,5 » ou « coût × 2 » selon la catégorie. Pas de développement nécessaire.

## 5. Comptabilité Tunisie (phase 2, à valider par l'expert-comptable)
Ce qui existe dans `l10n_tn` officiel (vérifié dans le code 19.0) :
- le plan comptable ;
- la TVA vente 19 / 13 / 7 / 0 % (et 6, 12, 18) ;
- la TVA achat par nature (immobilisations, équipements locaux ou importés, autres) ;
- un **timbre fiscal 1 DT** sous forme de taxe fixe ;
- les positions fiscales ;
- la déclaration de TVA.

**Points à trancher par l'expert-comptable :**
1. **TVA 7 % sur les machines et 19 % sur les pièces et consommables** : TVA par défaut selon la catégorie d'article. Il faut valider la liste des catégories.
2. **Timbre fiscal** : dans `l10n_tn`, c'est une taxe fixe appliquée par ligne. Il faut qu'il n'apparaisse qu'une fois par facture : à configurer ou à développer. Le site pixlab ne l'applique aujourd'hui qu'aux clients qui ont un matricule fiscal. **Je ne tranche pas cette règle moi-même.**
3. **Retenue à la source** : **absente de `l10n_tn`**. Il faut connaître les taux et les cas pour configurer les taxes et les paiements, ou développer un petit module.
4. **FODEC** et droit de consommation : à confirmer s'ils vous concernent (réponse 18).
5. **Exports pour le comptable** (réponse 7) : format attendu (Excel, CSV ou le format de son logiciel), journaux, périodicité.
6. **El Fatoora** : vous n'êtes pas encore inscrit (réponse 17). Il faut :
   - adhérer à TTN ;
   - obtenir un certificat électronique (ANCE / TunTrust) ;
   - mettre en place un module au format TEIF.

   Il existe un module gratuit (`l10n_tn_einvoice`, AGPL) et des modules payants (par exemple Merkago, environ 420 $). Je ne choisis rien sans votre accord. **Conseil : lancer l'inscription TTN dès maintenant, la démarche prend du temps.**

## 6. Intégrations avec les sites (phase 4)
- **Règles communes :**
  - API JSON-2 avec clé API, appelée uniquement depuis le serveur des sites, jamais depuis le navigateur ;
  - un utilisateur technique par site, avec un groupe de droits minimal (lire les produits et le stock, créer des commandes) ;
  - clés stockées dans le `.env` du serveur.
- **pixlab.tn → Odoo** :
  - à chaque commande, le backend Express l'écrit dans une table « outbox » ;
  - un job l'envoie à Odoo (commande de vente dans TPT Négoce, équipe PixLab), avec retry et backoff ;
  - pas d'appel à Odoo pendant la visite d'un client.
- **Odoo → pixlab.tn** :
  - une action automatisée sur les mouvements de stock et les prix crée un `queue_job` ;
  - ce job appelle un webhook du backend pixlab, signé HMAC, avec retry ;
  - le site met à jour `Product.stock` et la page lit toujours sa propre base, donc reste rapide.
- **Facturation** : la commande web devient une facture dans Odoo. Paiement surtout à la livraison (réponse 10) : facture validée à la livraison ou à l'encaissement, selon l'avis de l'expert-comptable. Les écrans de l'admin pixlab qui font doublon passent en lecture seule (réponse 9).
- **tptnegoce.tn** (site vitrine PHP, sans panier) :
  - Odoo pousse le catalogue, les prix et la disponibilité vers le site, par webhook signé ;
  - les demandes de devis et les messages du site deviennent des pistes dans le CRM ou des devis dans Odoo.
  - Les règles du `CLAUDE.md` de ce site sont respectées : on ajoute des tables, sans jamais rien supprimer.

## 7. Module impression 3D : abandonné
Décision du gérant (déc. 2026) : pas de module de calcul du prix d'impression 3D (ancienne phase 5). Aucun travail sur cette partie. Les ventes PixLab (matériel et consommables 3D) restent gérées comme les autres articles.

## 8. Sécurité
- HTTPS partout (Caddy, Let's Encrypt).
- 2FA par TOTP (module `auth_totp`, inclus) **rendue obligatoire** par un petit module maison : pas d'équivalent OCA en 19.0.
- Rôles (groupes Odoo + règles multi-sociétés) :
  - Gérant : tout, les deux sociétés ;
  - Resp. finance : comptabilité, les deux sociétés ;
  - Resp. vente : ventes, CRM, point de vente, stock en lecture ;
  - Stock et Production 3D : groupes prévus pour plus tard ;
  - utilisateurs techniques des sites : droits minimaux.
- Journal : OCA `auditlog` sur les prix, les taxes, les factures validées, les partenaires et les droits. Plus les journaux de connexion.
- Secrets : `.env` sur le serveur et secrets GitHub. Jamais dans git.

## 9. Sauvegardes
- Chaque nuit : `pg_dump` + filestore, chiffrés (restic), envoyés vers la Storage Box dans un autre datacenter.
- Conservation : 7 jours, 4 semaines, 12 mois.
- Chaque semaine, restauration automatique sur staging, puis anonymisation, puis tests : la restauration est vérifiée chaque semaine.
- Alerte e-mail en cas d'échec.

## 10. Code et déploiement
- Dépôt GitHub `erp-tpt` (privé). Contenu :
  - `docker/` ;
  - `addons/` (modules maison) ;
  - `oca/` (sous-modules OCA à un commit fixé) ;
  - `scripts/` (sauvegarde, restauration, anonymisation, migration) ;
  - `tests/` ;
  - `docs/`.
- Environnements :
  - **dev** : Docker sur votre PC (Docker Desktop, **pas encore installé**) ;
  - **staging** : VM erp-staging ;
  - **prod** : VM erp-prod.
- Déploiement par GitHub Actions :
  - tests → image Docker → staging automatiquement ;
  - **prod uniquement sur votre approbation manuelle** dans GitHub ;
  - je n'ai aucun accès SSH ni base en production.

## 11. Planning réaliste (objectif mi-janvier)
Faire les 5 phases en 4 semaines, avec les fêtes, n'est pas réaliste sans risque. Je propose :

| Lot | Contenu | Cible |
|---|---|---|
| **Démarrage mi-janvier** | Phase 1 (infra, sécurité, sauvegardes) + Phase 2 (comptabilité validée) + Phase 3 réduite (articles, clients, fournisseurs, stock d'ouverture et soldes au 31/12 depuis PROGIT) + Point de Vente | ~15/01/2027 |
| Lot 2 | Connecteur pixlab.tn, puis tptnegoce.tn | fin janvier – février |
| Lot 3 | Historique PROGIT, El Fatoora (dès l'inscription TTN obtenue) | février – mars |

Jusqu'au lot 2, les commandes web sont saisies ou importées dans Odoo une fois par jour.
