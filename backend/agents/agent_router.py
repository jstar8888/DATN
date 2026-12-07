
import json
from typing import Any, Mapping

from langchain_core.messages import HumanMessage, SystemMessage
from agents.configurable_llm import ConfigurableChatModel
from utils.event_bus import global_event_bus
from utils.llm_usage import extract_token_usage
from agents.guardrails import HRSemanticScopeDefinition


class RouterAgent:

    def __init__(self):
        self.llm = ConfigurableChatModel(
            "router",
            temperature=0.1,
            reasoning=False,
        )

    def route(
        self,
        user_question: str,
        run_id: str | None = None,
        semantic_context: str | None = None,
        current_user: Mapping[str, Any] | None = None,
    ) -> dict[str, str]:
        
        # Lấy ngữ cảnh hệ thống và ranh giới nghiệp vụ từ Guardrail
        base_context = semantic_context or HRSemanticScopeDefinition.get_semantic_system_prompt_context()
        current_user_context = (
            json.dumps(dict(current_user), ensure_ascii=False)
            if current_user
            else "Không có thông tin người dùng hiện tại."
        )

        prompt = f"""
/no_think

{base_context}

Người dùng hiện tại (ngữ cảnh đáng tin cậy từ backend):
{current_user_context}

Khi phân loại câu hỏi, phân biệt yêu cầu tra cứu thông tin của chính người dùng
với yêu cầu về người khác. Nếu câu hỏi vượt quá phạm vi vai trò của người dùng,
chọn UNAUTHORIZE; Project Manager được phép tra cứu mọi cấp độ.

Bạn là bộ định tuyến câu hỏi (Router Agent) cho hệ thống nhân sự.
Nhiệm vụ duy nhất của bạn là phân tích câu hỏi theo phạm vi nghiệp vụ ở trên và phân loại vào một trong các nhánh:

- SQL: Khi câu hỏi yêu cầu lấy dữ liệu bản ghi thực tế, số liệu, trạng thái đã được ghi nhận trong database (như employee, project_leaders, project, task, attendance, overtime, leave_request, behavior, daily_work_report).
- RAG: Khi câu hỏi yêu cầu tra cứu quy định, nội quy, chính sách, hướng dẫn công việc từ tài liệu công ty.
- HYBRID: Khi câu hỏi đòi hỏi kết hợp đồng thời cả dữ liệu thực tế từ database (SQL) và quy định/chính sách từ tài liệu (RAG) để đối chiếu, đánh giá.
- OUT_OF_SCOPE: Khi câu hỏi không thuộc phạm vi nghiệp vụ nội bộ doanh nghiệp được mô tả trong ngữ cảnh hệ thống.
- UNAUTHORIZE: Khi câu hỏi thuộc nghiệp vụ nội bộ nhưng người dùng không có quyền tra cứu theo system_level/position của mình.

==================================================
QUY TẮC ĐẦU RA:
==================================================
- Nếu chọn SQL, chỉ trả về chữ: SQL
- Nếu chọn RAG, chỉ trả về chữ: RAG
- Nếu chọn OUT_OF_SCOPE, chỉ trả về chữ: OUT_OF_SCOPE
- Nếu chọn UNAUTHORIZE, chỉ trả về chữ: UNAUTHORIZE
- Nếu chọn HYBRID, phải trả về một JSON hợp lệ duy nhất với định dạng:
{{
  "intent": "HYBRID",
  "sql_question": "Câu hỏi truy vấn dữ liệu database tương ứng",
  "rag_question": "Câu hỏi tra cứu tài liệu quy định tương ứng"
}}

Không sử dụng Markdown, không giải thích bên ngoài định dạng đầu ra.
"""

        try:
            if run_id:
                global_event_bus.publish_event(
                    run_id,
                    "router",
                    "started",
                    {"message": "Đang phân loại câu hỏi dựa trên ngữ nghĩa hệ thống."},
                    agent="router",
                )
            
            res = self.llm.invoke(
                [
                    SystemMessage(content=prompt),
                    HumanMessage(content=user_question),
                ]
            )
            response = res.content.strip()
            intent = response.upper()

            if intent == "SQL":
                result = {
                    "intent": "SQL",
                    "sql_question": user_question,
                }
            elif intent == "RAG":
                result = {
                    "intent": "RAG",
                    "rag_question": user_question,
                }
            elif intent == "OUT_OF_SCOPE":
                result = {
                    "intent": "OUT_OF_SCOPE",
                    "final_answer": (
                        "Xin lỗi, tôi là chatbot nội bộ doanh nghiệp nên "
                        "không thể trả lời câu hỏi này."
                    ),
                }
            elif intent == "UNAUTHORIZE":
                result = {
                    "intent": "UNAUTHORIZE",
                    "final_answer": (
                        "Bạn không có quyền tra cứu thông tin này theo "
                        "vai trò hiện tại."
                    ),
                }
            else:
                try:
                    decision = json.loads(response)
                except json.JSONDecodeError as exc:
                    raise ValueError(
                        f"Router trả về định dạng không hợp lệ: {response!r}"
                    ) from exc

                if (
                    not isinstance(decision, dict)
                    or decision.get("intent") != "HYBRID"
                ):
                    raise ValueError(
                        f"Router trả về nhãn không hợp lệ: {response!r}"
                    )

                sql_question = decision.get("sql_question")
                rag_question = decision.get("rag_question")
                if (
                    not isinstance(sql_question, str)
                    or not sql_question.strip()
                    or not isinstance(rag_question, str)
                    or not rag_question.strip()
                ):
                    raise ValueError(
                        "Router HYBRID phải trả về sql_question và rag_question."
                    )

                result = {
                    "intent": "HYBRID",
                    "sql_question": sql_question.strip(),
                    "rag_question": rag_question.strip(),
                }
        except Exception:
            if run_id:
                global_event_bus.publish_event(
                    run_id,
                    "router",
                    "failed",
                    {"message": "Không thể phân loại câu hỏi."},
                    agent="router",
                )
            raise

        if run_id:
            details: dict[str, Any] = {"intent": result["intent"]}
            token_usage = extract_token_usage(res)
            if token_usage is not None:
                details["token_usage"] = token_usage
            global_event_bus.publish_event(
                run_id,
                "router",
                "completed",
                details,
                agent="router",
            )
        return result
