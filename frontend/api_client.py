import os
from contextlib import contextmanager, nullcontext
from threading import get_ident
from typing import Generator

import requests
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
_ACTION_OWNER_KEY = "_frontend_action_owner"
_ACTION_DEPTH_KEY = "_frontend_action_depth"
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


def authenticated_request(method: str, url: str, **kwargs):
    guard = (
        action_in_progress()
        if method.upper() in _MUTATING_METHODS
        else nullcontext()
    )
    with guard:
        access_token = st.session_state.get("access_token")
        if not access_token:
            raise RuntimeError("Phiên đăng nhập không tồn tại. Vui lòng đăng nhập lại.")

        headers = dict(kwargs.pop("headers", {}))
        headers["Authorization"] = f"Bearer {access_token}"
        try:
            response = requests.request(
                method, url, headers=headers, timeout=15, **kwargs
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
        return response
