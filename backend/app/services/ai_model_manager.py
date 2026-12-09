"""Centralized Open-Weight, Cloud, and Deterministic Fallback AI Model Manager."""

import base64
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ModelConfiguration


MODEL_CATALOG_METADATA: Dict[str, Dict[str, Any]] = {
    "qwen2.5:7b": {
        "provider": "ollama",
        "model_type": "reasoning",
        "is_local": True,
        "license_info": "Apache-2.0 (Qwen2.5-7B-Instruct — verify Ollama model card)",
        "recommended_ram_gb": 8,
    },
    "qwen2.5:3b": {
        "provider": "ollama",
        "model_type": "reasoning",
        "is_local": True,
        "license_info": "Qwen Research License (Qwen2.5-3B — non-OSI; check usage terms)",
        "recommended_ram_gb": 4,
    },
    "llama3.1:8b": {
        "provider": "ollama",
        "model_type": "reasoning",
        "is_local": True,
        "license_info": "Meta Llama 3.1 Community License (open-weight, not OSI open source)",
        "recommended_ram_gb": 8,
    },
    "qwen2.5vl:3b": {
        "provider": "ollama",
        "model_type": "vision",
        "is_local": True,
        "license_info": "Qwen Research License (Qwen2.5-VL-3B — verify model card)",
        "recommended_ram_gb": 6,
    },
    "bge-m3": {
        "provider": "ollama",
        "model_type": "embedding",
        "is_local": True,
        "license_info": "MIT License (BAAI/bge-m3)",
        "recommended_ram_gb": 2,
    },
    "gemini-2.0-flash": {
        "provider": "gemini",
        "model_type": "reasoning",
        "is_local": False,
        "license_info": "Proprietary Cloud API (Google Gemini — optional fallback)",
        "recommended_ram_gb": 0,
    },
    "gpt-4o-mini": {
        "provider": "openai",
        "model_type": "reasoning",
        "is_local": False,
        "license_info": "Proprietary Cloud API (OpenAI — optional fallback)",
        "recommended_ram_gb": 0,
    },
    "deterministic-rules-v1": {
        "provider": "deterministic",
        "model_type": "deterministic",
        "is_local": True,
        "license_info": "Project Built-in Deterministic Logic (MIT / Zero External Dependency)",
        "recommended_ram_gb": 0,
    },
}


def _extract_json(text: str) -> Optional[Dict[str, Any]]:
    """Safely parse JSON from an LLM response, stripping markdown fences if present."""
    if not text:
        return None
    cleaned = text.strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    match = re.search(r"\{[\s\S]*\}", cleaned)
    if match:
        try:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
    return None


