"""Données FICTIVES pour une base de démonstration locale (jamais en production).

Usage (base jetable tpt_demo, voir docs/phases/phase-1.md) :
  docker compose -f compose.yaml -f compose.dev.yaml run --rm -T odoo \
    odoo shell -d tpt_demo --no-http < scripts/dev/demo_data.py
"""
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import fields

assert env.cr.dbname.startswith("tpt_demo"), "Données fictives : base tpt_demo uniquement"

tpt = env.ref("base.main_company")
negoce = env.ref("tpt_base.company_tpt_negoce")
today = fields.Date.context_today(env.user)

CLIENTS = [
    ("Société Ben Salah SARL", "Sfax"), ("Atelier El Amal", "Sousse"), ("Imprimerie Carthage", "Tunis"),
    ("Clinique Les Oliviers", "Nabeul"), ("Lycée Pilote Ariana", "Ariana"), ("Textiles Medina", "Monastir"),
]
partners = env["res.partner"].create([
    {"name": n, "city": c, "is_company": True, "email": f"contact@exemple-{i}.test"} for i, (n, c) in enumerate(CLIENTS)
])

PRODUCTS = [
    ("Imprimante 3D FDM 220", 2450.0), ("Filament PLA 1 kg", 65.0), ("Filament PETG 1 kg", 75.0),
    ("Buse 0,4 mm", 18.5), ("Plateau magnétique", 89.0), ("Tissu coton 1,50 m (rouleau)", 320.0),
    ("Fil polyester (cône)", 12.0), ("Machine à coudre industrielle", 3900.0),
]
products = env["product.product"].create([
    {"name": n, "list_price": p, "standard_price": round(p * 0.6, 3), "type": "consu", "is_storable": True}
    for n, p in PRODUCTS
])

def invoice(company, partner, lines, date, due_days=30, post=True):
    move = env["account.move"].with_company(company).create({
        "move_type": "out_invoice",
        "partner_id": partner.id,
        "invoice_date": date,
        "invoice_date_due": date + timedelta(days=due_days),
        "invoice_line_ids": [(0, 0, {"product_id": p.id, "quantity": q, "price_unit": p.list_price}) for p, q in lines],
    })
    if post:
        move.action_post()
    return move

# Six mois de factures sur les deux sociétés
for m in range(5, -1, -1):
    d = (today - relativedelta(months=m)).replace(day=min(10, today.day))
    invoice(tpt, partners[m % 6], [(products[1], 10 + m), (products[3], 5)], d)
    invoice(tpt, partners[(m + 2) % 6], [(products[0], 1 + (m % 2))], d + timedelta(days=2) if m else d)
    invoice(negoce, partners[(m + 4) % 6], [(products[5], 3 + m), (products[6], 20)], d)
    invoice(negoce, partners[(m + 1) % 6], [(products[7], 1)], d)

# Quelques factures en retard (échéance dépassée, non payées)
invoice(tpt, partners[2], [(products[4], 6)], today - timedelta(days=45), due_days=15)
invoice(negoce, partners[3], [(products[5], 4)], today - timedelta(days=40), due_days=10)

# Devis en cours
for p, prods in ((partners[0], [products[0], products[2]]), (partners[4], [products[1]]), (partners[5], [products[5]])):
    env["sale.order"].with_company(tpt).create({
        "partner_id": p.id,
        "order_line": [(0, 0, {"product_id": x.id, "product_uom_qty": 2}) for x in prods],
    })

# Stock initial pour une partie des produits (les autres apparaissent en rupture)
stock = env.ref("stock.stock_location_stock")
for p, qty in zip(products[:5], (4, 120, 80, 200, 15)):
    env["stock.quant"].with_company(tpt)._update_available_quantity(p, stock, qty)

env.cr.commit()
print("DEMO OK", len(partners), "clients,", len(products), "produits")
