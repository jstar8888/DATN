import hashlib
import json
import os
import time
from contextlib import contextmanager, nullcontext
from threading import get_ident
from typing import Generator

import requests
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
_ACTION_OWNER_KEY = "_frontend_action_owner"
_ACTION_DEPTH_KEY = "_frontend_action_depth"
_GET_RESPONSE_CACHE_KEY = "_frontend_get_response_cache"
_GET_RESPONSE_CACHE_TTL_SECONDS = 30
_MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def action_is_running() -> bool:
    return st.session_state.get(_ACTION_OWNER_KEY) is not None


@contextmanager
def action_in_progress() -> Generator[None, None, None]:
    owner = get_ident()
    current_owner = st.session_state.get(_ACTION_OWNER_KEY)
    if current_owner is not None and current_owner != owner:
        raise RuntimeError("Một thao tác khác đang chạy. Vui lòng đợi hoàn tất.")

    st.session_state[_ACTION_OWNER_KEY] = owner
    st.session_state[_ACTION_DEPTH_KEY] = (
        st.session_state.get(_ACTION_DEPTH_KEY, 0) + 1
    )
    try:
        yield
    finally:
        depth = st.session_state[_ACTION_DEPTH_KEY] - 1
        if depth:
            st.session_state[_ACTION_DEPTH_KEY] = depth
        else:
            st.session_state.pop(_ACTION_DEPTH_KEY, None)
            st.session_state.pop(_ACTION_OWNER_KEY, None)


def authenticated_request(
    method: str, url: str, *, cache_get: bool = True, **kwargs
):
    normalized_method = method.upper()
    guard = (
        action_in_progress()
        if normalized_method in _MUTATING_METHODS
        else nullcontext()
    )
    with guard:
        access_token = st.session_state.get("access_token")
        if not access_token:
            raise RuntimeError("Phiên đăng nhập không tồn tại. Vui lòng đăng nhập lại.")

        headers = dict(kwargs.pop("headers", {}))
        headers["Authorization"] = f"Bearer {access_token}"

        should_cache_get = (
            cache_get
            and normalized_method == "GET"
            and not kwargs.get("stream", False)
        )
        cache_key = None
        now = time.monotonic()
        if should_cache_get:
            request_key = json.dumps(
                [url, headers, kwargs],
                sort_keys=True,
                default=str,
            )
            cache_key = hashlib.sha256(request_key.encode("utf-8")).hexdigest()
            cached_responses = st.session_state.get(
                _GET_RESPONSE_CACHE_KEY, {}
            )
            for expired_key, (cached_at, _) in list(cached_responses.items()):
                if now - cached_at >= _GET_RESPONSE_CACHE_TTL_SECONDS:
                    cached_responses.pop(expired_key, None)
            cached_entry = cached_responses.get(cache_key)
            if cached_entry:
                cached_at, cached_response = cached_entry
                if now - cached_at < _GET_RESPONSE_CACHE_TTL_SECONDS:
                    return cached_response

        if normalized_method in _MUTATING_METHODS:
            st.session_state.pop(_GET_RESPONSE_CACHE_KEY, None)

        try:
            response = requests.request(
                normalized_method, url, headers=headers, timeout=15, **kwargs
            )
        except requests.RequestException as exc:
            raise RuntimeError(f"Không thể kết nối tới Backend API: {exc}") from exc
        if not response.ok:
            try:
                detail = response.json().get("detail", response.text)
            except ValueError:
                detail = response.text
            raise RuntimeError(
                f"Backend API trả về {response.status_code}: {detail}"
            )

        if should_cache_get and cache_key is not None:
            cached_responses = st.session_state.setdefault(
                _GET_RESPONSE_CACHE_KEY, {}
            )
            cached_responses[cache_key] = (time.monotonic(), response)

        return response
