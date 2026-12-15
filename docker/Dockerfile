# syntax=docker/dockerfile:1
# Étape 1 : récupérer les modules OCA aux commits figés
FROM alpine:3.25.0 AS oca
RUN apk add --no-cache git
COPY docker/oca-repos.txt /tmp/oca-repos.txt
RUN set -eu; mkdir -p /oca; \
    grep -vE '^\s*(#|$)' /tmp/oca-repos.txt | while read -r repo sha; do \
      git init -q "/oca/$repo"; \
      git -C "/oca/$repo" fetch -q --depth 1 "https://github.com/OCA/$repo.git" "$sha"; \
      git -C "/oca/$repo" checkout -q FETCH_HEAD; \
      rm -rf "/oca/$repo/.git" "/oca/$repo/setup"; \
    done

# Étape 2 : image Odoo officielle figée par date
FROM odoo:19.0-20261203
USER root
# Dépendances Python des modules OCA utilisés (queue_job, report_xlsx)
RUN pip3 install --no-cache-dir --break-system-packages \
      "openupgradelib==3.13.7" "xlsxwriter==3.3.6"
COPY --from=oca --chown=odoo:odoo /oca /mnt/oca
COPY --chown=odoo:odoo addons /mnt/tpt-addons
COPY --chown=odoo:odoo config/odoo.conf.tmpl /etc/odoo/odoo.conf.tmpl
COPY docker/render_config.py /usr/local/bin/render_config.py
COPY docker/tpt-entrypoint.sh /usr/local/bin/tpt-entrypoint.sh
RUN chmod 0755 /usr/local/bin/tpt-entrypoint.sh /usr/local/bin/render_config.py

USER odoo
ENTRYPOINT ["/usr/local/bin/tpt-entrypoint.sh"]
CMD ["odoo"]
