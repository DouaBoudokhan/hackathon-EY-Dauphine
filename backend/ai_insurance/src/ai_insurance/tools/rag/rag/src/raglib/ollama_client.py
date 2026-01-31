from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import httpx


@dataclass(frozen=True)
class OllamaClient:
    base_url: str = "http://localhost:11434"
    timeout_s: float = 180.0

    def _url(self, path: str) -> str:
        return self.base_url.rstrip("/") + path

    def embed(self, *, model: str, text: str) -> List[float]:
        """Returns a single embedding vector.

        Supports both Ollama endpoints used across versions:
        - POST /api/embeddings  {model, prompt}
        - POST /api/embed       {model, input}
        """
        with httpx.Client(timeout=self.timeout_s) as client:
            # Try newer endpoint first
            try:
                res = client.post(
                    self._url("/api/embed"),
                    json={"model": model, "input": text},
                )
                res.raise_for_status()
                data: Dict[str, Any] = res.json()
                # Newer format: {"embeddings": [[...]]}
                if isinstance(data.get("embeddings"), list) and data["embeddings"]:
                    return list(map(float, data["embeddings"][0]))
            except httpx.HTTPStatusError:
                pass

            res = client.post(
                self._url("/api/embeddings"),
                json={"model": model, "prompt": text},
            )
            res.raise_for_status()
            data = res.json()
            return list(map(float, data.get("embedding") or []))

    def chat(
        self,
        *,
        model: str,
        messages: List[Dict[str, str]],
        options: Optional[Dict[str, Any]] = None,
    ) -> str:
        payload: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
        }
        if options:
            payload["options"] = options

        with httpx.Client(timeout=self.timeout_s) as client:
            res = client.post(self._url("/api/chat"), json=payload)
            res.raise_for_status()
            data: Dict[str, Any] = res.json()

        msg = data.get("message") or {}
        return str(msg.get("content") or "")
