"""Small JSON client for job sources: size limit, timeouts and errors that never leak URLs."""

import json
from typing import Any

import httpx

from app.services.jobs.base import SourceError

USER_AGENT = "JobPilotAI/0.1 (student project)"
MAX_RESPONSE_BYTES = 40 * 1024 * 1024  # the free server has 512 MB of RAM


def build_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(60, connect=10),
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        follow_redirects=False,  # endpoints are fixed: a redirect means the API changed
    )


class JobHttp:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client

    async def get(
        self, url: str, params: dict[str, Any] | None = None, *, retry: bool = True
    ) -> Any:
        return await self._request("GET", url, retry=retry, params=params)

    async def post(self, url: str, body: dict[str, Any], *, retry: bool = True) -> Any:
        return await self._request("POST", url, retry=retry, json=body)

    async def _request(self, method: str, url: str, *, retry: bool, **kwargs: Any) -> Any:
        try:
            return await self._once(method, url, **kwargs)
        except httpx.HTTPError as exc:
            if not retry or not isinstance(exc, httpx.TransportError):
                # `from None`: the httpx error holds the request URL, which may carry a key.
                raise SourceError(f"network error ({type(exc).__name__})") from None
        return await self._request(method, url, retry=False, **kwargs)

    async def _once(self, method: str, url: str, **kwargs: Any) -> Any:
        body = bytearray()
        async with self.client.stream(method, url, **kwargs) as response:
            if response.status_code != 200:
                raise SourceError(f"HTTP {response.status_code}")
            async for chunk in response.aiter_bytes():
                body += chunk
                if len(body) > MAX_RESPONSE_BYTES:
                    raise SourceError("response too large")
        try:
            return json.loads(body)
        except ValueError:
            raise SourceError("invalid JSON") from None
