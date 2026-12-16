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
        "purpose": "Vendre au comptoir et encaisser tout de suite.",
        "steps": [
            "Menu Ventes > Caisse magasin, puis « Ouvrir la caisse » sur la caisse du magasin.",
            "À l'ouverture, comptez le fond de caisse et saisissez-le.",
            "Touchez les produits pour les ajouter au ticket (ou cherchez-les par nom).",
            "Si le client veut une facture, choisissez le Client.",
            "Cliquez sur « Paiement », choisissez le moyen (espèces, carte…), saisissez le montant reçu, puis « Valider ».",
            "En fin de journée, « Fermer la caisse » : comptez l'argent et faites le Contrôle à la fermeture.",
        ],
        "tips": ["« Nouvelle commande » démarre le client suivant ; les ventes du jour restent dans la session."],
        "warnings": [
            "Un écart de caisse à la fermeture doit être expliqué au responsable.",
            COMPTA_A_VALIDER,
        ],
        "models": ["pos.config", "pos.order", "pos.session"],
    },
    "invoices": {
        "title": "Factures clients",
        "purpose": "Facturer le client et suivre ce qu'il doit.",
        "steps": [
            "Le plus simple : depuis une commande, « Créer une facture » (voir Commandes).",
            "Sinon : Facturation > Factures clients > « Nouveau », choisissez le client et ajoutez les lignes avec « Ajouter une ligne ».",
            "Vérifiez la Date de facturation et l'Échéance.",
            "Cliquez sur « Confirmer » : la facture reçoit son numéro définitif (FAC/…) et passe en « Comptabilisé ».",
            "« Envoyer » pour l'e-mail au client, « Imprimer » pour le PDF.",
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
    "settings": {
        "title": "Paramètres",
        "purpose": "Réglages réservés à l'administrateur : utilisateurs, sociétés, modules.",
        "steps": [
            "Pour un nouvel employé : Paramètres > Utilisateurs > « Nouveau », puis choisissez son Rôle TPT.",
            "L'employé reçoit un e-mail pour choisir son mot de passe, puis active la double authentification.",
        ],
        "warnings": ["Ne modifiez pas les réglages comptables sans l'accord du responsable finance."],
        "models": ["res.config.settings", "res.users"],
    },
}

# Guides par métier : (clé, titre, groupe requis, introduction, fiches dans l'ordre du cours).
GUIDES = [
    ("vente", "Vendeur", "tpt_base.group_role_sales",
     "Du premier contact client jusqu'à la facture et l'encaissement.",
     ["start", "company", "dashboard", "customers", "quotes", "orders", "invoices", "payments", "pos", "products"]),
    ("caisse", "Caisse magasin", "tpt_base.group_role_sales",
     "Les ventes au comptoir, de l'ouverture à la fermeture de la caisse.",
     ["start", "pos", "customers", "products"]),
    ("stock", "Magasinier", "tpt_base.group_role_stock",
     "Faire entrer, sortir et compter la marchandise.",
     ["start", "company", "products", "receipts", "deliveries", "inventory", "purchases"]),
    ("3d", "Production 3D", "tpt_base.group_role_print3d",
     "Devis et commandes de l'activité impression 3D, et suivi du stock de consommables.",
     ["start", "company", "customers", "quotes", "orders", "products", "deliveries"]),
    ("finance", "Responsable finance", "tpt_base.group_role_finance",
     "Factures, avoirs, paiements et achats des deux sociétés.",
     ["start", "company", "dashboard", "invoices", "refunds", "payments", "vendors", "purchases", "bills",
      "invoice_report"]),
    ("gerant", "Gérant", "tpt_base.group_role_director",
     "Piloter les deux sociétés et savoir où trouver chaque information.",
     ["start", "company", "dashboard", "sales_report", "invoice_report", "quotes", "orders", "invoices",
      "payments", "purchases", "deliveries", "inventory", "settings"]),
]

# Fiches toujours proposées, quel que soit le rôle.
ALWAYS = ("start", "company", "dashboard")
