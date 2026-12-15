# Sauvegarde et restauration

## Ce qui tourne tout seul (prod)

| Quand | Script | Effet |
|---|---|---|
| Chaque nuit, 02:30 | `scripts/backup/backup.sh` | `pg_dump` + filestore. Chiffrés par restic, envoyés sur la Storage Box (autre datacenter). Rétention : 7 jours, 4 semaines, 12 mois. Contrôle de 5 % des données. |
| Dimanche, 04:00 | `scripts/backup/weekly-check.sh` | **Test de restauration** de la dernière sauvegarde dans une base temporaire, avec contrôles. Puis **export anonymisé** vers `staging-feed`. La base temporaire est ensuite supprimée. |
| Avant chaque déploiement prod | `backup.sh` | Point de retour juste avant la mise à jour. |

En cas d'échec, un e-mail part vers `BACKUP_ALERT_EMAIL` (il faut que msmtp soit configuré : `/etc/msmtprc`).
Pour suivre : `journalctl -u erp-backup` et `journalctl -u erp-weekly-check`.

## Où sont les clés
- `/etc/erp-tpt/restic.pass` : **sans ce fichier, les sauvegardes sont illisibles.** Gardez-en une copie hors du serveur, dans votre gestionnaire de mots de passe.
- Le serveur staging n'a que `staging-feed.pass`. Il ne peut pas lire les sauvegardes de prod.

## Restaurer la prod après un incident (gérant uniquement)
```bash
cd /opt/erp-tpt
sudo restic -r "$RESTIC_REPOSITORY" --password-file /etc/erp-tpt/restic.pass snapshots   # choisir la date
sudo CONFIRM_PROD_RESTORE=oui bash scripts/backup/restore.sh <snapshot_id>
```
Le script :
1. arrête Odoo ;
2. remplace la base et le filestore ;
3. redémarre Odoo.

Durée : quelques minutes pour une base de cette taille.

**Si le serveur entier est perdu :**
1. Créez une VM neuve ([installation-serveur.md](installation-serveur.md), §1 à §4).
2. Remettez le même `.env` et le même `restic.pass`.
3. Lancez `restore.sh`.

## Rafraîchir staging
```bash
bash /opt/erp-tpt/scripts/backup/restore.sh latest --anonymize
```
Ce que fait le script :
- Il restaure le dernier export anonymisé de la semaine et réapplique `anonymize.sql`.
- Il lance `odoo neutralize`, qui désactive les e-mails, les tâches planifiées et les connecteurs.
- Il n'y a pas de pièces jointes : elles contiennent des données personnelles.

## Garde-fous intégrés
- `anonymize.sql` refuse de tourner sur une base qui ne s'appelle pas `tpt_staging` ou `tpt_test*`.
- `restore.sh` interdit `--anonymize` en prod, et exige `--anonymize` hors prod.
- `weekly-check.sh` refuse de tourner hors prod. Il vérifie aussi qu'il ne reste aucun e-mail réel avant d'exporter.

## Limites connues (à compléter en phase 3, quand les données réelles existeront)
L'anonymisation couvre :
- les contacts ;
- les comptes bancaires des tiers ;
- les utilisateurs et leurs clés API ;
- les messages ;
- les secrets de paramétrage ;
- les journaux.

Il faudra vérifier les champs stockés qui recopient un nom de client sur les documents (par exemple le nom affiché sur les factures). La règle à suivre : chaque table ajoutée avec des données personnelles s'accompagne d'une mise à jour de `anonymize.sql` et de son test.
