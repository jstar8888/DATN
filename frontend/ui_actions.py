import streamlit as st

from api_client import action_is_running


def action_button(*args, **kwargs):
    kwargs["disabled"] = kwargs.get("disabled", False) or action_is_running()
    return st.button(*args, **kwargs)


def sidebar_action_button(*args, **kwargs):
    kwargs["disabled"] = kwargs.get("disabled", False) or action_is_running()
    return st.sidebar.button(*args, **kwargs)


def action_form_submit_button(*args, **kwargs):
    kwargs["disabled"] = kwargs.get("disabled", False) or action_is_running()
    return st.form_submit_button(*args, **kwargs)


def action_chat_input(*args, **kwargs):
    kwargs["disabled"] = kwargs.get("disabled", False) or action_is_running()
    return st.chat_input(*args, **kwargs)
