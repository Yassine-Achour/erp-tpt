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

> **Décision du 15/12/2026** : l'ERP est hébergé sur le serveur actuel des sites (4 Go), à l'adresse https://erp.tptnegoce.tn, derrière le nginx existant. Staging = Docker sur le PC. Voir [installation-serveur-partage.md](../runbooks/installation-serveur-partage.md).

### Fait
- [x] Dépôt GitHub privé `erp-tpt` créé, premier code poussé.
- [x] Adresse e-mail de l'ERP : contact@tptnegoce.tn. Le mot de passe SMTP va seulement dans le `.env` du serveur.

### Étape A : test en local (staging sur le PC)
1. [x] Vous installez **Docker Desktop** pour Windows (cela redémarre le PC et active WSL2).
2. [x] Je lance l'ERP et les tests automatiques en local : **10 tests sur 10 réussis** (15/12/2026).
3. [ ] Vous faites un tour de l'outil sur http://localhost:8069 : sociétés, rôles, 2FA.

### Étape B : installation sur le serveur (par vous, guidée)
Suivre le runbook du serveur partagé : snapshot, DNS `erp`, script non destructif, `.env`, Storage Box, nginx + certbot, runner GitHub, premier déploiement approuvé, sauvegardes.

### Étape C : période d'essai sur 4 Go
Surveiller la mémoire comme indiqué dans le runbook. Passer en 8 Go (Rescale CX33) au premier signe de manque.

## Corrigé à la première exécution (15/12/2026)
- **Plan comptable.** Odoo chargeait le plan générique en USD sur TPT (la société n'a pas encore de pays quand `account` s'installe). `tpt_base` charge maintenant le plan tunisien officiel (`l10n_tn`, TND) sur les deux sociétés, et un test le vérifie. Son contenu sera revu en phase 2.
- **Paramètres de sécurité** appliqués par `set_param` (la clé de longueur de mot de passe existait déjà).
- **`.env` : pas de commentaire en fin de ligne.** Docker Compose prenait le commentaire pour la valeur (ex. utilisateur SMTP). Corrigé dans `.env.example`.
- **Tests sous Windows** : chemins convertis par Git Bash, base de test résiduelle, « 0 test » compté comme réussi. Corrigé dans `scripts/dev/test.sh`.
- **E-mails en local** : Mailpit capture tous les e-mails (dont les codes 2FA), lecture sur http://localhost:8025. Rien ne part vers l'extérieur.

Reste à vérifier sur le serveur : `odoo neutralize` sur la copie temporaire (contrôle hebdomadaire).

