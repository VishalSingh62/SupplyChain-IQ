from __future__ import annotations

import os
from typing import Any

import httpx
import streamlit as st


class BackendUnavailableError(Exception):
    """Raised when the FastAPI backend cannot be reached."""


class ApiError(Exception):
    """Raised when the FastAPI backend returns a 4xx/5xx response."""

    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


def resolve_api_base_url() -> str:
    """Resolve API base URL from session override, Streamlit secrets, env var, or local default."""
    if st.session_state.get("api_base_url"):
        return str(st.session_state["api_base_url"]).rstrip("/")
    try:
        if "API_BASE_URL" in st.secrets:
            return str(st.secrets["API_BASE_URL"]).rstrip("/")
    except Exception:
        pass
    env_url = os.getenv("API_BASE_URL") or os.getenv("VITE_API_BASE_URL")
    if env_url:
        return env_url.rstrip("/")
    return "http://127.0.0.1:8000"


def _auth_headers() -> dict[str, str]:
    token = st.session_state.get("auth_token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def api_request(
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: float = 20.0,
) -> Any:
    base_url = resolve_api_base_url()
    url = f"{base_url}{path}"
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.request(
                method=method,
                url=url,
                params=params,
                json=json_body,
                headers=_auth_headers(),
            )
    except (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError) as exc:
        raise BackendUnavailableError(
            f"Unable to reach SupplyChain IQ FastAPI backend at {base_url}. "
            "Ensure the backend server is running and API_BASE_URL is configured."
        ) from exc

    if resp.status_code == 401:
        st.session_state.pop("auth_token", None)
        st.session_state.pop("current_user", None)
        raise ApiError("Session expired or invalid credentials. Please sign in again.", 401)

    if not resp.is_success:
        detail = f"API request failed ({resp.status_code})"
        try:
            detail = resp.json().get("detail", detail)
        except Exception:
            pass
        raise ApiError(detail, resp.status_code)

    return resp.json()


def api_download(path: str, timeout: float = 30.0) -> bytes:
    base_url = resolve_api_base_url()
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.get(f"{base_url}{path}", headers=_auth_headers())
    except (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError) as exc:
        raise BackendUnavailableError(f"Cannot connect to backend at {base_url}.") from exc
    if not resp.is_success:
        raise ApiError(f"Export failed ({resp.status_code})", resp.status_code)
    return resp.content


def api_upload_csv(
    path: str,
    file_name: str,
    file_bytes: bytes,
    dataset_type: str,
    retrain_models: bool,
    timeout: float = 120.0,
) -> Any:
    base_url = resolve_api_base_url()
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(
                f"{base_url}{path}",
                headers=_auth_headers(),
                files={"file": (file_name, file_bytes, "text/csv")},
                data={
                    "dataset_type": dataset_type,
                    "retrain_models": str(retrain_models).lower(),
                },
            )
    except (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError) as exc:
        raise BackendUnavailableError(f"Cannot connect to backend at {base_url}.") from exc

    if not resp.is_success:
        detail = f"Upload failed ({resp.status_code})"
        try:
            detail = resp.json().get("detail", detail)
        except Exception:
            pass
        raise ApiError(detail, resp.status_code)
    return resp.json()


def check_backend_health() -> tuple[bool, str]:
    base_url = resolve_api_base_url()
    try:
        with httpx.Client(timeout=4.0) as client:
            r = client.get(f"{base_url}/api/health")
            if r.status_code == 200:
                return True, f"Connected ({base_url})"
            return False, f"HTTP {r.status_code} at {base_url}"
    except Exception:
        return False, f"Offline ({base_url})"
