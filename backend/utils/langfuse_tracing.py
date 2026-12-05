import os
from typing import Any

from dotenv import load_dotenv


def build_langfuse_config(
    workflow_name: str,
    run_id: str,
    session_id: str | None = None,
) -> dict[str, Any]:
    load_dotenv()
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY")

    if not public_key and not secret_key:
        return {}
    if not public_key or not secret_key:
        raise RuntimeError(
            "Cần cấu hình cả LANGFUSE_PUBLIC_KEY và LANGFUSE_SECRET_KEY."
        )

    from langfuse import get_client
    from langfuse.langchain import CallbackHandler

    get_client()
    return {
        "callbacks": [CallbackHandler()],
        "run_name": workflow_name,
        "metadata": {
            "langfuse_session_id": session_id or run_id,
            "langfuse_tags": ["datn", workflow_name],
            "workflow_run_id": run_id,
        },
    }