## Interface simplifiée (module `tpt_ui`, demandé le 15/12/2026)
- **Menu latéral** toujours visible : Ventes, Facturation, Achats, Stock, Gestion. Chaque entrée renvoie vers l'écran Odoo standard et n'apparaît que si le rôle de l'utilisateur y donne accès (menu et tous ses parents vérifiés côté serveur).
- **Tableau de bord** = page d'accueil de tous les utilisateurs : ventes du mois (HT), à encaisser (TTC) et factures en retard, livraisons à préparer, devis en cours, ruptures de stock, ventes des 6 derniers mois, ventes par société. Montants en dinars (3 décimales). Chaque chiffre est cliquable et ouvre la liste correspondante.
- Calculs côté serveur avec les droits de l'utilisateur et les sociétés choisies en haut à droite : rien n'est contourné.
- Sur téléphone (écran étroit), le menu standard d'Odoo reste utilisé.
- **Formulaires et listes** (thème `tpt_ui/static/src/theme/`) : fiches en cartes, champs encadrés, champs obligatoires marqués d'un trait vert, onglets soulignés, encadré des totaux, listes avec en-têtes clairs. Pas de fausses lignes d'exemple dans les listes vides.
- **Fiche client** : pays Tunisie par défaut, « Matricule fiscal » avec exemple, gouvernorat masqué pour la Tunisie, textes d'aide en français.
- **Société** : bloc en haut du menu pour passer de TPT à TPT Négoce, voir « Toutes les sociétés » (consolidé), ou « Ajouter une société » (administrateurs).
- Listes de devis : celles de toute l'équipe (filtre « Mes devis » retiré).
- Correctif : la liste de prix par défaut était en USD (créée avant le passage en TND) ; `tpt_base` la met en TND, avec un test.
- **Aide intégrée** (demandée le 16/12/2026) : bouton « Aide » en haut à droite de chaque écran, qui ouvre la fiche de cet écran (but, étapes numérotées, astuces, points d'attention). Page « Guides d'utilisation » (menu Aide) : un cours par métier (Vendeur, Caisse magasin, Magasinier, Production 3D, Responsable finance, Gérant), imprimable en PDF. Chacun ne voit que les fiches des écrans auxquels son rôle donne accès. Contenu : `addons/tpt_ui/models/help_content.py`. Les fiches comptables renvoient à la phase 2 (expert-comptable) pour la TVA, le timbre et El Fatoora.
- **Compléments du 16/12/2026** : fiches précises « Utilisateurs et rôles », « Tickets de caisse », « Sessions de caisse », « Mouvements de stock » ; guide Administrateur ; ces 4 écrans ajoutés au menu latéral. Sur la fiche utilisateur, « Rôle TPT » est désormais en tête (rubrique « Poste dans l'entreprise », liste « Choisir un poste »).
- **Timbre fiscal** (`tpt_facturation`) : ligne « Timbre fiscal » (taxe « 1DT TF » de l10n_tn, compte 4371, base nulle) ajoutée à chaque facture client, à la création et au plus tard à la validation ; visible dans les totaux du PDF. Pas sur les factures de la caisse (ticket déjà encaissé), ni pour un client « Exonéré du timbre fiscal » ; désactivable par société (onglet « Facturation »).
- **Signature** : image « Signature » par société (onglet « Cachet et signature ») ; choix à l'impression, à l'envoi et à la caisse : sans cachet, cachet seulement, cachet + signature.
- **Catégories uniques** : la catégorie d'article (`product.category`) est la seule à gérer (Stock > Catégories d'articles) ; sa jumelle de caisse (`pos.category`) est créée, renommée et supprimée avec elle, et la catégorie de caisse d'un produit suit sa catégorie (champ calculé stocké). À la mise à jour, les catégories de caisse créées à la main sont fusionnées. Page « Produits » rangée par catégorie. Catégories de base renommées : Divers, Services, Frais, Alimentation.
- **Caissiers par code PIN** : application Employés (`hr`) ajoutée à `tpt_base`, ce qui installe « Point de Vente – RH » ; connexion par PIN activée sur toutes les caisses. Les vendeurs sont des employés (Gestion > Employés (caisse)), sans compte ni e-mail ; chaque ticket porte le nom du vendeur. Le rôle Gérant peut gérer les employés.
- **« Toutes les ventes »** (Ventes > Toutes les ventes) : vue SQL en lecture seule réunissant commandes confirmées, tickets de caisse et factures directes, avec Payé et Reste dû ; une facture issue d'une commande ou d'un ticket n'est pas comptée deux fois ; le total d'une commande suit sa facture (timbre fiscal). Les « Commandes » de la caisse sont renommées « Tickets de caisse » (liste) et « Tickets » (onglet de la caisse).
- **Avance en caisse** : reste sur « Compte client » (moyen standard d'Odoo, client obligatoire) → facture rendue obligatoire et échéance « À encaisser » créée pour le reste (30 jours ou échéance de la facture). Testé : 83,300 DT, avance 30 DT, échéance de 53,300 DT.
- **Échéancier (paiement par facilité)** : onglet « Échéancier » de la facture (générer N échéances, moyen, n° de traite/chèque, banque, scans de garantie, état À encaisser / Payée / Impayée), menu Facturation > Échéances clients (filtres, calendrier), bouton « Encaisser » qui ouvre le paiement standard pré-rempli, rappel « À encaisser » (activité) N jours avant chaque échéance, échéancier imprimé sur la facture.
- Note technique : dans le processus qui installe les modules, le module d'audit (auditlog) enveloppe encore l'ancien `create` de la facture ; le timbre est donc aussi garanti à la validation. Après redémarrage (cas normal), il apparaît dès la création.
- **PDF sans mise en page (corrigé)** : wkhtmltopdf lisait les styles à l'adresse publique, injoignable depuis le conteneur. `tpt_base` fixe `report.url = http://127.0.0.1:8069` (adresse interne, valable aussi en prod). Les PDF déjà enregistrés avant ce correctif (envois par e-mail de la démo) restent sans mise en page.
- **Imprimer = aperçu d'abord** : tout « Imprimer » (factures, devis, bons) ouvre le PDF dans une fenêtre d'aperçu, avec ses boutons imprimer et télécharger.
- **Visibilité** : champs à saisir encadrés plus nettement, zones de texte en pointillés, boutons « Enregistrer » / « Annuler » et « Actions » avec leur texte, liens « Ajouter une ligne » soulignés.
- **Cachet numérique** : image « Cachet » par société (onglet « Cachet » de la fiche société). Jamais imprimé d'office : case « Avec cachet » (décochée par défaut) dans « Imprimer » et « Envoyer » de la facture, interrupteur « Facture avec cachet » sur l'écran du reçu de la caisse. Le choix est gardé sur la facture (`tpt_stamp`) ; si le PDF gardé par Odoo a été fait avec l'autre choix, il est détaché et refait. Jamais sur un brouillon.
- **Caisse, facture** : plus de téléchargement automatique du PDF au clic sur « Valider » (la facture est créée et enregistrée) ; bouton « Imprimer la facture » sur l'écran du reçu (rapport standard de la facture, ouvert dans la fenêtre d'impression ; non intercepté par les gestionnaires de téléchargement). Même chose pour « Commandes » > ticket > « Facture » / « Réimprimer une facture » : choix « Sans cachet » (bouton principal) ou « Avec cachet », puis fenêtre d'impression.
- **Sorties/entrées d'espèces** (« Cash entrant/sortant ») : bouton « Entrées/sorties d'espèces » sur la fiche de session (heure, auteur, motif, montant), visible du caissier, du gérant et de la finance ; le bouton standard d'Odoo était réservé au groupe comptable.
- **Caisse vérifiée en conditions réelles (base de démo)** : ticket envoyé par e-mail (image du ticket) ; avec la case Facture cochée (cochée d'office quand un client est choisi), facture créée et envoyée avec le PDF ; QR code du ticket : ouvrir le lien crée la facture du ticket et affiche une page de téléchargement, sans connexion. Le QR code ne servira aux clients qu'une fois l'ERP en ligne (adresse = `web.base.url`).
- **Caisse, saisie visible** (25/12/2026) : la quantité, le prix ou la remise en cours de saisie s'affiche dans une case sur la ligne choisie (`tpt_ui/static/src/pos/line_edit_box.*`). Affichage seulement.
- **Caisse, client exonéré** (25/12/2026) : bouton ⋮ > « Client exonéré » (`tpt_facturation/models/vat_exemption.py`). Client obligatoire, attestation valide sur sa fiche (numéro, date de fin, scan), facture obligatoire ; contrôles refaits par le serveur.
- **Caisse, client passager** (25/12/2026) : liste « Prix passager (TTC) » (colonne Passager de la fiche produit ; par défaut le montant du prix public HT) et bouton « Passager » à la caisse (`tpt_ui/static/src/pos/passager.*`). Le montant payé est TTC : 65,000 = 54,622 HT + 10,378 TVA à 19 %. La ligne « Taxes » n'est pas affichée au caissier ; la TVA est enregistrée et reste détaillée sur le ticket.
- Démo locale : `scripts/dev/demo_data.py` (données inventées, base `tpt_demo` uniquement). Captures : `docs/captures/`.
- Plus tard : « Commandes web » (phase 4) et « Exports comptable » (phase 2) s'ajouteront au menu.

## À valider par vous
- [ ] Storage Box Hetzner pour les sauvegardes hors serveur (BX11, tarif à vérifier sur hetzner.com).
- [ ] Risque accepté : l'ERP partage le serveur des sites (voir `docs/runbooks/securite-deploiement.md`, dernière section).
- [ ] Les 5 rôles et leurs droits (tableau dans `addons/tpt_base/security/roles.xml`).
- [ ] Rétention des sauvegardes : 7 jours, 4 semaines, 12 mois.
- [ ] Liste de ce qui est journalisé (`addons/tpt_base/data/auditlog_rules.xml`).

## À valider par l'expert-comptable (phase 2)
- [ ] Préfixes des factures par société (aujourd'hui FAC/2026/… dans les deux sociétés).
- [ ] TVA par catégorie de produit : 7 % machines, 19 % pièces et consommables (la démo met tout à 19 %).
- [ ] Ticket de caisse : mentions obligatoires (raison sociale, matricule fiscal, adresse, n° de ticket). Ajouter le logo et l'adresse de chaque société dans Paramètres > Sociétés.
- [ ] Factures créées par le client via le QR code du ticket : acceptées telles quelles, ou à désactiver (Paramètres > Point de vente) ?
- [ ] Cachet image sur les factures : une image de cachet n'est pas une signature électronique. Pour El Fatoora, la signature est celle de TTN (phase 2) ; confirmer que le cachet image reste utile sur les factures papier/PDF.
- [ ] Timbre fiscal : montant (1 DT), application à toutes les factures clients, clients exonérés, factures de la caisse (aujourd'hui sans timbre), avoirs (l'avoir reprend la ligne de timbre de la facture), factures fournisseurs (non gérées automatiquement).
- [ ] Signature image sur les factures : valeur juridique d'une signature scannée (différente de la signature électronique El Fatoora / TTN).
- [ ] Échéancier : traitement comptable des traites et chèques remis en garantie (effets à recevoir, remise à l'encaissement), à préciser.
- [ ] Ventes entre TPT et TPT Négoce (liste « Prix interne », demandée le 20/12/2026) : base de calcul (prix d'achat + marge) acceptable entre sociétés liées (prix de transfert), facture et TVA obligatoires sur chaque vente interne.
- [ ] Commande modifiée après facture confirmée (« Mettre à jour la facture », 20/12/2026) : l'ERP crée un avoir qui annule toute la facture, puis une nouvelle facture au montant de la commande (et impute le crédit si l'ancienne était payée). Confirmer que ce schéma (avoir total + nouvelle facture, plutôt qu'un avoir partiel) convient, y compris pour le timbre fiscal et la numérotation.
- [ ] « Annuler la livraison » (20/12/2026) : retour complet en stock et nouveau BL ; l'ancien BL et le retour restent dans l'historique. Vérifier l'effet comptable de ce retour de stock (valorisation du stock).
- [ ] Documents qui doivent accompagner la marchandise transportée (BL avec ou sans prix).
- [ ] Ventes aux clients passagers sans facture nominative : une facture globale par jour suffit-elle, et quelles mentions de TVA sur le ticket ?
- [ ] Vente exonérée de TVA à la caisse (bouton « Client exonéré », 25/12/2026) :
  - quels clients et quels produits y ont droit, et s'il faut distinguer exonération, suspension de TVA et export (l'ERP applique la seule position « Exonération », taxe 0 %, du plan comptable tunisien) ;
  - documents à exiger et à conserver (attestation, bon de commande visé…), durée de validité, plafond éventuel ;
  - une attestation vaut-elle pour TPT et TPT Négoce, ou une par société (la fiche client est commune aux deux) ;
  - mention légale exacte sur la facture (aujourd'hui : numéro et date de fin de l'attestation) ;
  - timbre fiscal sur ces factures (aujourd'hui aucun, comme toutes les factures de la caisse) ;
  - déclaration de ces ventes (la taxe 0 % n'alimente aucune case de la déclaration dans l'ERP).

## Mise en production (17/12/2026)
Installation faite par Claude avec l'autorisation écrite du gérant, après snapshot Hetzner et ajout du DNS `erp`.
- Préparation non destructive (`bootstrap-shared.sh`) : Docker, swap, utilisateur `deploy`. Aucun service des sites redémarré.
- `.env` généré sur le serveur (mots de passe aléatoires). Mot de passe `admin` aléatoire, conservé sur le serveur.
- nginx : fichier séparé `erp.tptnegoce.tn` (test puis reload), certificat HTTPS pour ce seul nom.
- Image CI `a1f7e38` : `tpt_base`, `tpt_ui`, `tpt_facturation` installés, deux sociétés, 2FA obligatoire, adresse publique `https://erp.tptnegoce.tn`.
- Sites contrôlés en 200 avant, pendant et après.

Reste à faire (par le gérant) :
- [ ] Mot de passe SMTP dans le `.env` du serveur, puis redémarrer Odoo (codes 2FA et e-mails).
- [ ] Storage Box + activation des sauvegardes automatiques.
- [ ] Runner GitHub et environnement `production` (approbation) pour les mises à jour suivantes.
