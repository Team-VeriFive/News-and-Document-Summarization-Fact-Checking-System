import unittest
from pathlib import Path


TASK_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = TASK_ROOT.parents[2]
WEB_ROOT = REPO_ROOT / "verifive-web"


class StaticWebIntegrationTest(unittest.TestCase):
    def test_web_server_exposes_session_script_and_reset_api(self):
        dockerfile = (WEB_ROOT / "Dockerfile").read_text(encoding="utf-8")
        nginx = (WEB_ROOT / "default.conf.template").read_text(encoding="utf-8")
        self.assertIn("COPY conversation_session.js", dockerfile)
        self.assertIn("location = /conversation_session.js", nginx)
        self.assertIn("location = /api/conversation/reset", nginx)
        self.assertEqual(
            (TASK_ROOT / "ui" / "conversation_session.js").read_bytes(),
            (WEB_ROOT / "conversation_session.js").read_bytes(),
        )

    def test_ui_uses_session_clarification_and_new_conversation_controls(self):
        html = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('<script src="/conversation_session.js"></script>', html)
        self.assertIn("window.VeriFiveConversation.getSessionId()", html)
        self.assertIn("'/api/conversation/reset'", html)
        self.assertIn("id=\"newConversationBtn\"", html)
        self.assertIn("id=\"conversationNote\"", html)
        self.assertIn("data.needs_clarification", html)

    def test_history_ui_reuses_saved_answers_without_new_model_calls(self):
        html = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
        dockerfile = (WEB_ROOT / "Dockerfile").read_text(encoding="utf-8")
        nginx = (WEB_ROOT / "default.conf.template").read_text(encoding="utf-8")
        self.assertIn('<script src="/history.js"></script>', html)
        self.assertIn("id=\"navHistory\"", html)
        self.assertIn("id=\"historyList\"", html)
        self.assertIn("window.VeriFiveHistory.listHistory()", html)
        self.assertIn("window.VeriFiveHistory.getHistoryItem(publicId)", html)
        self.assertIn("renderResult(item.result, { historical: true })", html)
        self.assertIn("새 뉴스 검색이나 모델 호출은 실행하지 않았습니다", html)
        self.assertIn("COPY history.js", dockerfile)
        self.assertIn("location = /history.js", nginx)
        self.assertIn("location = /api/history", nginx)
        self.assertIn('location ~ "^/api/history/', nginx)
        self.assertEqual(
            (TASK_ROOT / "ui" / "history.js").read_bytes(),
            (WEB_ROOT / "history.js").read_bytes(),
        )

    def test_history_cards_expose_question_date_optional_verdict_and_detail_action(self):
        html = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="historyList" class="history-grid"', html)
        self.assertIn("const VERDICT_LABEL", html)
        self.assertIn("const verdict = VERDICT_LABEL[item.verdict] || '';", html)
        self.assertIn("if (verdict)", html)
        self.assertNotIn("|| 'Q&A'", html)
        self.assertIn("button.dataset.historyId = item.id", html)
        self.assertIn("button.setAttribute('aria-label'", html)
        self.assertIn("hist-card-top", html)
        self.assertIn("hist-question", html)
        self.assertIn("저장된 답변·출처 보기", html)
        self.assertIn("button.addEventListener('click', () => openHistory(item.id))", html)

    def test_comparison_ui_keeps_plain_llm_and_removes_unsupported_db_only(self):
        html = (WEB_ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("근거 없는 일반 LLM 답변도 함께 보기", html)
        self.assertIn("compare: $('compare').checked", html)
        self.assertNotIn("compareDb", html)
        self.assertNotIn("compare_db", html)
        self.assertNotIn("dbBox", html)
        self.assertNotIn("data.db_only", html)

    def test_notebook_bootstrap_uses_github_instead_of_drive(self):
        integration = (TASK_ROOT / "followup" / "notebook_integration.py").read_text(encoding="utf-8")
        bootstrap = (TASK_ROOT / "VeriFive_2-2_통합실행.ipynb").read_text(encoding="utf-8")
        self.assertIn("VERIFIVE_REPO_URL", integration)
        self.assertIn('"git", "clone", "--depth", "1"', integration)
        self.assertIn('VERIFIVE_REF = os.environ.get("VERIFIVE_REF", "main")', integration)
        self.assertIn("run_service_notebook(ROOT)", bootstrap)
        self.assertNotIn('"/content/drive/MyDrive/TechUp/', integration + bootstrap)


if __name__ == "__main__":
    unittest.main()
