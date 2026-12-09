import re
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

from langchain_core.messages import HumanMessage, SystemMessage

from agents.configurable_llm import ConfigurableChatModel


class ConfigurableChatModelTests(unittest.TestCase):
    def test_query_rewriter_ollama_does_not_receive_datetime_system_message(self):
        original_messages = [
            SystemMessage(content="Rewrite the query."),
            HumanMessage(content="What date is it?"),
        ]
        model = Mock()
        model.invoke.return_value = SimpleNamespace(content="response")

        with (
            patch(
                "agents.configurable_llm._read_config",
                return_value={
                    "agents": {"query_rewriter": "ollama"},
                    "temperatures": {"query_rewriter": 0.1},
                },
            ),
            patch("agents.configurable_llm.ChatOllama", return_value=model),
        ):
            chat = ConfigurableChatModel("query_rewriter", temperature=0.1)
            chat.invoke(original_messages)

        self.assertEqual(model.invoke.call_args.args[0], original_messages)

    def test_invoke_adds_current_vietnam_datetime_as_system_message(self):
        timezone_vietnam = timezone(timedelta(hours=7))
        original_messages = [
            SystemMessage(content="Model instructions"),
            HumanMessage(content="What date is it?"),
        ]
        model = Mock()
        model.invoke.return_value = SimpleNamespace(content="response")

        with (
            patch(
                "agents.configurable_llm._read_config",
                return_value={
                    "agents": {"sql_validator": "groq"},
                    "temperatures": {"sql_validator": 0.0},
                },
            ),
            patch("agents.configurable_llm.ChatGroq", return_value=model),
        ):
            chat = ConfigurableChatModel("sql_validator", temperature=0.0)
            before_invoke = datetime.now(timezone_vietnam)
            chat.invoke(original_messages)
            after_invoke = datetime.now(timezone_vietnam)

        invoked_messages = model.invoke.call_args.args[0]
        self.assertIsInstance(invoked_messages[0], SystemMessage)
        match = re.search(
            r"Thời gian hiện tại: (.+) "
            r"\(múi giờ Việt Nam, UTC\+07:00\)",
            invoked_messages[0].content,
        )
        self.assertIsNotNone(match)
        injected_datetime = datetime.fromisoformat(match.group(1))
        self.assertGreaterEqual(injected_datetime, before_invoke.replace(microsecond=0))
        self.assertLessEqual(injected_datetime, after_invoke.replace(microsecond=0))
        self.assertEqual(invoked_messages[1:], original_messages)
        self.assertEqual(len(original_messages), 2)


if __name__ == "__main__":
    unittest.main()