class AIModelManager:
    """Manages local Ollama models, optional cloud APIs, and deterministic fallback."""

    def get_installed_ollama_models(self, base_url: Optional[str] = None) -> Dict[str, Any]:
        """Query Ollama `/api/tags` to inspect actually installed local models."""
        url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        try:
            with httpx.Client(timeout=2.0) as client:
                resp = client.get(f"{url}/api/tags")
                resp.raise_for_status()
                data = resp.json()
            models = [
                {
                    "name": m.get("name"),
                    "size_gb": round(float(m.get("size", 0)) / (1024**3), 2),
                    "modified_at": m.get("modified_at"),
                }
                for m in data.get("models", [])
            ]
            return {
                "reachable": True,
                "endpoint": url,
                "models": models,
                "error": None,
            }
        except Exception as exc:
            return {
                "reachable": False,
                "endpoint": url,
                "models": [],
                "error": f"Ollama endpoint not reachable at {url}: {type(exc).__name__}",
            }

    def get_active_config(self, db: Session, agent_name: str = "__ACTIVE_DEFAULT__") -> ModelConfiguration:
        cfg = db.query(ModelConfiguration).filter(ModelConfiguration.agent_name == agent_name).first()
        if cfg:
            return cfg
        default_cfg = (
            db.query(ModelConfiguration)
            .filter(ModelConfiguration.agent_name == "__ACTIVE_DEFAULT__")
            .first()
        )
        if default_cfg:
            return default_cfg
        # Create emergency default row if seed hasn't run
        cfg = ModelConfiguration(
            agent_name="__ACTIVE_DEFAULT__",
            provider="ollama",
            model_name=settings.OLLAMA_MODEL,
            endpoint_url=settings.OLLAMA_BASE_URL,
            model_type="reasoning",
            license_info=MODEL_CATALOG_METADATA.get(settings.OLLAMA_MODEL, {}).get(
                "license_info", "Open-weight / verify license"
            ),
            is_local=True,
            is_active=True,
        )
        db.add(cfg)
        db.flush()
        return cfg

    def record_metric(
        self,
        db: Session,
        agent_name: str,
        latency_ms: int,
        success: bool,
        status_note: str,
    ) -> None:
        cfg = db.query(ModelConfiguration).filter(ModelConfiguration.agent_name == agent_name).first()
        if not cfg:
            return
        prev_total = cfg.total_executions or 0
        new_total = prev_total + 1
        cfg.total_executions = new_total
        if not success:
            cfg.failed_executions = (cfg.failed_executions or 0) + 1
        else:
            cfg.last_success_at = datetime.now(timezone.utc)
        cfg.avg_response_ms = round(
            (((cfg.avg_response_ms or 0.0) * prev_total) + latency_ms) / new_total, 2
        )
        cfg.last_status = status_note[:64]

    def test_connection(
        self,
        provider: str,
        model_name: str,
        endpoint_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Verify live connectivity and model availability without leaking secrets."""
        t0 = time.perf_counter()
        if provider == "deterministic":
            return {
                "ok": True,
                "provider": "deterministic",
                "model_name": "deterministic-rules-v1",
                "latency_ms": 1,
                "message": "Deterministic rule-based & optimization engine is always online.",
            }

        if provider == "ollama":
            url = (endpoint_url or settings.OLLAMA_BASE_URL).rstrip("/")
            tags = self.get_installed_ollama_models(url)
            if not tags["reachable"]:
                return {
                    "ok": False,
                    "provider": "ollama",
                    "model_name": model_name,
                    "latency_ms": int((time.perf_counter() - t0) * 1000),
                    "message": tags["error"],
                }
            installed_names = [m["name"] for m in tags["models"]]
            if model_name not in installed_names and f"{model_name}:latest" not in installed_names:
                return {
                    "ok": False,
                    "provider": "ollama",
                    "model_name": model_name,
                    "installed_models": installed_names,
                    "latency_ms": int((time.perf_counter() - t0) * 1000),
                    "message": (
                        f"Ollama is running, but '{model_name}' is not installed. "
                        f"Run `ollama pull {model_name}` or use deterministic fallback."
                    ),
                }
            return {
                "ok": True,
                "provider": "ollama",
                "model_name": model_name,
                "installed_models": installed_names,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "message": f"Connected to Ollama at {url}; model '{model_name}' is available.",
            }

        if provider == "gemini":
            if not settings.GEMINI_API_KEY:
                return {
                    "ok": False,
                    "provider": "gemini",
                    "model_name": model_name,
                    "latency_ms": int((time.perf_counter() - t0) * 1000),
                    "message": "GEMINI_API_KEY is not configured. Falling back to local/deterministic mode.",
                }
            return {
                "ok": True,
                "provider": "gemini",
                "model_name": model_name,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "message": "Gemini API key is configured (credentials masked).",
            }

        if provider == "openai":
            if not settings.OPENAI_API_KEY:
                return {
                    "ok": False,
                    "provider": "openai",
                    "model_name": model_name,
                    "latency_ms": int((time.perf_counter() - t0) * 1000),
                    "message": "OPENAI_API_KEY is not configured. Falling back to local/deterministic mode.",
                }
            return {
                "ok": True,
                "provider": "openai",
                "model_name": model_name,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "message": "OpenAI API key is configured (credentials masked).",
            }

        return {
            "ok": False,
            "provider": provider,
            "model_name": model_name,
            "latency_ms": 0,
            "message": f"Unsupported provider: {provider}",
        }

    def _call_ollama(
        self,
        prompt: str,
        model_name: str,
        endpoint_url: str,
        image_path: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        url = endpoint_url.rstrip("/")
        # Verify model tag exists before invoking generate so we don't hang or trigger auto-pulls
        tags = self.get_installed_ollama_models(url)
        if not tags["reachable"]:
            return None
        installed = {m["name"] for m in tags["models"]}
        if model_name not in installed and f"{model_name}:latest" not in installed:
            return None

        payload: Dict[str, Any] = {
            "model": model_name,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.1},
        }
        if image_path and Path(image_path).is_file():
            encoded = base64.b64encode(Path(image_path).read_bytes()).decode("ascii")
            payload["images"] = [encoded]

        try:
            with httpx.Client(timeout=18.0) as client:
                resp = client.post(f"{url}/api/generate", json=payload)
                resp.raise_for_status()
                body = resp.json()
            parsed = _extract_json(body.get("response", ""))
            return parsed
        except Exception:
            return None

    def _call_gemini(self, prompt: str, model_name: str) -> Optional[Dict[str, Any]]:
        if not settings.GEMINI_API_KEY:
            return None
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
        try:
            with httpx.Client(timeout=12.0) as client:
                resp = client.post(
                    url,
                    params={"key": settings.GEMINI_API_KEY},
                    json={
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
                    },
                )
                resp.raise_for_status()
                data = resp.json()
            text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
            return _extract_json(text)
        except Exception:
            return None

    def _call_openai(self, prompt: str, model_name: str) -> Optional[Dict[str, Any]]:
        if not settings.OPENAI_API_KEY:
            return None
        try:
            with httpx.Client(timeout=12.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json={
                        "model": model_name,
                        "messages": [
                            {"role": "system", "content": "Respond strictly in valid JSON."},
                            {"role": "user", "content": prompt},
                        ],
                        "response_format": {"type": "json_object"},
                        "temperature": 0.1,
                    },
                )
                resp.raise_for_status()
                data = resp.json()
            text = data["choices"][0]["message"]["content"]
            return _extract_json(text)
        except Exception:
            return None

    def run_structured_reasoning(
        self,
        db: Session,
        agent_name: str,
        prompt: str,
        fallback_fn,
        image_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute AI reasoning using priority: Local Ollama -> Cloud (if enabled) -> Deterministic Fallback."""
        t0 = time.perf_counter()
        cfg = self.get_active_config(db, agent_name)
        priorities = [p.strip() for p in settings.AI_PROVIDER_PRIORITY.split(",") if p.strip()]

        # Honor explicit deterministic selection immediately
        if cfg.provider == "deterministic":
            result = fallback_fn()
            latency = max(1, int((time.perf_counter() - t0) * 1000))
            self.record_metric(db, agent_name, latency, True, "Deterministic Fallback")
            return {
                "data": result,
                "execution_mode": "deterministic_fallback",
                "model_used": "deterministic-rules-v1",
                "latency_ms": latency,
            }

        # 1. Try local Ollama first if configured or in priority
        if "local" in priorities and cfg.provider == "ollama":
            model_to_use = settings.OLLAMA_VISION_MODEL if image_path else cfg.model_name
            llm_out = self._call_ollama(
                prompt=prompt,
                model_name=model_to_use,
                endpoint_url=cfg.endpoint_url or settings.OLLAMA_BASE_URL,
                image_path=image_path,
            )
            if llm_out is not None:
                latency = max(1, int((time.perf_counter() - t0) * 1000))
                self.record_metric(db, agent_name, latency, True, f"Ollama ({model_to_use})")
                return {
                    "data": llm_out,
                    "execution_mode": "local_ollama",
                    "model_used": model_to_use,
                    "latency_ms": latency,
                }

        # 2. Try optional cloud provider if configured
        if "cloud" in priorities:
            if (cfg.provider == "gemini" or settings.GEMINI_API_KEY) and settings.GEMINI_API_KEY:
                gem_out = self._call_gemini(prompt, settings.GEMINI_MODEL)
                if gem_out is not None:
                    latency = max(1, int((time.perf_counter() - t0) * 1000))
                    self.record_metric(db, agent_name, latency, True, f"Cloud Gemini")
                    return {
                        "data": gem_out,
                        "execution_mode": "cloud_api",
                        "model_used": settings.GEMINI_MODEL,
                        "latency_ms": latency,
                    }
            if (cfg.provider == "openai" or settings.OPENAI_API_KEY) and settings.OPENAI_API_KEY:
                oai_out = self._call_openai(prompt, settings.OPENAI_MODEL)
                if oai_out is not None:
                    latency = max(1, int((time.perf_counter() - t0) * 1000))
                    self.record_metric(db, agent_name, latency, True, "Cloud OpenAI")
                    return {
                        "data": oai_out,
                        "execution_mode": "cloud_api",
                        "model_used": settings.OPENAI_MODEL,
                        "latency_ms": latency,
                    }

        # 3. Deterministic rule-based fallback (always succeeds cleanly)
        result = fallback_fn()
        latency = max(1, int((time.perf_counter() - t0) * 1000))
        self.record_metric(db, agent_name, latency, True, "Deterministic Fallback")
        return {
            "data": result,
            "execution_mode": "deterministic_fallback",
            "model_used": "deterministic-rules-v1",
            "latency_ms": latency,
        }


ai_model_manager = AIModelManager()
