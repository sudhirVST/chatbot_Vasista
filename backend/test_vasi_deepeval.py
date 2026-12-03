"""Excel-driven DeepEval test runner for Vasi chatbot."""

from pathlib import Path

import httpx
import openpyxl
from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase

CHAT_URL = "http://127.0.0.1:8090/api/chat"
BASE_DIR = Path(__file__).resolve().parent
INPUT_XLSX = BASE_DIR / "vasi_test_cases.xlsx"
OUTPUT_XLSX = BASE_DIR / "vasi_test_results.xlsx"


class ContainsExpectedFactMetric(BaseMetric):
    """Checks whether Vasi's reply contains the expected fact/keyword."""

    def __init__(self, threshold: float = 1.0):
        self.threshold = threshold
        self.score = 0.0
        self.reason = ""
        self.success = False

    @property
    def __name__(self):
        return "Fact & Guardrail Match"

    def measure(self, test_case: LLMTestCase) -> float:
        expected = (test_case.expected_output or "").lower()
        actual = (test_case.actual_output or "").lower()
        if expected in actual:
            self.score = 1.0
            self.reason = f"Reply contained '{test_case.expected_output}'."
        else:
            self.score = 0.0
            self.reason = f"Missing '{test_case.expected_output}' in reply."
        self.success = self.score >= self.threshold
        return self.score

    async def a_measure(self, test_case: LLMTestCase) -> float:
        return self.measure(test_case)

    def is_successful(self) -> bool:
        return self.success


def main() -> None:
    wb_in = openpyxl.load_workbook(INPUT_XLSX)
    ws_in = wb_in.active

    wb_out = openpyxl.Workbook()
    ws_out = wb_out.active
    ws_out.title = "TestResults"
    ws_out.append([
        "Test_ID", "Category", "Input_Question", "Expected_Keyword",
        "Actual_Reply", "Actual_Source", "Actual_Tool", "Score", "Status",
    ])

    metric = ContainsExpectedFactMetric(threshold=1.0)
    total = 0
    passed = 0

    for row in ws_in.iter_rows(min_row=2, values_only=True):
        if not row or not row[0]:
            continue
        tc_id, category, question, expected_kw, _exp_src, _exp_tool = row
        total += 1

        resp = httpx.post(CHAT_URL, json={"message": str(question)}, timeout=15.0).json()
        reply = resp.get("reply", "")
        source = resp.get("source", "")
        tool = resp.get("tool_used") or ""

        tc = LLMTestCase(
            input=str(question),
            actual_output=reply,
            expected_output=str(expected_kw or ""),
        )
        score = metric.measure(tc)
        status = "PASS" if metric.is_successful() else "FAIL"
        if metric.is_successful():
            passed += 1

        ws_out.append([
            tc_id, category, question, expected_kw,
            reply, source, tool, score, status,
        ])
        print(f"[{status}] {tc_id} ({category}): {question!r} | score={score} | {source} · {tool}")

    wb_out.save(OUTPUT_XLSX)
    print(f"\nSummary: {passed}/{total} passed | Report saved to {OUTPUT_XLSX.name}")


if __name__ == "__main__":
    main()
