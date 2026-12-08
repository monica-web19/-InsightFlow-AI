"""Main Multi-Agent Orchestrator powered by Groq LLM reasoning."""

from datetime import datetime, timezone
import json
import time
from typing import Any
from sqlalchemy.orm import Session

from app.agents.data_analysis_agent import DataAnalysisAgent
from app.agents.groq_client import GroqClientWrapper, GroqServiceError
from app.agents.rag_agent import RAGAgent
from app.agents.report_agent import ReportAgent
from app.agents.validation_layer import ValidationLayer
from app.agents.visualization_agent import VisualizationAgent
from app.config import get_settings
from app.data_processing.profiler import load_dataframe
from app.models.analytics import (
    ActivityLog,
    AgentExecutionLog,
    Analysis,
    Dataset,
    Document,
    UserPreferences,
    Visualization,
)


class AnalystOrchestrator:
    """Coordinates intent understanding, agent routing, verified tool execution, validation, and synthesis."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.groq = GroqClientWrapper()
        self.data_agent = DataAnalysisAgent()
        self.rag_agent = RAGAgent()
        self.viz_agent = VisualizationAgent()
        self.report_agent = ReportAgent()
        self.validator = ValidationLayer()

    @property
    def is_ready(self) -> bool:
        return self.groq.is_configured

    def run_query(
        self,
        db: Session,
        user_id: int,
        project_id: int,
        question: str,
        dataset: Dataset | None = None,
        session_id: int | None = None,
        history: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Execute full agentic workflow for a user query inside a project."""
        overall_start = time.perf_counter()
        workflow_steps: list[dict[str, Any]] = []
        execution_logs: list[dict[str, Any]] = []
        agents_used: list[str] = []

        has_dataset = dataset is not None
        doc_count = db.query(Document).filter(Document.project_id == project_id, Document.user_id == user_id).count()
        prefs = db.query(UserPreferences).filter(UserPreferences.user_id == user_id).first()
        response_style = prefs.response_style if prefs else "balanced"
        explanation_detail = prefs.explanation_detail if prefs else "standard"
        rag_top_k = prefs.rag_top_k if prefs else 6

        # ------------------------------------------------------------------
        # Stage 1 & 2: Understand Request & Plan Tasks (Groq Orchestrator)
        # ------------------------------------------------------------------
        t_plan = time.perf_counter()
        plan_system = (
            "You are the Main Orchestrator of InsightFlow AI, a multi-agent data analyst.\n"
            "Analyze the user's question and available project resources, then decide which specialized agents to invoke:\n"
            "- use_data_analysis (bool): true when numerical calculation, stats, grouping, trend, correlation, or dataset summary is needed and a dataset is selected.\n"
            "- use_rag (bool): true when the question asks about documents, policies, contracts, qualitative context, or project has indexed documents relevant to the question.\n"
            "- use_visualization (bool): true when a chart/plot would clarify trends, comparisons, distributions, correlations, or insights.\n"
            "- use_report (bool): true ONLY when the user explicitly asks to generate/save/export a report or executive brief.\n"
            "Return strictly valid JSON: {\"intent\": \"short label\", \"plan_steps\": [\"...\"], \"use_data_analysis\": bool, \"use_rag\": bool, \"use_visualization\": bool, \"use_report\": bool}"
        )
        plan_user = (
            f"Question: {question}\n"
            f"Selected Dataset: {dataset.name + f' ({dataset.row_count} rows, {dataset.column_count} cols)' if has_dataset else 'None'}\n"
            f"Indexed Project Documents: {doc_count}"
        )
        plan = self.groq.complete_json(
            messages=[{"role": "system", "content": plan_system}, {"role": "user", "content": plan_user}],
            temperature=0.05,
            max_tokens=500,
        )
        plan_ms = int((time.perf_counter() - t_plan) * 1000)
        workflow_steps.append(
            {
                "stage": "Understand Request & Plan Tasks",
                "status": "completed",
                "detail": plan.get("intent", "Analytical investigation"),
                "duration_ms": plan_ms,
            }
        )

        use_data = bool(plan.get("use_data_analysis", has_dataset)) and has_dataset
        use_rag = bool(plan.get("use_rag", doc_count > 0)) and doc_count > 0
        viz_keywords = (
            "chart", "plot", "graph", "visual", "bar", "line", "pie", "donut",
            "scatter", "histogram", "distribution", "box", "heatmap", "correlation",
            "compare", "trend",
        )
        explicit_viz_request = any(kw in question.lower() for kw in viz_keywords)
        use_viz = (bool(plan.get("use_visualization", False)) or explicit_viz_request) and has_dataset
        use_report = bool(plan.get("use_report", False))

        # Ensure at least one agent runs if neither dataset nor doc matched
        if not use_data and not use_rag and has_dataset:
            use_data = True

        # ------------------------------------------------------------------
        # Stage 3: Execute Specialized Agents & Tools
        # ------------------------------------------------------------------
        df = None
        analysis_results: list[dict[str, Any]] = []
        citations: list[dict[str, Any]] = []
        charts: list[dict[str, Any]] = []
        viz_recommendations: list[dict[str, str]] = []
        generated_report: dict[str, Any] | None = None

        if use_data and dataset is not None:
            agents_used.append("DataAnalysisAgent")
            df = load_dataframe(dataset.original_file_path, dataset.file_type)
            columns_meta = json.loads(dataset.columns_json or "[]")
            da_out = self.data_agent.run(
                question=question,
                df=df,
                dataset_name=dataset.name,
                columns_meta=columns_meta,
                groq=self.groq,
                history=history,
            )
            analysis_results = da_out["results"]
            execution_logs.extend({"agent": "DataAnalysisAgent", **t} for t in da_out["executed_tools"])
            workflow_steps.append(
                {
                    "stage": "Data Analysis Agent",
                    "status": "completed",
                    "detail": f"Executed {len(da_out['executed_tools'])} Pandas/NumPy tool(s)",
                    "duration_ms": da_out["duration_ms"],
                }
            )

        if use_rag:
            agents_used.append("RAGAgent")
            rag_out = self.rag_agent.run(
                question=question,
                db=db,
                user_id=user_id,
                project_id=project_id,
                top_k=rag_top_k,
            )
            citations = rag_out["citations"]
            execution_logs.extend({"agent": "RAGAgent", **t} for t in rag_out["executed_tools"])
            workflow_steps.append(
                {
                    "stage": "RAG Agent",
                    "status": "completed",
                    "detail": f"Retrieved {len(citations)} grounded document chunk(s)",
                    "duration_ms": rag_out["duration_ms"],
                }
            )

        if use_viz and dataset is not None:
            if df is None:
                df = load_dataframe(dataset.original_file_path, dataset.file_type)
            columns_meta = json.loads(dataset.columns_json or "[]")
            agents_used.append("VisualizationAgent")
            viz_out = self.viz_agent.run(
                question=question,
                df=df,
                analysis_results=analysis_results,
                columns_meta=columns_meta,
                groq=self.groq,
            )
            charts = viz_out["charts"]
            viz_recommendations = viz_out["recommendations"]
            execution_logs.extend({"agent": "VisualizationAgent", **t} for t in viz_out["executed_tools"])
            workflow_steps.append(
                {
                    "stage": "Visualization Agent",
                    "status": "completed",
                    "detail": f"Generated {len(charts)} Plotly chart(s)",
                    "duration_ms": viz_out["duration_ms"],
                }
            )

        # ------------------------------------------------------------------
        # Stage 4: Validation Layer
        # ------------------------------------------------------------------
        t_val = time.perf_counter()
        validation = self.validator.validate(
            analysis_results=analysis_results,
            charts=charts,
            citations=citations,
            require_data_results=use_data,
        )
        val_ms = int((time.perf_counter() - t_val) * 1000)
        agents_used.append("ValidationLayer")
        workflow_steps.append(
            {
                "stage": "Validation Layer",
                "status": validation["status"],
                "detail": f"Verified {validation['verified_facts_count']} result(s); status: {validation['status']}",
                "duration_ms": val_ms,
            }
        )

        # ------------------------------------------------------------------
        # Stage 5: Synthesize Grounded Response (Groq LLM)
        # ------------------------------------------------------------------
        t_synth = time.perf_counter()
        synth_system = (
            "You are InsightFlow AI's Senior Data Analyst synthesizing verified backend tool results.\n"
            f"USER PREFERENCES: response_style={response_style}, explanation_detail={explanation_detail}.\n"
            "STRICT RULES:\n"
            "1. NEVER invent, guess, or extrapolate any numbers not explicitly present in tool_results or citations.\n"
            "2. If a metric was not computed or dataset/documents are missing, state that clearly.\n"
            "3. Provide clear explanations referencing exact computed figures and document sources when present.\n"
            "Return strictly valid JSON with keys:\n"
            "- explanation (string, clear markdown answer)\n"
            "- observations (array of 2-5 concise factual bullet strings)\n"
            "- suggested_questions (array of 3 follow-up questions tailored to the dataset/project)\n"
            "- visualization_recommendations (array of objects {\"chart_type\": str, \"title\": str, \"reason\": str})"
        )
        synth_payload = {
            "question": question,
            "dataset": dataset.name if dataset else None,
            "tool_results": analysis_results,
            "rag_citations": citations,
            "validation": validation,
            "generated_charts": [{"title": c["title"], "type": c["chart_type"], "insight": c["insight"]} for c in charts],
        }
        synth_msgs = [{"role": "system", "content": synth_system}]
        if history:
            for m in history[-4:]:
                synth_msgs.append({"role": m["role"], "content": m["content"][:500]})
        synth_msgs.append({"role": "user", "content": json.dumps(synth_payload, default=str)[:14000]})

        synthesis = self.groq.complete_json(messages=synth_msgs, temperature=0.15, max_tokens=2200)
        synth_ms = int((time.perf_counter() - t_synth) * 1000)

        explanation = synthesis.get("explanation") or "Analysis completed using verified backend tools."
        observations = synthesis.get("observations") or []
        suggested_questions = synthesis.get("suggested_questions") or []
        llm_viz_recs = synthesis.get("visualization_recommendations") or []
        if llm_viz_recs:
            viz_recommendations = llm_viz_recs[:3]

        workflow_steps.append(
            {
                "stage": "Generate Response",
                "status": "completed",
                "detail": "Synthesized grounded analyst response via Groq",
                "duration_ms": synth_ms,
            }
        )

        # Optional Stage 6: Report Agent
        if use_report:
            agents_used.append("ReportAgent")
            rep_out = self.report_agent.run(
                db=db,
                user_id=user_id,
                project_id=project_id,
                question=question,
                explanation=explanation,
                observations=observations,
                calculated_results=analysis_results,
                citations=citations,
                charts=charts,
            )
            generated_report = rep_out["report"]
            execution_logs.extend({"agent": "ReportAgent", **t} for t in rep_out["executed_tools"])
            workflow_steps.append(
                {
                    "stage": "Report Agent",
                    "status": "completed",
                    "detail": f"Saved downloadable report: {generated_report['title']}",
                    "duration_ms": rep_out["duration_ms"],
                }
            )

        # Persist Visualizations, Analysis, AgentExecutionLog, and ActivityLog
        now = datetime.now(timezone.utc)
        for ch in charts:
            db.add(
                Visualization(
                    user_id=user_id,
                    project_id=project_id,
                    dataset_id=dataset.id if dataset else None,
                    title=ch["title"][:180],
                    chart_type=ch["chart_type"],
                    insight=ch.get("insight", ""),
                    figure_json=json.dumps(ch["figure"]),
                    created_at=now,
                )
            )

        db.add(
            Analysis(
                user_id=user_id,
                project_id=project_id,
                dataset_id=dataset.id if dataset else None,
                title=question[:190],
                mode=" + ".join(agents_used) if agents_used else "Groq Orchestrator",
                status="completed",
                summary=explanation[:1500],
                results_json=json.dumps(analysis_results, default=str),
                created_at=now,
            )
        )

        total_ms = int((time.perf_counter() - overall_start) * 1000)
        db.add(
            AgentExecutionLog(
                user_id=user_id,
                project_id=project_id,
                session_id=session_id,
                user_query=question,
                plan_json=json.dumps(plan),
                agents_used_json=json.dumps(agents_used),
                tools_called_json=json.dumps(execution_logs),
                validation_status=validation["status"],
                duration_ms=total_ms,
                status="completed",
                created_at=now,
            )
        )
        db.add(
            ActivityLog(
                user_id=user_id,
                project_id=project_id,
                action=f"AI Analyst: {question[:120]}",
                category="agent",
                detail=f"Agents: {', '.join(agents_used)} • {total_ms}ms",
                created_at=now,
            )
        )
        db.commit()

        return {
            "explanation": explanation,
            "calculated_results": analysis_results,
            "observations": observations,
            "suggested_questions": suggested_questions,
            "visualization_recommendations": viz_recommendations,
            "charts": charts,
            "citations": citations,
            "generated_report": generated_report,
            "validation": validation,
            "agents_used": agents_used,
            "workflow_steps": workflow_steps,
            "execution_logs": execution_logs,
            "duration_ms": total_ms,
        }
