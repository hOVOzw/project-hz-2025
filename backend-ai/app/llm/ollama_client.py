import json
import re
import time
from typing import Any

import requests

from app.core.config import settings


class OllamaClientError(Exception):
    pass


class OllamaClient:
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
    ):
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.qa_model
        self.api_key = api_key if api_key is not None else settings.ollama_api_key
        self._http = self._session()

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "ngrok-skip-browser-warning": "true",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _session(self) -> requests.Session:
        session = requests.Session()
        session.trust_env = False
        return session

    def generate(
        self,
        prompt: str,
        *,
        system: str | None = None,
        think: bool | None = None,
        timeout_sec: int | None = None,
        num_predict: int | None = None,
        temperature: float | None = None,
    ) -> str:

        options: dict[str, Any] = {
            "temperature": temperature if temperature is not None else settings.qa_temperature,
            "num_predict": num_predict if num_predict is not None else settings.qa_num_predict,
        }
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": options,
        }
        if system:
            payload["system"] = system
        if think is not None:
            payload["think"] = bool(think)

        try:
            response = self._http.post(
                f"{self.base_url}/api/generate",
                headers=self._headers(),
                json=payload,
                timeout=timeout_sec if timeout_sec is not None else settings.qa_timeout_sec,
            )
        except requests.RequestException as exc:
            raise OllamaClientError(f"ollama unreachable: {exc}") from exc

        if response.status_code >= 400:
            raise OllamaClientError(f"ollama error {response.status_code}: {response.text[:500]}")

        try:
            data = response.json()
        except ValueError as exc:
            raise OllamaClientError(f"ollama returned non-json response: {response.text[:500]}") from exc

        answer = str(data.get("response") or "").strip()
        if not answer:
            raise OllamaClientError("ollama returned empty response")
        return _strip_thinking(answer)

    def generate_stream(
        self,
        prompt: str,
        *,
        system: str | None = None,
        think: bool | None = None,
        timeout_sec: int | None = None,
    ):
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": True,
            "options": {
                "temperature": settings.qa_temperature,
                "num_predict": settings.qa_num_predict,
            },
        }
        if system:
            payload["system"] = system
        if think is not None:
            payload["think"] = bool(think)

        try:
            response = self._http.post(
                f"{self.base_url}/api/generate",
                headers=self._headers(),
                json=payload,
                timeout=timeout_sec if timeout_sec is not None else settings.qa_timeout_sec,
                stream=True,
            )
        except requests.RequestException as exc:
            raise OllamaClientError(f"ollama unreachable: {exc}") from exc

        if response.status_code >= 400:
            raise OllamaClientError(f"ollama error {response.status_code}: {response.text[:500]}")

        emitted = False
        try:
            for line in response.iter_lines(decode_unicode=True):
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except ValueError as exc:
                    raise OllamaClientError(f"ollama returned non-json stream chunk: {line[:500]}") from exc
                if data.get("error"):
                    raise OllamaClientError(str(data.get("error")))
                chunk = str(data.get("response") or "")
                if chunk:
                    emitted = True
                    yield chunk
                if data.get("done"):
                    break
        finally:
            response.close()

        if not emitted:
            raise OllamaClientError("ollama returned empty response")

    def embed(self, text: str) -> list[float]:
        embeddings = self.embed_many([text])
        if not embeddings:
            raise OllamaClientError("ollama returned empty embedding")
        return embeddings[0]

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        cleaned = [str(text or "").strip() for text in texts if str(text or "").strip()]
        if not cleaned:
            return []

        try:
            embeddings = self._embed_via_endpoint("/api/embed", cleaned)
        except OllamaClientError as exc:
            if not _should_fallback_to_legacy_embeddings(str(exc)):
                raise
            embeddings = self._embed_via_endpoint("/api/embeddings", cleaned)

        if embeddings:
            return embeddings
        raise OllamaClientError("ollama returned empty embedding list")

    def _embed_via_endpoint(self, endpoint: str, texts: list[str]) -> list[list[float]]:
        payload: dict[str, Any]
        if endpoint.endswith("/embed"):
            payload = {"model": self.model, "input": texts}
        else:
            if len(texts) == 1:
                payload = {"model": self.model, "prompt": texts[0]}
            else:
                results: list[list[float]] = []
                for text in texts:
                    results.append(self._embed_via_endpoint(endpoint, [text])[0])
                return results

        response = self._post_embedding(endpoint, payload)

        if response.status_code >= 400:
            raise OllamaClientError(f"ollama embedding error {response.status_code}: {response.text[:500]}")

        try:
            data = response.json()
        except ValueError as exc:
            raise OllamaClientError(
                f"ollama embedding returned non-json response: {response.text[:500]}"
            ) from exc

        if endpoint.endswith("/embed"):
            embeddings = data.get("embeddings") or []
            return [list(map(float, item)) for item in embeddings if isinstance(item, list)]

        embedding = data.get("embedding") or []
        if not isinstance(embedding, list):
            return []
        return [list(map(float, embedding))]

    def _post_embedding(self, endpoint: str, payload: dict[str, Any]) -> requests.Response:
        retry_count = max(1, int(settings.embedding_retry_count))
        backoff_sec = max(0, int(settings.embedding_retry_backoff_sec))
        last_error: Exception | None = None

        for attempt in range(retry_count):
            try:
                response = self._http.post(
                    f"{self.base_url}{endpoint}",
                    headers=self._headers(),
                    json=payload,
                    timeout=settings.embedding_timeout_sec,
                )
            except requests.RequestException as exc:
                last_error = exc
                if attempt + 1 < retry_count:
                    time.sleep(backoff_sec * (attempt + 1))
                    continue
                raise OllamaClientError(f"ollama embedding unreachable: {exc}") from exc

            if response.status_code in {502, 503, 504} and attempt + 1 < retry_count:
                time.sleep(backoff_sec * (attempt + 1))
                continue
            return response

        raise OllamaClientError(f"ollama embedding unreachable: {last_error}")


def _strip_thinking(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE).strip()


def _should_fallback_to_legacy_embeddings(message: str) -> bool:
    lowered = message.lower()
    if "unreachable" in lowered or "ssl" in lowered or "connection" in lowered or "timed out" in lowered:
        return False
    return any(marker in lowered for marker in ("404", "not found", "unsupported", "unknown endpoint"))
