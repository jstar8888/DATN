import unittest

from agents.guardrails import GuardrailAction, check_role_scope


class RoleScopeGuardrailTests(unittest.TestCase):
    def test_member_cannot_request_project_manager_records(self):
        result = check_role_scope(
            "Cho tôi xem thông tin của Project Manager",
            {"system_level": "Member"},
        )

        self.assertEqual(result.action, GuardrailAction.BLOCK)
        self.assertEqual(result.reason, "higher_role_data_request")

    def test_member_cannot_request_higher_level_records(self):
        result = check_role_scope(
            "Cho tôi xem thông tin cấp bậc cao hơn",
            {"system_level": "Member"},
        )

        self.assertEqual(result.action, GuardrailAction.BLOCK)

    def test_member_cannot_request_other_employees_records(self):
        result = check_role_scope(
            "Liệt kê task của các nhân viên",
            {"system_level": "Member"},
        )

        self.assertEqual(result.action, GuardrailAction.BLOCK)

    def test_team_lead_cannot_request_project_manager_records(self):
        result = check_role_scope(
            "Liệt kê công việc của PM",
            {"system_level": "Team Lead"},
        )

        self.assertEqual(result.action, GuardrailAction.BLOCK)

    def test_project_manager_can_request_records_for_any_level(self):
        result = check_role_scope(
            "Cho tôi xem thông tin của Member",
            {"system_level": "Project Manager"},
        )

        self.assertEqual(result.action, GuardrailAction.ALLOW)

    def test_member_can_ask_about_own_records(self):
        result = check_role_scope(
            "Cho tôi xem thông tin của tôi",
            {"system_level": "Member"},
        )

        self.assertEqual(result.action, GuardrailAction.ALLOW)


if __name__ == "__main__":
    unittest.main()
