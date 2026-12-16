"""Aide intégrée : une fiche par écran du menu latéral et un guide (cours) par métier.

Les libellés de boutons sont ceux d'Odoo 19 en français. Ne rien écrire ici sur la
TVA, le timbre fiscal ou El Fatoora tant que la phase 2 n'est pas validée par
l'expert-comptable : renvoyer vers COMPTA_A_VALIDER.
"""

COMPTA_A_VALIDER = (
    "Taux de TVA (7 % ou 19 %), timbre fiscal et El Fatoora : les règles sont en cours "
    "de validation avec l'expert-comptable (phase 2). En cas de doute, demandez au responsable finance."
)

# clé -> fiche. La clé est celle du menu latéral (SIDEBAR) ou une fiche générale.
# models : modèles Odoo dont l'écran ouvre cette fiche quand on clique sur « ? ».
TOPICS = {
    "start": {
        "title": "Premiers pas",
        "purpose": "Se connecter, se repérer et trouver de l'aide.",
        "steps": [
            "Ouvrez l'ERP dans votre navigateur et entrez votre e-mail et votre mot de passe.",
            "Entrez le code à 6 chiffres reçu par e-mail ou affiché dans votre application d'authentification (double authentification, obligatoire pour tous).",
            "Vous arrivez sur le Tableau de bord. Le menu à gauche donne accès à tout ce que votre rôle permet.",
            "En haut du menu, le bloc Société indique pour quelle société vous travaillez (TPT ou TPT Négoce).",
            "Sur n'importe quel écran, cliquez sur le bouton « Aide » en haut à droite : l'aide de cet écran s'ouvre.",
        ],
        "tips": [
            "La double flèche en haut du menu le réduit en icônes pour gagner de la place.",
            "Les modifications sont enregistrées automatiquement en quittant une fiche. L'icône nuage en haut enregistre tout de suite, la croix annule.",
            "Chaque fiche garde un historique à droite : qui a changé quoi, et quand.",
        ],
        "warnings": ["Ne partagez jamais votre mot de passe ni vos codes. Chacun a son propre compte."],
    },
    "company": {
        "title": "Changer de société",
        "purpose": "Travailler pour TPT ou pour TPT Négoce, ou voir les deux ensemble.",
        "steps": [
            "Dans le bloc Société en haut du menu, cliquez sur TPT ou sur TPT Négoce.",
            "La page se recharge : les devis, factures et stocks créés ensuite appartiennent à cette société.",
            "« Toutes les sociétés » affiche les chiffres des deux sociétés ensemble (consolidé). Les nouveaux documents vont alors à la société par défaut, en tête de liste.",
        ],
        "tips": ["Le nom de la société active est aussi affiché en haut à droite de l'écran."],
        "warnings": [
            "Vérifiez la société AVANT de créer un devis ou une facture : chaque société a son propre matricule fiscal et sa propre numérotation.",
            "« Ajouter une société » est réservé aux administrateurs.",
        ],
    },
    "dashboard": {
        "title": "Tableau de bord",
        "purpose": "Voir en un coup d'œil où en est l'activité.",
        "steps": [
            "Ventes du mois (HT) : total des factures clients du mois, hors taxes.",
            "À encaisser (TTC) : ce que les clients doivent encore, et le nombre de factures en retard.",
            "Livraisons à préparer, Devis en cours, Ruptures de stock : le travail qui attend.",
            "Cliquez sur une carte pour ouvrir la liste correspondante.",
            "Le graphique montre les ventes des 6 derniers mois ; « Factures en retard » liste les 5 plus anciennes.",
        ],
        "tips": ["Choisissez « Toutes les sociétés » dans le menu pour voir les chiffres consolidés."],
        "models": [],
    },
    "customers": {
        "title": "Clients",
        "purpose": "La fiche de chaque client : coordonnées, matricule fiscal, historique des ventes et factures.",
        "steps": [
            "Menu Ventes > Clients, puis bouton « Nouveau ».",
            "Choisissez « Société » (entreprise) ou « Personne » (particulier).",
            "Tapez le nom, puis l'e-mail et le téléphone.",
            "Complétez l'adresse. Le pays est Tunisie par défaut.",
            "Pour une entreprise, saisissez le Matricule fiscal (ex. 1234567/A/M/000).",
            "Ajoutez si besoin des Étiquettes (Revendeur, Particulier…) pour retrouver vos clients par catégorie.",
        ],
        "tips": [
            "Les boutons en haut (Ventes, Facturé) ouvrent directement les devis et factures de ce client.",
            "Onglet Contacts : ajoutez les personnes à contacter dans l'entreprise.",
            "Avant de créer un client, cherchez-le dans la liste pour éviter les doublons.",
        ],
        "warnings": ["Un matricule fiscal faux se retrouve sur les factures : vérifiez-le sur un document officiel du client."],
        "models": ["res.partner"],
    },
    "quotes": {
        "title": "Devis",
        "purpose": "Proposer un prix à un client, puis le transformer en commande quand il accepte.",
        "steps": [
            "Menu Ventes > Devis, puis « Nouveau ».",
            "Choisissez le Client (tapez les premières lettres).",
            "Dans « Lignes de commande », cliquez sur « Ajouter un produit », choisissez le produit et la quantité. Le prix se remplit tout seul.",
            "Vérifiez la date d'Expiration et les Conditions de paiement.",
            "Cliquez sur « Envoyer » pour l'envoyer par e-mail, ou « Imprimer » pour le PDF.",
            "Quand le client accepte, cliquez sur « Confirmer » : le devis devient une commande client.",
        ],
        "tips": [
            "« Ajouter une section » et « Ajouter une note » organisent un long devis.",
            "Les étapes en haut à droite montrent où en est le document : Devis, Envoyé, Commande client.",
            "« Annuler » si le client refuse : le devis reste dans l'historique.",
        ],
        "warnings": [COMPTA_A_VALIDER],
        "models": ["sale.order"],
    },
    "orders": {
        "title": "Commandes",
        "purpose": "Suivre les devis acceptés : livraison puis facturation.",
        "steps": [
            "Menu Ventes > Commandes : la liste des commandes confirmées.",
            "Ouvrez une commande. Le bouton « Livraison » en haut montre où en est la préparation.",
            "Quand la commande est livrée (ou à la date convenue), cliquez sur « Créer une facture ».",
            "Choisissez « Facture normale » (ou un acompte si convenu), puis « Créer brouillon ».",
            "La facture brouillon s'ouvre : vérifiez-la, puis « Confirmer » (voir la fiche Factures clients).",
        ],
        "tips": ["Une commande ne se facture qu'une fois : les quantités déjà facturées sont suivies automatiquement."],
        "warnings": [COMPTA_A_VALIDER],
        "models": [],
    },
    "pos": {
        "title": "Caisse magasin",
        "purpose": "Vendre au comptoir, encaisser, et donner au client son ticket ou sa facture (papier, e-mail ou QR code).",
        "steps": [
            "Menu Ventes > Caisse magasin. Vérifiez la société active : chaque société a sa propre caisse (TPT, TPT Négoce).",
            "Cliquez sur « Ouvrir la caisse ». Dans « Contrôle à l'ouverture », saisissez les espèces présentes dans le tiroir (fond de caisse), puis « Ouvrir la caisse ».",
            "Touchez un produit pour l'ajouter au ticket. Pour changer la quantité, une remise ou le prix : touchez la ligne, puis « Qté », « % » ou « Prix » et tapez le chiffre.",
            "Pour une facture ou un envoi par e-mail, cliquez sur « Client » et choisissez-le (ou « Créer » s'il est nouveau, avec son e-mail et son matricule fiscal).",
            "Cliquez sur « Paiement », choisissez Espèces, Carte ou Compte client. Pour les espèces, tapez le montant reçu : la monnaie à rendre s'affiche.",
            "Facture : quand un client est choisi, la case « Facture » est cochée d'avance. Décochez-la si le client ne veut qu'un ticket. La facture est créée et enregistrée au clic sur « Valider » (rien n'est téléchargé).",
            "Cliquez sur « Valider ». L'écran « Paiement réussi » propose : « Imprimer le reçu complet », ou l'envoi par e-mail (l'adresse du client est déjà remplie, cliquez sur l'avion).",
            "Pour remettre la facture papier : sur l'écran du reçu, « Imprimer la facture » ouvre la fenêtre d'impression (le bouton n'apparaît que si la vente est facturée). Juste dessous, la liste « Facture » permet de choisir Sans cachet, Cachet seulement ou Cachet + signature, à l'impression comme à l'e-mail.",
            "Avec la case Facture cochée, l'e-mail contient le ticket ET la facture en PDF. Sans facture, il contient le ticket seul.",
            "« Nouvelle commande » pour le client suivant.",
            "En fin de journée : menu ☰ en haut à droite > « Fermer la caisse ». Comptez les espèces, saisissez le montant compté, expliquez un éventuel écart, puis validez.",
        ],
        "tips": [
            "QR code du ticket : le client qui veut sa facture plus tard scanne le QR code (ou va sur l'adresse imprimée avec le code du ticket). Si le ticket a un client, la facture est créée tout de suite et il peut la télécharger ; sinon il saisit ses coordonnées.",
            "Un client revient avec un article : bouton « Commandes » en haut, retrouvez le ticket, puis « Remboursement ».",
            "Sortie ou ajout d'espèces sans vente (achat urgent, dépôt) : menu ☰ > « Cash entrant/sortant », choisissez « Cash sortant » ou « Cash entrant », le montant et le Motif, puis « Confirmer ». Le gérant le retrouve dans Sessions de caisse > la session > bouton « Entrées/sorties d'espèces ».",
            "Tout est enregistré : voir les fiches « Tickets de caisse » et « Sessions de caisse ».",
        ],
        "warnings": [
            "Un écart de caisse à la fermeture doit être expliqué au responsable.",
            "Les factures demandées par QR code arrivent dans Factures clients, comme les autres : le responsable finance doit le savoir.",
            "Le QR code ne marche pour les clients que lorsque l'ERP est en ligne (erp.tptnegoce.tn). Sur la version de test, il pointe vers l'ordinateur local.",
            COMPTA_A_VALIDER,
        ],
        "models": ["pos.config"],
    },
    "pos_orders": {
        "title": "Tickets de caisse",
        "purpose": "Retrouver chaque vente faite en caisse : qui, quand, quoi, comment payé, facturé ou non.",
        "steps": [
            "Menu Ventes > Tickets de caisse : une ligne par ticket, la plus récente en haut.",
            "Colonnes : référence, session, date, client, caissier, total et état (Payé, Comptabilisé, Facturé, Annulé).",
            "Cherchez par client, par référence de ticket ou par produit dans la barre de recherche. Regroupez par session ou par jour avec le menu de recherche.",
            "Ouvrez un ticket : les produits vendus, les paiements (onglet Paiements) et, s'il a été facturé, le lien vers la facture.",
            "Pour le stock : chaque ticket crée une sortie de stock (référence WH/POS/…), visible dans Mouvements de stock.",
        ],
        "tips": [
            "« Payé » : vente encaissée, session encore ouverte. « Comptabilisé » : la session a été fermée et passée en comptabilité. « Facturé » : une facture existe.",
            "Pour facturer un ticket après coup, le plus simple est le QR code du ticket, ou depuis la caisse : « Commandes », retrouvez le ticket, puis le bouton « Facture » (sans client, la caisse demande de le choisir). La caisse demande ensuite Sans cachet, Cachet seulement ou Cachet + signature et ouvre la fenêtre d'impression ; « Réimprimer une facture » fait de même pour un ticket déjà facturé.",
        ],
        "models": ["pos.order", "report.pos.order"],
    },
    "pos_sessions": {
        "title": "Sessions de caisse",
        "purpose": "Suivre chaque ouverture et fermeture de caisse : caissier, horaires, montants, écarts.",
        "steps": [
            "Menu Ventes > Sessions de caisse : une ligne par session (une session = de l'ouverture à la fermeture de la caisse).",
            "Le Statut indique où elle en est : « Contrôle à l'ouverture », « En cours », « Contrôle à la fermeture », « Fermée & Comptabilisée ».",
            "Colonnes : Ouvert par, Date d'ouverture, Date de clôture, Solde initial (fond de caisse), Solde final (espèces comptées), Solde de clôture théorique (ce qui devait y être) et Statut.",
            "Si « Solde final » et « Solde de clôture théorique » diffèrent, il y a un écart de caisse : ouvrez la session pour voir la note du caissier.",
            "Les boutons en haut de la session ouvrent ses tickets (Commandes) et ses paiements.",
            "Sorties et entrées d'espèces (« Cash entrant/sortant ») : ouvrez la session, bouton « Entrées/sorties d'espèces ». Chaque ligne donne l'heure, qui l'a saisie, le motif et le montant (en rouge = sortie).",
            "Le fil de la session (en bas ou à droite) garde aussi la trace : « Tiroir-caisse ouvert (Espèces out - Montant : …) », les comptages à l'ouverture et à la fermeture et la note du caissier.",
            "Une session restée « En cours » la veille : ouvrez la caisse et fermez-la proprement (comptage), ou « Valider la fermeture & Enregistrer les écritures » depuis la fiche de la session (responsable).",
        ],
        "tips": [
            "Résumé imprimable d'une journée : menu grille en haut à gauche > Point de Vente > Analyse > Rapport de session.",
            "Comparez chaque jour les espèces comptées avec le montant attendu : un écart répété doit être examiné.",
        ],
        "warnings": ["À la fermeture, les ventes de la session sont passées en comptabilité : fermez la caisse chaque soir."],
        "models": ["pos.session"],
    },
    "invoices": {
        "title": "Factures clients",
        "purpose": "Facturer le client et suivre ce qu'il doit.",
        "steps": [
            "Le plus simple : depuis une commande, « Créer une facture » (voir Commandes).",
            "Sinon : Facturation > Factures clients > « Nouveau », choisissez le client et ajoutez les lignes avec « Ajouter une ligne ».",
            "Vérifiez la Date de facturation et l'Échéance.",
            "Cliquez sur « Confirmer » : la facture reçoit son numéro définitif (FAC/…) et passe en « Comptabilisé ».",
            "« Envoyer » pour l'e-mail au client, « Imprimer » pour le PDF (il s'ouvre d'abord en aperçu ; imprimez ou téléchargez avec les boutons en haut à droite de l'aperçu). Les deux proposent « Avec cachet » et « Avec signature » (décochés par défaut).",
            "Timbre fiscal : une ligne « Timbre fiscal » (1 DT, taxe « 1DT TF ») est ajoutée d'office à chaque facture client ; elle apparaît dans les totaux. Pas pour un client « Exonéré du timbre fiscal » (fiche client, onglet Ventes & achats).",
            "Quand le client paie : bouton « Payer » (voir Paiements).",
        ],
        "tips": [
            "Dans la liste, les échéances dépassées sont en rouge.",
            "Une erreur sur une facture confirmée ? Ne la supprimez pas : faites un avoir (voir Avoirs).",
        ],
        "warnings": [
            "Une facture confirmée a un numéro officiel : « Remettre en brouillon » seulement avec l'accord du responsable finance.",
            COMPTA_A_VALIDER,
        ],
        "models": ["account.move"],
    },
    "refunds": {
        "title": "Avoirs",
        "purpose": "Annuler tout ou partie d'une facture déjà confirmée (erreur, retour de marchandise, remise).",
        "steps": [
            "Ouvrez la facture concernée et cliquez sur « Avoir ».",
            "Indiquez la raison, puis « Extourner » : un avoir brouillon s'ouvre.",
            "Ajustez les lignes si l'avoir est partiel, puis « Confirmer ».",
            "Si le client avait déjà payé, remboursez-le avec « Payer » sur l'avoir.",
        ],
        "tips": ["Le menu Facturation > Avoirs liste tous les avoirs."],
        "warnings": [COMPTA_A_VALIDER],
        "models": [],
    },
    "payments": {
        "title": "Paiements",
        "purpose": "Enregistrer l'argent reçu des clients.",
        "steps": [
            "Ouvrez la facture payée et cliquez sur « Payer ».",
            "Choisissez le Journal : Banque (virement, chèque) ou Espèces.",
            "Vérifiez le Montant (un paiement partiel est possible) et la Date de règlement.",
            "Dans Mémo, notez la référence (n° de chèque, de virement).",
            "Cliquez sur « Créer un paiement » : la facture passe en Payé ou Partiellement payé.",
        ],
        "tips": [
            "Plusieurs factures du même client : cochez-les dans la liste, puis cliquez sur « Payer ».",
            "Facturation > Paiements liste tous les encaissements.",
        ],
        "warnings": ["N'enregistrez un paiement qu'une fois l'argent réellement reçu."],
        "models": ["account.payment"],
    },
    "installments": {
        "title": "Échéances clients (paiement par facilité)",
        "purpose": "Suivre un client qui paie en plusieurs fois : chaque échéance avec sa date, son moyen (traite, chèque…), la garantie scannée, et si elle est payée ou non.",
        "steps": [
            "Ouvrez la facture du client, onglet « Échéancier », puis « Générer l'échéancier ».",
            "Indiquez le nombre d'échéances, la date de la première, l'intervalle en mois et le moyen (traite, chèque…), puis « Générer ».",
            "Cliquez sur chaque échéance pour la compléter : N° de traite / chèque, Banque, et « Scan de la garantie » (photo ou scan, recto et verso).",
            "Le jour du paiement : bouton « Encaisser » sur l'échéance. Le paiement est enregistré sur la facture et l'échéance passe « Payée ».",
            "Traite ou chèque rejeté : « Impayée (rejet) ». L'échéance reste visible pour la relance.",
            "Tout suivre : Facturation > Échéances clients. Filtres « À encaisser », « En retard », « Cette semaine », « Impayées » ; vue calendrier en haut à droite.",
        ],
        "tips": [
            "Quelques jours avant chaque échéance (3 par défaut), une activité « Encaisser l'échéance » apparaît pour le vendeur de la facture (icône horloge en haut).",
            "L'échéancier s'imprime sur la facture : le client voit ses dates et montants.",
            "Le filtre « Sans garantie scannée » montre les échéances sans traite ou chèque en dossier.",
        ],
        "warnings": [
            "Si le total de l'échéancier diffère du total de la facture, un avertissement jaune l'indique sous les échéances.",
            "« Marquer payée (sans écriture) » est réservé au responsable finance : préférez « Encaisser », qui enregistre le paiement en comptabilité.",
        ],
        "models": ["tpt.payment.installment", "tpt.installment.wizard"],
    },
    "vendors": {
        "title": "Fournisseurs",
        "purpose": "La fiche de chaque fournisseur, comme pour les clients.",
        "steps": [
            "Menu Achats > Fournisseurs, puis « Nouveau ».",
            "Renseignez nom, coordonnées et Matricule fiscal.",
            "Onglet Ventes & Achats : délais et conditions de paiement du fournisseur.",
        ],
        "tips": ["Un même contact peut être client et fournisseur."],
        "models": [],
    },
    "purchases": {
        "title": "Commandes fournisseurs",
        "purpose": "Demander un prix à un fournisseur, commander, puis recevoir la marchandise.",
        "steps": [
            "Menu Achats > Commandes fournisseurs, puis « Nouveau » : c'est une Demande de prix.",
            "Choisissez le Fournisseur et ajoutez les produits, quantités et prix.",
            "« Envoyer une demande de prix » pour l'e-mail au fournisseur.",
            "Quand le prix est accepté, « Confirmer la commande » : elle devient un Bon de commande fournisseur.",
            "À l'arrivée de la marchandise, le bouton Réception en haut ouvre la réception à valider (voir Réceptions).",
            "Quand la facture du fournisseur arrive, « Créer des factures » (voir Factures fournisseurs).",
        ],
        "tips": ["Les prix d'achat saisis ici servent au calcul du coût des produits."],
        "models": ["purchase.order"],
    },
    "bills": {
        "title": "Factures fournisseurs",
        "purpose": "Enregistrer les factures reçues et suivre ce que vous devez.",
        "steps": [
            "Le plus simple : depuis la commande fournisseur, « Créer des factures ».",
            "Sinon : Achats > Factures fournisseurs > « Nouveau » ; ou « Charger » pour joindre le PDF reçu.",
            "Vérifiez le fournisseur, la date, la référence de sa facture et les montants : ils doivent correspondre exactement au papier.",
            "Cliquez sur « Confirmer ».",
            "Le jour du règlement, « Payer » comme pour une facture client.",
        ],
        "warnings": [COMPTA_A_VALIDER],
        "models": [],
    },
    "products": {
        "title": "Produits",
        "purpose": "Le catalogue : prix de vente, coût, stock disponible.",
        "steps": [
            "Menu Stock > Produits, puis « Nouveau ».",
            "Nom du produit, Prix de vente et Coût.",
            "Cochez « Suivre l'inventaire » pour un article stocké (machine, pièce, filament). Laissez décoché pour un service.",
            "Ajoutez la référence interne et le code-barres si vous en avez.",
        ],
        "tips": [
            "Sur la fiche, « Disponible » montre le stock réel et « Prévu » le stock après les commandes en cours.",
            "Les ruptures de stock apparaissent sur le Tableau de bord.",
        ],
        "warnings": [COMPTA_A_VALIDER],
        "models": ["product.template", "product.product"],
    },
    "deliveries": {
        "title": "Livraisons",
        "purpose": "Préparer et expédier ce que les clients ont commandé.",
        "steps": [
            "Menu Stock > Livraisons : chaque commande client confirmée crée une livraison.",
            "Ouvrez la livraison et préparez les produits listés.",
            "Si un produit manque, « Vérifier la disponibilité ».",
            "Vérifiez les quantités réellement préparées, puis « Valider ».",
            "S'il manque une partie, Odoo propose « Créer un reliquat » (le reste partira plus tard) ou « Aucun reliquat ».",
        ],
        "tips": ["« Imprimer » donne le bon de livraison à joindre au colis."],
        "models": ["stock.picking"],
    },
    "receipts": {
        "title": "Réceptions",
        "purpose": "Faire entrer en stock la marchandise reçue des fournisseurs.",
        "steps": [
            "Menu Stock > Réceptions : chaque commande fournisseur confirmée crée une réception.",
            "Comptez ce qui est arrivé et corrigez les quantités si besoin.",
            "Cliquez sur « Valider » : le stock augmente.",
            "Livraison incomplète : « Créer un reliquat » pour attendre le reste.",
        ],
        "warnings": ["Ne validez que ce que vous avez réellement compté."],
        "models": [],
    },
    "inventory": {
        "title": "Inventaire",
        "purpose": "Corriger le stock après un comptage physique.",
        "steps": [
            "Menu Stock > Inventaire : la liste des produits et de leur quantité en stock.",
            "Comptez le produit en rayon et saisissez la « Quantité comptée ».",
            "Cliquez sur « Appliquer » sur la ligne (ou « Appliquer à tout »).",
        ],
        "tips": ["Faites l'inventaire complet au moins une fois par an, et un comptage dès qu'un écart est signalé."],
        "warnings": ["Chaque correction de stock est enregistrée avec votre nom."],
        "models": ["stock.quant"],
    },
    "stock_moves": {
        "title": "Mouvements de stock",
        "purpose": "L'historique de toutes les entrées et sorties de marchandise : réceptions, livraisons, ventes en caisse, inventaires.",
        "steps": [
            "Menu Stock > Mouvements de stock : une ligne par mouvement terminé, le plus récent en haut.",
            "Colonnes : Date, Référence (WH/IN/… réception, WH/OUT/… livraison, WH/POS/… vente en caisse), Produit, De, Vers, Quantité.",
            "Filtres dans la recherche : « Entrant » (ce qui entre), « Sortant » (ce qui sort), « Ajustements d'inventaire ».",
            "Pour l'historique d'un seul produit : tapez son nom dans la recherche, ou regroupez par Produit.",
            "Cliquez sur une ligne pour ouvrir le document d'origine (réception, livraison ou ticket).",
        ],
        "tips": [
            "« De » et « Vers » disent d'où vient et où va la marchandise : Fournisseurs → Stock = entrée ; Stock → Clients = sortie.",
            "Le stock du moment se voit dans Inventaire ou sur la fiche produit (« Disponible »).",
        ],
        "models": ["stock.move.line", "stock.move"],
    },
    "sales_report": {
        "title": "Analyse des ventes",
        "purpose": "Comprendre les ventes : par produit, par client, par mois, par vendeur.",
        "steps": [
            "Menu Gestion > Analyse des ventes.",
            "En haut à droite, choisissez la vue : graphique ou tableau croisé.",
            "Le bouton de recherche permet de filtrer (période, société) et de regrouper (par client, produit, mois).",
        ],
        "tips": ["Dans le tableau croisé, cliquez sur un en-tête pour détailler par une autre dimension."],
        "models": ["sale.report"],
    },
    "invoice_report": {
        "title": "Analyse des factures",
        "purpose": "Chiffre d'affaires facturé, par période, client ou produit.",
        "steps": [
            "Menu Gestion > Analyse des factures.",
            "Filtrez par période et par société, regroupez par client ou par produit.",
        ],
        "models": ["account.invoice.report"],
    },
    "users": {
        "title": "Utilisateurs et rôles",
        "purpose": "Donner un compte à chaque employé et lui attribuer son poste : le poste décide des menus et des droits qu'il a.",
        "steps": [
            "Menu Gestion > Utilisateurs, puis « Nouveau ».",
            "Tapez le nom complet de l'employé, puis son e-mail dans « Se connecter » : ce sera son identifiant.",
            "Onglet « Droits d'accès », rubrique « Rôles » : laissez Rôle sur « Utilisateur ». « Administrateur » donne tous les droits techniques : à garder pour vous seul.",
            "« Sociétés » : ajoutez TPT, TPT Négoce ou les deux, selon là où l'employé travaille. « Société par défaut » : celle qui s'ouvre à sa connexion.",
            "Rubrique « Poste dans l'entreprise » > « Rôle TPT » : choisissez son poste (voir la liste dans les astuces). Ne touchez pas aux autres rubriques : le poste les remplit tout seul.",
            "Enregistrez (icône nuage), puis cliquez sur « Envoyer une invitation par e-mail ».",
            "L'employé reçoit l'e-mail, choisit son mot de passe (12 caractères minimum), puis active la double authentification à sa première connexion.",
        ],
        "tips": [
            "Responsable vente : clients, devis, commandes, caisse magasin, factures clients, consultation du stock.",
            "Stock : réceptions, livraisons, inventaires, demandes d'achat.",
            "Production 3D : ventes et stock de l'activité impression 3D.",
            "Responsable finance : factures, avoirs, paiements, comptabilité, achats ; consultation des ventes.",
            "Gérant : tout le métier des deux sociétés, sans l'administration technique.",
            "Changer de poste : ouvrez la fiche de l'employé et changez « Rôle TPT ». L'employé voit ses nouveaux menus à sa prochaine connexion.",
            "Un employé part : ouvrez sa fiche, roue dentée ⚙ > « Archiver ». Il ne peut plus se connecter, mais son nom reste dans l'historique de ses documents.",
        ],
        "warnings": [
            "Un compte par personne, jamais de compte partagé : l'historique dit qui a fait quoi.",
            "Ne supprimez pas un utilisateur : archivez-le.",
        ],
        "models": ["res.users"],
    },
    "settings": {
        "title": "Paramètres",
        "purpose": "Réglages réservés à l'administrateur : sociétés, caisse, e-mails, modules.",
        "steps": [
            "Menu Gestion > Paramètres : les réglages de chaque application (Ventes, Facturation, Point de vente…).",
            "Société (logo, adresse, matricule fiscal imprimés sur les documents) : Paramètres > Utilisateurs & Sociétés > Sociétés, ouvrez la société.",
            "Caisse magasin : Paramètres > Point de vente, pour les moyens de paiement, le ticket et son QR code.",
            "Cachet sur les factures : Paramètres > Utilisateurs & Sociétés > Sociétés, ouvrez la société, onglet « Cachet et signature », ajoutez les images. Rien n'est mis d'office : cochez « Avec cachet » (et « Avec signature ») au moment d'imprimer ou d'envoyer la facture.",
            "Timbre fiscal automatique et rappels d'échéances : fiche de la société, onglet « Facturation ».",
            "Modèle des factures (agencement, police, couleurs, pied de page) : Paramètres > Paramètres généraux > « Configurer la mise en page du document ».",
            "Les employés : voir la fiche « Utilisateurs et rôles ».",
        ],
        "tips": ["Ajoutez le logo de chaque société : il s'imprime sur les devis, factures et tickets de caisse."],
        "warnings": ["Ne modifiez pas les réglages comptables sans l'accord du responsable finance."],
        "models": ["res.config.settings", "res.company"],
    },
}

