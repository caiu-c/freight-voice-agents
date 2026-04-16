"""CRM tool — reads/writes customer + shipment rows.

Points at the `app.*` tables seeded by `scripts/postgres-init.sql`. Real
deployments would point this at Salesforce/HubSpot via their SDK; the tool
contract stays identical.
"""

from __future__ import annotations

import os
from typing import Literal

import asyncpg
from crewai.tools import BaseTool
from pydantic import BaseModel, Field


def _dsn() -> str:
    return (
        f"postgresql://{os.getenv('POSTGRES_USER','freight')}:{os.getenv('POSTGRES_PASSWORD','freight')}"
        f"@{os.getenv('POSTGRES_HOST','postgres')}:{os.getenv('POSTGRES_PORT','5432')}"
        f"/{os.getenv('POSTGRES_DB','freight_voice')}"
    )


class CRMArgs(BaseModel):
    action: Literal["lookup_customer", "lookup_shipment", "create_ticket"] = Field(
        ..., description="Qual operação executar."
    )
    document: str | None = Field(None, description="CPF/CNPJ para lookup_customer.")
    tracking_code: str | None = Field(None, description="Código de rastreio para lookup_shipment.")
    ticket_subject: str | None = Field(None, description="Assunto para create_ticket.")
    ticket_body: str | None = Field(None, description="Corpo para create_ticket.")
    customer_id: int | None = Field(None, description="ID de cliente para create_ticket.")


class CRMClientTool(BaseTool):
    name: str = "crm_client"
    description: str = (
        "Consulta e grava dados no CRM. Ações suportadas: "
        "lookup_customer(document), lookup_shipment(tracking_code), "
        "create_ticket(customer_id, ticket_subject, ticket_body)."
    )
    args_schema: type[BaseModel] = CRMArgs

    def _run(self, action: str, **kwargs) -> dict:
        import asyncio  # noqa: PLC0415
        return asyncio.run(self._arun(action, **kwargs))

    async def _arun(self, action: str, **kwargs) -> dict:
        conn = await asyncpg.connect(_dsn())
        try:
            if action == "lookup_customer":
                row = await conn.fetchrow(
                    "SELECT id, name, tier, region FROM app.customer WHERE document = $1",
                    kwargs.get("document"),
                )
                return dict(row) if row else {"found": False}

            if action == "lookup_shipment":
                row = await conn.fetchrow(
                    """SELECT s.*, c.name AS customer_name
                       FROM app.shipment s JOIN app.customer c ON c.id = s.customer_id
                       WHERE s.tracking_code = $1""",
                    kwargs.get("tracking_code"),
                )
                if not row:
                    return {"found": False}
                events = await conn.fetch(
                    "SELECT event_type, city, occurred_at, notes FROM app.shipment_event WHERE shipment_id = $1 ORDER BY occurred_at DESC LIMIT 10",
                    row["id"],
                )
                return {"shipment": dict(row), "events": [dict(e) for e in events]}

            if action == "create_ticket":
                # Real system: write to ticketing table. Here we just echo success.
                return {
                    "created": True,
                    "ticket_id": f"T-{abs(hash(str(kwargs))) % 1_000_000:06d}",
                    "subject": kwargs.get("ticket_subject"),
                }

            return {"error": "unknown_action", "action": action}
        finally:
            await conn.close()
