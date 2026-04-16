"""Tracking tool — thin wrapper over CRM's shipment lookup.

Kept separate so the crew designs can evolve: eventually tracking moves to a
dedicated telemetry source (IoT gateway on trucks) and this tool shim stays
stable.
"""

from __future__ import annotations

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from agents.tools.crm_client import CRMClientTool


class TrackingArgs(BaseModel):
    tracking_code: str = Field(..., description="Código de rastreio (ex: 'BR0093812').")


class TrackingClientTool(BaseTool):
    name: str = "tracking_client"
    description: str = "Busca status e histórico de eventos de uma remessa pelo código de rastreio."
    args_schema: type[BaseModel] = TrackingArgs

    def _run(self, tracking_code: str) -> dict:
        return CRMClientTool()._run(action="lookup_shipment", tracking_code=tracking_code)
