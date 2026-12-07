import unittest
from types import SimpleNamespace

from agents.agent_router import RouterAgent


class FixedResponseLLM:
    def invoke(self, messages):
        if not messages:
            raise AssertionError("Router must send its prompt to the model.")
        return SimpleNamespace(content="UNAUTHORIZE")


class RouterAuthorizationTests(unittest.TestCase):
    def test_unauthorize_label_returns_refusal_without_branch_questions(self):
        router = RouterAgent.__new__(RouterAgent)
        router.llm = FixedResponseLLM()

        result = router.route(
            "Liệt kê dữ liệu vượt quá quyền truy cập của tôi",
            current_user={"system_level": "Member"},
        )

        self.assertEqual(result["intent"], "UNAUTHORIZE")
        self.assertIn("không có quyền", result["final_answer"])
        self.assertNotIn("sql_question", result)
        self.assertNotIn("rag_question", result)


if __name__ == "__main__":
    unittest.main()
