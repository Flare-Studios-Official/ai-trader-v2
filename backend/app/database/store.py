from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import httpx

from app.config import Settings

logger = logging.getLogger(__name__)


class SupabaseRestClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.enabled = settings.supabase_configured

    def _headers(self, prefer: str = "return=representation") -> Dict[str, str]:
        return {
            "apikey": self.settings.supabase_service_key,
            "Authorization": f"Bearer {self.settings.supabase_service_key}",
            "Content-Type": "application/json",
            "Prefer": prefer,
        }

    async def ping(self) -> bool:
        if not self.enabled:
            return False
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(
                    f"{self.settings.supabase_url}/rest/v1/paper_accounts?select=account_mode&limit=1",
                    headers=self._headers("return=minimal"),
                )
            return resp.status_code == 200
        except Exception:
            return False

    async def select(self, table: str, params: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
        if not self.enabled:
            return []
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{self.settings.supabase_url}/rest/v1/{table}",
                headers=self._headers(),
                params=params or {},
            )
            resp.raise_for_status()
            return list(resp.json())

    async def upsert(
        self, table: str, payload: Dict[str, Any] | List[Dict[str, Any]], on_conflict: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if not self.enabled:
            return []
        params = {"on_conflict": on_conflict} if on_conflict else {}
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                f"{self.settings.supabase_url}/rest/v1/{table}",
                headers=self._headers("resolution=merge-duplicates,return=representation"),
                params=params,
                json=payload,
            )
            resp.raise_for_status()
            return list(resp.json())

    async def rpc(self, fn_name: str, args: Dict[str, Any]) -> Any:
        if not self.enabled:
            return None
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                f"{self.settings.supabase_url}/rest/v1/rpc/{fn_name}",
                headers=self._headers(),
                json=args,
            )
            resp.raise_for_status()
            return resp.json()