# Guides par métier : (clé, titre, groupe requis, introduction, fiches dans l'ordre du cours).
GUIDES = [
    ("vente", "Vendeur", "tpt_base.group_role_sales",
     "Du premier contact client jusqu'à la facture et l'encaissement.",
     ["start", "company", "dashboard", "customers", "quotes", "orders", "invoices", "payments", "installments", "pos",
      "pos_orders", "products"]),
    ("caisse", "Caisse magasin", "tpt_base.group_role_sales",
     "Les ventes au comptoir, de l'ouverture à la fermeture de la caisse, et l'historique des tickets.",
     ["start", "pos", "pos_orders", "pos_sessions", "customers", "products"]),
    ("stock", "Magasinier", "tpt_base.group_role_stock",
     "Faire entrer, sortir et compter la marchandise, et retrouver chaque mouvement.",
     ["start", "company", "products", "receipts", "deliveries", "inventory", "stock_moves", "purchases"]),
    ("3d", "Production 3D", "tpt_base.group_role_print3d",
     "Devis et commandes de l'activité impression 3D, et suivi du stock de consommables.",
     ["start", "company", "customers", "quotes", "orders", "products", "deliveries", "stock_moves"]),
    ("finance", "Responsable finance", "tpt_base.group_role_finance",
     "Factures, avoirs, paiements et achats des deux sociétés, et contrôle des caisses.",
     ["start", "company", "dashboard", "invoices", "refunds", "payments", "installments", "pos_sessions", "pos_orders",
      "vendors", "purchases", "bills", "invoice_report"]),
    ("gerant", "Gérant", "tpt_base.group_role_director",
     "Piloter les deux sociétés et savoir où trouver chaque information.",
     ["start", "company", "dashboard", "sales_report", "invoice_report", "quotes", "orders", "invoices",
      "payments", "installments", "pos_sessions", "pos_orders", "purchases", "deliveries", "inventory", "stock_moves"]),
    ("admin", "Administrateur", "base.group_system",
     "Créer les comptes des employés, leur donner un poste, régler les sociétés et la caisse.",
     ["start", "company", "users", "settings"]),
]

# Fiches toujours proposées, quel que soit le rôle.
ALWAYS = ("start", "company", "dashboard")
