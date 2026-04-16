"""Seed Postgres with sample customers + shipments used by the demo fixtures."""

from __future__ import annotations

import asyncio
import os
from datetime import date, timedelta

import asyncpg


def _dsn() -> str:
    return (
        f"postgresql://{os.getenv('POSTGRES_USER','freight')}:{os.getenv('POSTGRES_PASSWORD','freight')}"
        f"@{os.getenv('POSTGRES_HOST','localhost')}:{os.getenv('POSTGRES_PORT','5432')}"
        f"/{os.getenv('POSTGRES_DB','freight_voice')}"
    )


CUSTOMERS = [
    ("00.000.000/0001-91", "Loja do Cliente Demo Ltda", "+5511988887777", "premium", "SP"),
    ("11.111.111/0001-11", "Varejo Exemplo SA", "+5521966665555", "enterprise", "RJ"),
    ("22.222.222/0001-22", "Distribuidora Teste EIRELI", "+5541955554444", "standard", "PR"),
]

SHIPMENTS = [
    ("BR0093812", 1, "São Paulo", "Curitiba", 200.0, "rodoviario", "in_transit", date.today() + timedelta(days=1)),
    ("BR0093813", 2, "Rio de Janeiro", "Belo Horizonte", 80.0, "rodoviario", "delivered", date.today() - timedelta(days=1)),
    ("BR0093814", 3, "Curitiba", "Porto Alegre", 500.0, "rodoviario", "delayed", date.today() - timedelta(days=2)),
]

EVENTS = [
    ("BR0093812", "picked", "São Paulo", timedelta(days=-1), "Coleta realizada 09h30"),
    ("BR0093812", "in_transit", "Registro", timedelta(hours=-12), "Em trânsito pela BR-116"),
    ("BR0093812", "in_transit", "Curitiba", timedelta(hours=-2), "Chegou no centro de distribuição de Curitiba"),
    ("BR0093814", "picked", "Curitiba", timedelta(days=-3), "Coleta realizada"),
    ("BR0093814", "delayed", "Florianópolis", timedelta(days=-1), "Atraso por bloqueio na BR-101 — chuva forte"),
]


async def main() -> None:
    conn = await asyncpg.connect(_dsn())
    try:
        for doc, name, phone, tier, region in CUSTOMERS:
            await conn.execute(
                """INSERT INTO app.customer(document, name, phone, tier, region)
                   VALUES($1,$2,$3,$4,$5) ON CONFLICT(document) DO UPDATE
                   SET name=EXCLUDED.name, tier=EXCLUDED.tier""",
                doc, name, phone, tier, region,
            )

        for code, cust_idx, orig, dest, weight, modal, status, eta in SHIPMENTS:
            cust_row = await conn.fetchrow("SELECT id FROM app.customer WHERE document = $1", CUSTOMERS[cust_idx-1][0])
            await conn.execute(
                """INSERT INTO app.shipment(tracking_code, customer_id, origin_city, dest_city,
                                            weight_kg, modal, status, eta)
                   VALUES($1,$2,$3,$4,$5,$6,$7,$8)
                   ON CONFLICT(tracking_code) DO UPDATE SET status=EXCLUDED.status""",
                code, cust_row["id"], orig, dest, weight, modal, status, eta,
            )

        from datetime import datetime, timezone  # noqa: PLC0415
        now = datetime.now(timezone.utc)
        for code, etype, city, offset, notes in EVENTS:
            ship = await conn.fetchrow("SELECT id FROM app.shipment WHERE tracking_code = $1", code)
            await conn.execute(
                """INSERT INTO app.shipment_event(shipment_id, event_type, city, occurred_at, notes)
                   VALUES($1,$2,$3,$4,$5)""",
                ship["id"], etype, city, now + offset, notes,
            )
        print(f"✓ Seeded {len(CUSTOMERS)} customers, {len(SHIPMENTS)} shipments, {len(EVENTS)} events.")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
