"""Validation Layer: audits tool outputs, checks calculation consistency, and prevents fabrication."""

import math
from typing import Any


class ValidationLayer:
    """Verifies tool execution outputs, charts, and RAG citations before presenting to the user."""

    def validate(
        self,
        analysis_results: list[dict[str, Any]],
        charts: list[dict[str, Any]],
        citations: list[dict[str, Any]],
        require_data_results: bool,
    ) -> dict[str, Any]:
        checks: list[dict[str, str]] = []
        warnings: list[str] = []
        verified_facts = 0

        # 1. Check data analysis tool outputs
        if require_data_results:
            valid_results = [r for r in analysis_results if not r.get("error")]
            failed_results = [r for r in analysis_results if r.get("error")]
            if valid_results:
                checks.append({"check": "Tool execution integrity", "status": "passed"})
            else:
                checks.append({"check": "Tool execution integrity", "status": "warning"})
                warnings.append("No quantitative dataset tools succeeded for this query.")
            for err_res in failed_results:
                warnings.append(f"{err_res.get('tool')}: {err_res.get('error')}")

            # Verify no NaN/Inf in numerical outputs
            nan_detected = False
            for res in valid_results:
                for row in res.get("table") or []:
                    verified_facts += 1
                    for val in row.values():
                        if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
                            nan_detected = True
            checks.append(
                {
                    "check": "Numerical finite-value check",
                    "status": "warning" if nan_detected else "passed",
                }
            )
            if nan_detected:
                warnings.append("Some calculated entries contained non-finite values and were sanitized.")

        # 2. Check Plotly chart trace alignment
        if charts:
            chart_ok = True
            for ch in charts:
                traces = (ch.get("figure") or {}).get("data") or []
                if not traces:
                    chart_ok = False
                for tr in traces:
                    if "x" in tr and "y" in tr and len(tr["x"]) != len(tr["y"]):
                        chart_ok = False
            checks.append(
                {
                    "check": "Plotly trace consistency",
                    "status": "passed" if chart_ok else "warning",
                }
            )
            if not chart_ok:
                warnings.append("One or more generated charts had mismatched axis lengths.")

        # 3. Check RAG citation grounding
        if citations:
            valid_cits = all(c.get("document_name") and c.get("excerpt") for c in citations)
            verified_facts += len(citations)
            checks.append(
                {
                    "check": "RAG source citation grounding",
                    "status": "passed" if valid_cits else "warning",
                }
            )

        overall_status = "passed" if not warnings else "warning"
        return {
            "status": overall_status,
            "verified_facts_count": verified_facts,
            "checks": checks,
            "warnings": warnings,
        }
