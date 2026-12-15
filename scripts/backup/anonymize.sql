-- Anonymisation d'une copie de la base (staging / tests). NE JAMAIS lancer en prod.
-- Garde la structure, les montants, les quantités et les articles ; remplace les données personnelles.
-- Les sociétés TPT / TPT Négoce (partenaires liés à res_company) sont conservées.
BEGIN;

-- Garde-fou : la prod s'appelle « tpt » ; seules les copies (staging, tests) sont acceptées
DO $$
BEGIN
  IF current_database() !~ '^(tpt_staging|tpt_test.*)$' THEN
    RAISE EXCEPTION 'Base inattendue : %', current_database();
  END IF;
END $$;

-- Contacts (clients, fournisseurs, personnes)
UPDATE res_partner p SET
  name          = CASE WHEN p.is_company THEN 'Société ' || p.id ELSE 'Contact ' || p.id END,
  complete_name = CASE WHEN p.is_company THEN 'Société ' || p.id ELSE 'Contact ' || p.id END,
  email         = CASE WHEN p.email IS NULL THEN NULL ELSE 'contact' || p.id || '@example.invalid' END,
  phone         = CASE WHEN p.phone IS NULL THEN NULL ELSE '+216 00 000 ' || lpad((p.id % 1000)::text, 3, '0') END,
  street        = CASE WHEN p.street IS NULL THEN NULL ELSE p.id || ' rue Anonyme' END,
  street2       = NULL,
  vat           = CASE WHEN p.vat IS NULL THEN NULL ELSE 'ANON' || p.id END,
  comment       = NULL
WHERE p.id NOT IN (SELECT partner_id FROM res_company);

-- Comptes bancaires des tiers
UPDATE res_partner_bank b SET acc_number = 'ANON-' || b.id, sanitized_acc_number = 'ANON' || b.id
WHERE b.partner_id NOT IN (SELECT partner_id FROM res_company);

-- Utilisateurs : identifiants anonymisés, mots de passe et 2FA supprimés, clés API révoquées
UPDATE res_users SET login = 'user' || id || '@example.invalid', password = NULL, totp_secret = NULL
WHERE id > 2;   -- 1 = __system__, 2 = admin (réinitialisé à la main sur staging)
DELETE FROM res_users_apikeys;
DELETE FROM auth_totp_device;

-- Messages et pièces jointes de discussion (peuvent contenir des données personnelles)
UPDATE mail_message SET body = '<p>[anonymisé]</p>' WHERE body IS NOT NULL;
DELETE FROM mail_mail;

-- Secrets de paramétrage (webhooks, intégrations) : vidés
UPDATE ir_config_parameter SET value = 'anonymized'
WHERE key ILIKE '%secret%' OR key ILIKE '%token%' OR key ILIKE '%password%' OR key ILIKE '%api_key%';

-- Journaux d'audit et de connexion : supprimés (contiennent des anciennes valeurs nominatives)
DELETE FROM auditlog_log_line;
DELETE FROM auditlog_log;
DELETE FROM auditlog_http_request;
DELETE FROM auditlog_http_session;
DELETE FROM res_users_log;

COMMIT;
