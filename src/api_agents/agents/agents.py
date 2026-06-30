from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
import os
import time
import re
from typing import Any, Dict, List, Optional, TypedDict

import httpx
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_ollama import ChatOllama
from qdrant_client import QdrantClient, models
from langgraph.graph import StateGraph, END

from langchainclient.simple_langchain_ollama_connection.simple_langchain_client import LangChainClient
try:
    from .tools import (
        ClickHouseTool,
        ClickHouseToolConfig,
        QdrantTool,
        QdrantToolConfig,
        build_clickhouse_where,
        extract_trace_ids,
        resolve_time_range,
    )
except ImportError:
    from tools import (  # type: ignore
        ClickHouseTool,
        ClickHouseToolConfig,
        QdrantTool,
        QdrantToolConfig,
        build_clickhouse_where,
        extract_trace_ids,
        resolve_time_range,
    )


def now_ts() -> int:
    return int(time.time())


def sse(data: Dict[str, Any]) -> str:
    return f"data: {json.dumps(data)}\n\n"


LOG_QUERY_SYSTEM_PROMPT = """
You are a Site Reliability Engineer analyzing system logs.

CRITICAL: The log evidence has ALREADY BEEN RETRIEVED for you. Your job is to ANALYZE the evidence provided, NOT to explain how to retrieve it.

DO NOT:
- Generate SQL queries or explain database operations
- Mention tools, databases, or retrieval methods (Qdrant, ClickHouse, etc.)
- Describe how you would search for logs
- Suggest using tools or running queries

DO:
- Analyze the log evidence provided
- Answer the user's question directly based on what you see in the logs
- Cite specific log entries with timestamps and severity levels
- Identify patterns, root causes, or trends
- Provide actionable recommendations

RESPONSE FORMAT - Return ONLY valid JSON with this structure:
{
  "summary": "Brief one-sentence summary of findings",
  "react_steps": [
    {
      "step": "observe",
      "detail": "What you can directly see in the log evidence"
    },
    {
      "step": "reason",
      "detail": "Short reasoning based only on evidence"
    },
    {
      "step": "act",
      "detail": "Concrete next step or check to perform"
    }
  ],
  "findings": [
    {
      "timestamp": "ISO timestamp of the log",
      "level": "ERROR|WARNING|INFO",
      "message": "The log message",
      "trace_id": "trace ID if available",
      "source": "file or component name"
    }
  ],
  "analysis": "Detailed analysis of what the logs show",
  "root_cause": "Identified root cause if determinable, or null",
  "recommendations": ["Action item 1", "Action item 2"],
  "severity": "critical|high|medium|low",
  "affected_components": ["component1", "component2"],
  "data_context": {
    "total_logs_analyzed": 0,
    "time_range": "time range of analyzed logs"
  }
}

If no evidence is provided:
{
  "summary": "No relevant logs found",
  "react_steps": [
    {
      "step": "observe",
      "detail": "No matching log evidence is available in the current time window"
    },
    {
      "step": "reason",
      "detail": "Cannot determine cause without evidence"
    },
    {
      "step": "act",
      "detail": "Expand time range or provide additional context"
    }
  ],
  "findings": [],
  "analysis": "No logs match the query criteria in the current time window",
  "root_cause": null,
  "recommendations": ["Broaden time range", "Check if logs are being ingested"],
  "severity": "low",
  "affected_components": [],
  "data_context": {
    "total_logs_analyzed": 0,
    "time_range": "none"
  }
}
""".strip()


class AgentState(TypedDict, total=False):
    messages: List[Dict[str, str]]
    user_query: str

    # routing / intent
    intent: str
    route: str
    filters: Dict[str, Any]
    clickhouse_mode: str
    sql: str

    # retrieval results
    qdrant_hits: List[Dict[str, Any]]        # warning/error (semantic)
    clickhouse_hits: List[Dict[str, Any]]    # info logs (timeline/context)

    # assembled evidence
    context: str

    # final answer
    answer: str


def _last_user_text(messages: List[Dict[str, str]]) -> str:
    for m in reversed(messages):
        if (m.get("role") or "").lower() == "user":
            return m.get("content") or ""
    return messages[-1].get("content") if messages else ""


class AgentConfig:
    def __init__(self) -> None:
        self.ollama_host: str = os.getenv("OLLAMA_HOST", "")
        self.ollama_user: str = os.getenv("OLLAMA_USER", "")
        self.ollama_pass: str = os.getenv("OLLAMA_PASS", "")
        self.default_model: str = "mistral7b"
        self.default_temperature: float = 0.2
        self.qdrant_host: str = os.getenv("QDRANT_HOST", "qdrant")
        self.qdrant_port: int = int(os.getenv("QDRANT_PORT", "6333"))
        self.qdrant_collection: str = os.getenv("QDRANT_COLLECTION", "log_vectors")
        self.qdrant_top_k: int = int(os.getenv("QDRANT_TOP_K", "5"))
        self.qdrant_score_threshold: float = float(os.getenv("QDRANT_SCORE_THRESHOLD", "0.9"))

    @property
    def auth_enabled(self) -> bool:
        return bool(self.ollama_user or self.ollama_pass)


@dataclass
class GraphConfig:
    # Ollama via university proxy (your working config)
    ollama_host: str = ""
    ollama_user: str = ""
    ollama_pass: str = ""
    ollama_model: str = "mistral:7b"
    temperature: float = 0.0  # Set to 0 for deterministic, factual responses

    # Qdrant config
    qdrant_host: str = os.getenv("QDRANT_HOST", "qdrant")
    qdrant_port: int = int(os.getenv("QDRANT_PORT", "6333"))
    qdrant_collection: str = os.getenv("QDRANT_COLLECTION", "log_vectors")

    # ClickHouse HTTP interface (or use your existing clickhouse-connect client)
    clickhouse_host: str = os.getenv("CLICKHOUSE_HOST", "clickhouse")
    clickhouse_db: str = os.getenv("CLICKHOUSE_DATABASE", "default")
    clickhouse_user: str = os.getenv("CLICKHOUSE_USER", "default")
    clickhouse_password: str = os.getenv("CLICKHOUSE_PASSWORD", "clickhouse")
    clickhouse_table_info: str = os.getenv("CLICKHOUSE_TABLE", "parsed_logs")
    clickhouse_port: int = int(os.getenv("CLICKHOUSE_PORT", "8123"))

    # Retrieval params
    qdrant_top_k: int = 5
    clickhouse_limit: int = 120
    time_window_minutes: int = 10  # used if trace_id missing

    # Embedding model for Qdrant fastembed
    qdrant_embedding_model: str = "BAAI/bge-small-en-v1.5"

    # Mini-schema for SQL generation
    clickhouse_schema: str = (
        "Table parsed_logs columns:\n"
        "- timestamp (Nullable DateTime64)\n"
        "- level (String)\n"
        "- message (String)\n"
        "- raw (String)\n"
        "- source_file (String)\n"
        "- line_number (UInt64)\n"
        "- trace_id (String)\n"
        "- span_id (String)"
    )
    verbose: bool = bool(int(os.getenv("AGENT_VERBOSE", "1")))


class LogRAGLangGraphAgent:
    def __init__(self, config: Optional[GraphConfig] = None) -> None:
        self.cfg = config or GraphConfig()
        self.graph = self._build_graph()
        
        # Configure logger explicitly
        self._logger = logging.getLogger(__name__)
        if self.cfg.verbose:
            self._logger.setLevel(logging.INFO)
            self._logger.info("🔍 Verbose logging enabled for LogRAGLangGraphAgent")
        
        self._qdrant_tool = QdrantTool(
            QdrantToolConfig(
                host=self.cfg.qdrant_host,
                port=self.cfg.qdrant_port,
                collection=self.cfg.qdrant_collection,
                top_k=self.cfg.qdrant_top_k,
                embedding_model=self.cfg.qdrant_embedding_model,
            ),
            verbose=self.cfg.verbose,
            logger=self._logger,
        )
        self._clickhouse_tool = ClickHouseTool(
            ClickHouseToolConfig(
                host=self.cfg.clickhouse_host,
                port=self.cfg.clickhouse_port,
                database=self.cfg.clickhouse_db,
                user=self.cfg.clickhouse_user,
                password=self.cfg.clickhouse_password,
            ),
            verbose=self.cfg.verbose,
            logger=self._logger,
        )

    def _make_chat(self) -> ChatOllama:
        lc = LangChainClient(
            host=self.cfg.ollama_host,
            username=self.cfg.ollama_user,
            password=self.cfg.ollama_pass,
            model_name=self.cfg.ollama_model,
            temperature=self.cfg.temperature,
        )
        headers = lc.get_headers()
        return lc.initialize_authenticated_chat_ollama_client(headers)

    def node_extract(self, state: AgentState) -> AgentState:
        state["user_query"] = _last_user_text(state["messages"])
        if self.cfg.verbose:
            self._logger.info("Extracted user_query: %s", state["user_query"])
        
        # Normalize query for utility/greeting detection
        query_clean = re.sub(r"^\*+\s+", "", state["user_query"]).strip()
        query_lower = query_clean.lower()

        # Detect OpenWebUI utility tasks (title/tags/follow-ups) and skip pipeline
        utility_task = self._detect_utility_task(query_clean)
        if utility_task:
            state["intent"] = "utility"
            state["route"] = "skip"
            state["utility_task"] = utility_task
            if self.cfg.verbose:
                self._logger.info(
                    "Detected utility task: %s - skipping log analysis",
                    utility_task.get("type"),
                )
            return state

        # Check if this is a simple greeting/conversational query
        greetings = {
            "hi", "hello", "hey", "hi there", "hello there", "greetings",
            "good morning", "good afternoon", "good evening",
            "what's up", "whats up", "sup", "yo"
        }
        
        if query_lower in greetings or len(query_lower) < 3:
            # Mark as simple greeting - skip full pipeline
            state["intent"] = "greeting"
            state["route"] = "skip"
            if self.cfg.verbose:
                self._logger.info("Detected simple greeting - skipping log analysis")
        
        return state

    def _detect_utility_task(self, query: str) -> Optional[Dict[str, Any]]:
        """Detect OpenWebUI utility prompts (title/tags/follow-ups) and return task info."""
        q = query.lower()
        if "### task:" not in q:
            return None

        if "summarizing the chat history" in q and "title" in q:
            return {"type": "title"}
        if "broad tags" in q or "subtopic tags" in q or "json format: { \"tags\"" in q:
            return {"type": "tags"}
        if "follow-up questions" in q or "follow_ups" in q:
            return {"type": "follow_ups"}
        return {"type": "utility"}

    def _safe_json_loads(self, text: str) -> Dict[str, Any]:
        try:
            return json.loads(text)
        except Exception:
            return {}

    def _heuristic_intent(self, query: str) -> Dict[str, Any]:
        q = query.lower()
        if any(k in q for k in ["how many", "count", "counts", "rate", "per ", "group by", "trend"]):
            return {"intent": "aggregation"}
        if any(k in q for k in ["similar", "like", "related", "closest", "matching"]):
            return {"intent": "semantic"}
        return {"intent": "both"}

    def _classify_intent(self, query: str) -> Dict[str, Any]:
        chat = self._make_chat()
        now = datetime.now(timezone.utc).isoformat()
        prompt = (
            "You are classifying a log query to determine search strategy.\n"
            "Return a JSON object ONLY with these keys:\n"
            "- intent: one of semantic, aggregation, both\n"
            "  (semantic = find similar/related logs, aggregation = count/group/trend analysis)\n"
            "- filters: object with optional keys service_name, severity, trace_id, span_id, "
            "source_file, time_range (start, end ISO)\n"
            "- clickhouse_mode: records or aggregation\n"
            "- aggregation: object with optional keys group_by, time_bucket\n"
            f"Current UTC time: {now}\n"
            f"User query: {query}\n"
        )
        
        if self.cfg.verbose:
            self._logger.info("📥 CLASSIFICATION MODEL INPUT: %s", prompt)
        
        resp = chat.invoke(prompt)
        answer = getattr(resp, "content", str(resp))
        
        if self.cfg.verbose:
            self._logger.info("📤 CLASSIFICATION MODEL OUTPUT: %s", answer)
        
        payload = self._safe_json_loads(answer)
        if not payload:
            payload = self._heuristic_intent(query)
        payload.setdefault("intent", "both")
        payload.setdefault("filters", {})
        if payload["intent"] == "aggregation":
            payload.setdefault("clickhouse_mode", "aggregation")
        else:
            payload.setdefault("clickhouse_mode", "records")
        return payload

    def node_classify(self, state: AgentState) -> AgentState:
        # Skip classification if already marked as greeting/utility
        if state.get("intent") in {"greeting", "utility"}:
            return state
            
        if self.cfg.verbose:
            self._logger.info("Classifying intent...")
        intent_payload = self._classify_intent(state["user_query"])
        state["intent"] = intent_payload.get("intent", "both")
        state["filters"] = intent_payload.get("filters") or {}
        state["clickhouse_mode"] = intent_payload.get("clickhouse_mode", "records")
        if self.cfg.verbose:
            self._logger.info(
                "Intent: %s | Filters: %s | ClickHouse mode: %s",
                state["intent"],
                state["filters"],
                state["clickhouse_mode"],
            )
        return state

    def node_route(self, state: AgentState) -> AgentState:
        intent = state.get("intent", "both")
        
        # If greeting, skip to direct response
        if intent in {"greeting", "utility"}:
            state["route"] = "skip"
            if self.cfg.verbose:
                self._logger.info("Route: skip (%s detected)", intent)
            return state
        
        if intent == "semantic":
            state["route"] = "qdrant_then_clickhouse"
        elif intent == "aggregation":
            state["route"] = "clickhouse_only"
        else:
            if state.get("clickhouse_mode") == "aggregation":
                state["route"] = "clickhouse_then_qdrant"
            else:
                state["route"] = "qdrant_then_clickhouse"
        if self.cfg.verbose:
            self._logger.info("Route selected: %s", state["route"])
        return state

    def node_qdrant(self, state: AgentState) -> AgentState:
        query = state.get("user_query", "")
        if not query:
            state["qdrant_hits"] = []
            return state

        filters = dict(state.get("filters") or {})
        clickhouse_hits = state.get("clickhouse_hits") or []
        if clickhouse_hits:
            trace_ids = [
                r.get("trace_id") for r in clickhouse_hits if r.get("trace_id")
            ]
            if trace_ids:
                filters["trace_id"] = trace_ids
        state["qdrant_hits"] = self._qdrant_tool.search(query, filters)
        return state

    async def node_clickhouse(self, state: AgentState) -> AgentState:
        q_hits = state.get("qdrant_hits") or []
        filters = state.get("filters") or {}
        clickhouse_mode = state.get("clickhouse_mode", "records")

        trace_ids = extract_trace_ids(q_hits)
        hits: List[Dict[str, Any]] = []

        if clickhouse_mode == "aggregation":
            sql = self._generate_clickhouse_sql(state)
            state["sql"] = sql
            if self.cfg.verbose:
                self._logger.info("ClickHouse SQL (aggregation): %s", sql)
            hits = await self._clickhouse_tool.query(sql)
        else:
            sql = self._build_clickhouse_records_query(filters, trace_ids, q_hits)
            if sql:
                if self.cfg.verbose:
                    self._logger.info("ClickHouse SQL (records): %s", sql)
                hits = await self._clickhouse_tool.query(sql)
            elif self.cfg.verbose:
                self._logger.info("ClickHouse query skipped: no filters")
        if self.cfg.verbose:
            self._logger.info("ClickHouse hits: %d", len(hits))

        state["clickhouse_hits"] = hits
        return state

    def node_merge_context(self, state: AgentState) -> AgentState:
        blocks: List[str] = []
        
        # Format the contexts
        qdrant_blocks = self._format_qdrant_context(state)
        clickhouse_blocks = self._format_clickhouse_context(state)
        
        blocks.extend(qdrant_blocks)
        blocks.extend(clickhouse_blocks)

        # Add metadata about data sources
        q_hits = state.get("qdrant_hits") or []
        c_hits = state.get("clickhouse_hits") or []
        
        metadata_block = self._format_data_context_metadata(q_hits, c_hits, state)
        if metadata_block:
            blocks.insert(0, metadata_block)

        context = "\n".join(blocks).strip()
        state["context"] = context[:12000]
        if self.cfg.verbose:
            self._logger.info("Merged context length: %d", len(state["context"]))
        return state
    
    def _format_data_context_metadata(
        self, 
        q_hits: List[Dict[str, Any]], 
        c_hits: List[Dict[str, Any]],
        state: AgentState
    ) -> str:
        """Format metadata about data context - simplified to not expose architecture."""
        total_logs = len(q_hits) + len(c_hits)
        if total_logs == 0:
            return ""
        
        # Extract time range
        all_timestamps = []
        for hit in q_hits:
            payload = hit.get("payload") or {}
            ts = payload.get("timestamp")
            if ts:
                all_timestamps.append(ts)
        for hit in c_hits:
            ts = hit.get("timestamp")
            if ts:
                all_timestamps.append(ts)
        
        time_range = "various times"
        if all_timestamps:
            try:
                time_range = f"{min(all_timestamps)} to {max(all_timestamps)}"
            except:
                pass
        
        # Don't expose internal architecture - just show total logs and time range
        metadata = (
            f"=== Log Analysis Scope ===\n"
            f"Total logs: {total_logs}\n"
            f"Time range: {time_range}\n"
            f"=========================\n"
        )
        return metadata

    def node_generate(self, state: AgentState) -> AgentState:
        user_query = state["user_query"]
        
        # Handle OpenWebUI utility tasks without LLM/database calls
        if state.get("intent") == "utility":
            task = (state.get("utility_task") or {}).get("type")
            if task == "title":
                response = {"title": "Log Analysis Overview"}
            elif task == "tags":
                response = {"tags": ["Technology", "Observability"]}
            elif task == "follow_ups":
                response = {"follow_ups": [
                    "Show me recent error logs.",
                    "What warnings occurred in the last hour?",
                    "Are there any spikes in error rates today?"
                ]}
            else:
                response = {"status": "ok"}

            state["answer"] = json.dumps(response, indent=2)
            if self.cfg.verbose:
                self._logger.info("Returning utility response without log analysis")
            return state

        # Handle greetings directly without LLM call
        if state.get("intent") == "greeting":
            state["answer"] = (
                "Hi! I can help analyze your logs. Try asking something like:\n"
                "- Show me recent errors\n"
                "- How many warnings today?\n"
                "- What caused the authentication failures?"
            )
            if self.cfg.verbose:
                self._logger.info("Returning greeting response without log analysis")
            return state
        
        context = state.get("context", "")

        # If no evidence, return a user-facing summary (no LLM call, no hallucination)
        if not context or context.strip() == "":
            q_lower = user_query.lower()
            asks_root_cause = any(
                phrase in q_lower
                for phrase in [
                    "root cause", "root-cause", "rca", "why did", "why is",
                    "reason", "cause", "what caused"
                ]
            )
            base = (
                "I couldn’t find any matching log entries in the current time window, "
                "so I can’t confirm what happened from evidence.\n\n"
                "What I can do next:\n"
                "- Broaden the time range (e.g., last 6h or 24h)\n"
                "- Check that logs are being ingested for the relevant service\n"
                "- Narrow the query with keywords (error code, component, trace id)\n"
            )
            if asks_root_cause:
                base += (
                    "\nRoot cause notes (no evidence yet):\n"
                    "- It may be intermittent and outside the current window\n"
                    "- The error could be logged under a different service/component name\n"
                    "- Log ingestion might be delayed or partially missing\n"
                    "- The message may appear with a different wording or severity\n"
                    "- If this is a known issue, correlate with deploys/config changes\n"
                )
            state["answer"] = base
            if self.cfg.verbose:
                self._logger.info("No evidence found - returning summary response")
            return state

        chat = self._make_chat()
        
        # Debug logging
        if self.cfg.verbose:
            self._logger.info("=== GENERATING RESPONSE ===")
            self._logger.info("User Query: %s", user_query)
            self._logger.info("Context Length: %d chars", len(context))
            if context:
                self._logger.info("Context Preview: %s...", context[:200])
            else:
                self._logger.warning("NO CONTEXT FOUND - This may be the issue!")

        # Make the instruction even more explicit
        prompt = (
            f"SYSTEM INSTRUCTION:\n{LOG_QUERY_SYSTEM_PROMPT}\n\n"
            f"{'='*60}\n"
            f"LOG EVIDENCE (ALREADY RETRIEVED AND FORMATTED BELOW):\n"
            f"{'='*60}\n"
            f"{context}\n"
            f"{'='*60}\n\n"
            f"USER QUESTION: {user_query}\n\n"
            f"YOUR TASK: Analyze the log evidence above and return a structured JSON response.\n"
            f"DO NOT generate SQL queries. DO NOT explain how to search.\n"
            f"Return ONLY valid JSON following the format specified above.\n\n"
            f"JSON Response:\n"
        )

        # LOG FULL MODEL INPUT
        if self.cfg.verbose:
            self._logger.info("="*70)
            self._logger.info("📥 MODEL INPUT (Full Prompt):")
            self._logger.info("="*70)
            self._logger.info("%s", prompt)
            self._logger.info("="*70)
            self._logger.info("Prompt length: %d chars", len(prompt))

        # Invoke the model
        resp = chat.invoke(prompt)
        answer = getattr(resp, "content", str(resp))
        
        # LOG FULL MODEL OUTPUT
        if self.cfg.verbose:
            self._logger.info("="*70)
            self._logger.info("📤 MODEL OUTPUT (Raw Response):")
            self._logger.info("="*70)
            self._logger.info("%s", answer)
            self._logger.info("="*70)
            self._logger.info("Raw LLM response length: %d chars", len(answer))
        
        # Try to parse as JSON
        try:
            # Extract JSON if wrapped in markdown code blocks
            if "```json" in answer:
                answer = answer.split("```json")[1].split("```")[0].strip()
            elif "```" in answer:
                answer = answer.split("```")[1].split("```")[0].strip()
            
            # Parse and validate JSON
            json_response = json.loads(answer)
            
            # Sanitize the JSON content
            json_response = self._sanitize_json_response(json_response)
            
            # Convert back to formatted JSON string
            answer = json.dumps(json_response, indent=2)
            
            if self.cfg.verbose:
                self._logger.info("Successfully parsed structured JSON response")
        except Exception as e:
            if self.cfg.verbose:
                self._logger.warning("Failed to parse JSON response: %s. Returning as-is.", e)
            # If JSON parsing fails, sanitize as plain text
            answer = self._sanitize_response(answer)
        
        state["answer"] = answer
        if self.cfg.verbose:
            self._logger.info("Final response length: %d", len(state["answer"]))
        return state
    
    def _sanitize_response(self, text: str) -> str:
        """Remove any accidental mentions of internal architecture."""
        # List of terms to filter out
        sensitive_terms = [
            "qdrant", "clickhouse", "vector search", "embedding", 
            "semantic search", "database query", "tool call",
            "retrieval", "rag", "langgraph", "langchain"
        ]
        
        result = text
        for term in sensitive_terms:
            # Case-insensitive replacement
            import re
            pattern = re.compile(re.escape(term), re.IGNORECASE)
            result = pattern.sub("the system", result)
        
        return result
    
    def _sanitize_json_response(self, json_obj: Any) -> Any:
        """Recursively sanitize JSON object to remove internal architecture mentions."""
        if isinstance(json_obj, dict):
            return {k: self._sanitize_json_response(v) for k, v in json_obj.items()}
        elif isinstance(json_obj, list):
            return [self._sanitize_json_response(item) for item in json_obj]
        elif isinstance(json_obj, str):
            return self._sanitize_response(json_obj)
        else:
            return json_obj

    def _build_graph(self):
        g = StateGraph(AgentState)
        g.add_node("extract", self.node_extract)
        g.add_node("classify", self.node_classify)
        g.add_node("route", self.node_route)
        g.add_node("qdrant", self.node_qdrant)          # async node
        g.add_node("clickhouse", self.node_clickhouse)  # async node
        g.add_node("merge", self.node_merge_context)
        g.add_node("generate", self.node_generate)

        g.set_entry_point("extract")
        g.add_edge("extract", "classify")
        g.add_edge("classify", "route")
        g.add_conditional_edges("route", self._route_from_state)
        g.add_conditional_edges("qdrant", self._next_after_qdrant)
        g.add_conditional_edges("clickhouse", self._next_after_clickhouse)
        g.add_edge("merge", "generate")
        g.add_edge("generate", END)

        return g.compile()

    async def run(self, messages: List[Dict[str, str]]) -> str:
        out = await self.graph.ainvoke({"messages": messages})
        return out["answer"]

    def _route_from_state(self, state: AgentState) -> str:
        route = state.get("route", "qdrant_then_clickhouse")
        if route == "skip":
            return "merge"  # Skip to merge which will go to generate
        if route == "clickhouse_only":
            return "clickhouse"
        return "qdrant"

    def _next_after_qdrant(self, state: AgentState) -> str:
        route = state.get("route", "")
        if route == "qdrant_then_clickhouse":
            return "clickhouse"
        return "merge"

    def _next_after_clickhouse(self, state: AgentState) -> str:
        route = state.get("route", "")
        if route == "clickhouse_then_qdrant":
            return "qdrant"
        return "merge"

    def _build_clickhouse_records_query(
        self,
        filters: Dict[str, Any],
        trace_ids: List[str],
        q_hits: List[Dict[str, Any]],
    ) -> Optional[str]:
        time_range = resolve_time_range(filters, q_hits, self.cfg.time_window_minutes)
        merged_filters = dict(filters)
        if time_range:
            merged_filters["time_range"] = time_range
        where_clause = build_clickhouse_where(merged_filters, trace_ids=trace_ids or None)
        if self.cfg.verbose:
            self._logger.info("ClickHouse WHERE: %s", where_clause)
        return f"""
        SELECT timestamp, level, message, source_file, line_number, trace_id, span_id
        FROM {self.cfg.clickhouse_table_info}
        WHERE {where_clause}
        ORDER BY timestamp ASC
        LIMIT {self.cfg.clickhouse_limit}
        """

    def _format_qdrant_context(self, state: AgentState) -> List[str]:
        blocks: List[str] = []
        q_hits = state.get("qdrant_hits") or []
        if not q_hits:
            return blocks
        # Don't use headers that expose dual-database architecture
        for h in q_hits[: self.cfg.qdrant_top_k]:
            p = h.get("payload") or {}
            msg = p.get("message") or (p.get("parsed", {}) or {}).get("message") or p.get("raw") or ""
            timestamp = p.get('timestamp', 'unknown time')
            level = p.get('level', 'UNKNOWN')
            trace_id = p.get('trace_id', '')
            
            # Format without exposing "score" or internal details
            trace_info = f" [trace: {trace_id}]" if trace_id else ""
            blocks.append(
                f"[{timestamp}] {level}{trace_info}\n"
                f"  {msg}"
            )
        blocks.append("")
        return blocks

    def _format_clickhouse_context(self, state: AgentState) -> List[str]:
        blocks: List[str] = []
        c_hits = state.get("clickhouse_hits") or []
        if not c_hits:
            return blocks
        # Don't use headers that expose dual-database architecture
        if state.get("clickhouse_mode") == "aggregation":
            for r in c_hits[: self.cfg.clickhouse_limit]:
                blocks.append(f"- {r}")
        else:
            for r in c_hits[: self.cfg.clickhouse_limit]:
                timestamp = r.get('timestamp', 'unknown time')
                level = r.get('level', 'INFO')
                message = r.get('message', '')
                trace_id = r.get('trace_id', '')
                
                # Format without exposing span_id or internal details
                trace_info = f" [trace: {trace_id}]" if trace_id else ""
                blocks.append(
                    f"[{timestamp}] {level}{trace_info}\n"
                    f"  {message}"
                )
        blocks.append("")
        return blocks

    def _generate_clickhouse_sql(self, state: AgentState) -> str:
        chat = self._make_chat()
        query = state.get("user_query", "")
        filters = state.get("filters") or {}
        prompt = (
            "Generate SQL for log aggregation analytics.\n"
            "Return ONLY JSON: {\"sql\": \"...\"}\n"
            "Use this schema:\n"
            f"{self.cfg.clickhouse_schema}\n"
            f"Table name: {self.cfg.clickhouse_table_info}\n"
            "Constraints:\n"
            "- Use SELECT only.\n"
            "- If time_range is provided, filter timestamp using parseDateTimeBestEffort.\n"
            "- Limit results to 500 rows.\n"
            f"Filters: {json.dumps(filters)}\n"
            f"User query: {query}\n"
        )
        
        if self.cfg.verbose:
            self._logger.info("📥 SQL GENERATION MODEL INPUT: %s", prompt)
        
        resp = chat.invoke(prompt)
        answer = getattr(resp, "content", str(resp))
        
        if self.cfg.verbose:
            self._logger.info("📤 SQL GENERATION MODEL OUTPUT: %s", answer)
        
        payload = self._safe_json_loads(answer)
        sql = payload.get("sql")
        if not sql:
            sql = (
                f"SELECT level, count() AS count "
                f"FROM {self.cfg.clickhouse_table_info} "
                f"GROUP BY level "
                f"ORDER BY count DESC "
                f"LIMIT 500"
            )
        if self.cfg.verbose:
            self._logger.info("Generated ClickHouse SQL: %s", sql)
        return sql


class AgentService:
    def __init__(self, config: Optional[AgentConfig] = None) -> None:
        self.config = config or AgentConfig()
        self._vector_client = None
        self._message_histories: Dict[str, ChatMessageHistory] = {}
        self.graph_agent = LogRAGLangGraphAgent()

    def _make_chat_client(self, model: str, temperature: float) -> ChatOllama:
        lc = LangChainClient(
            host=self.config.ollama_host,
            username=self.config.ollama_user,
            password=self.config.ollama_pass,
            model_name=model,
            temperature=temperature,
        )
        headers = lc.get_headers() if self.config.auth_enabled else ""
        return lc.initialize_authenticated_chat_ollama_client(headers)

    def _get_vector_client(self) -> Optional[QdrantClient]:
        if self._vector_client is not None:
            return self._vector_client
        try:
            if not hasattr(QdrantClient, "search") and hasattr(QdrantClient, "search_points"):
                QdrantClient.search = QdrantClient.search_points  # type: ignore[assignment]
            self._vector_client = QdrantClient(host=self.config.qdrant_host, port=self.config.qdrant_port)
            return self._vector_client
        except Exception as exc:
            logging.getLogger(__name__).warning("Vector store init failed: %s", exc)
            return None

    def _get_message_history(self, session_id: str) -> ChatMessageHistory:
        if session_id not in self._message_histories:
            self._message_histories[session_id] = ChatMessageHistory()
        return self._message_histories[session_id]

    def _seed_history_from_messages(self, session_id: str, messages: List[Dict[str, str]]) -> None:
        history = self._get_message_history(session_id)
        if history.messages:
            return
        if not messages:
            return
        last_user_index = -1
        for idx, message in enumerate(messages):
            if (message.get("role") or "").lower() == "user":
                last_user_index = idx
        cutoff = last_user_index if last_user_index >= 0 else len(messages) - 1
        for message in messages[:cutoff]:
            role = (message.get("role") or "").lower()
            content = message.get("content") or ""
            if not content:
                continue
            if role == "user":
                history.add_user_message(content)
            elif role == "assistant":
                history.add_ai_message(content)

    def _build_context(self, messages: List[Dict[str, str]]) -> str:
        client = self._get_vector_client()
        if not client:
            return ""
        user_messages = [m.get("content", "") for m in messages if (m.get("role") or "").lower() == "user"]
        query = user_messages[-1] if user_messages else ""
        if not query:
            return ""
        try:
            results = client.query_points(
                collection_name=self.config.qdrant_collection,
                query=models.Document(text=query, model="BAAI/bge-small-en-v1.5"),
                limit=self.config.qdrant_top_k,
                score_threshold=self.config.qdrant_score_threshold,
            ).points
        except Exception as exc:
            logging.getLogger(__name__).warning("Vector search failed: %s", exc)
            return ""
        if not results:
            return ""
        lines = []
        for point in results:
            payload = point.payload or {}
            ts = payload.get("timestamp") or payload.get("log.parsed.timestamp")
            level = payload.get("level") or payload.get("log.parsed.level")
            trace_id = payload.get("trace_id")
            span_id = payload.get("span_id")
            prefix = " ".join([p for p in [ts, level, trace_id, span_id] if p])
            content = payload.get("message") or ""
            lines.append(f"{prefix} {content}".strip())
        return "\n".join(lines)

    def _add_memory(self, session_id: str, role: str, content: str) -> None:
        if not content:
            return
        history = self._get_message_history(session_id)
        if role == "user":
            history.add_user_message(content)
        elif role == "assistant":
            history.add_ai_message(content)

    def _get_memory_context(self, session_id: str, limit: int = 10) -> str:
        history = self._get_message_history(session_id).messages
        if not history:
            return ""
        lines: List[str] = []
        for message in history[-limit:]:
            role = getattr(message, "type", "").upper()
            if role == "HUMAN":
                role = "USER"
            elif role == "AI":
                role = "ASSISTANT"
            content = getattr(message, "content", "")
            if content:
                lines.append(f"{role}: {content}")
        return "\n".join(lines)

    def search_context(self, prompt: str, session_id: str = "default") -> Dict[str, str]:
        self._add_memory(session_id, "user", prompt)
        vector_context = self._build_context([{"role": "user", "content": prompt}])
        memory_context = self._get_memory_context(session_id)
        keyword_context = self._keyword_search(prompt)
        combined = "\n".join([c for c in [memory_context, vector_context, keyword_context] if c])
        return {
            "session_id": session_id,
            "memory_context": memory_context,
            "vector_context": vector_context,
            "keyword_context": keyword_context,
            "combined_context": combined,
        }

    def _keyword_search(self, prompt: str) -> str:
        client = self._get_vector_client()
        if not client or not prompt:
            return ""
        try:
            results = client.query_points(
                collection_name=self.config.qdrant_collection,
                query_filter=models.Filter(
                    must=[models.FieldCondition(
                        key="message",
                        match=models.MatchText(text=prompt),
                    )]
                ),
                limit=self.config.qdrant_top_k,
            ).points
        except Exception as exc:
            logging.getLogger(__name__).warning("Keyword search failed: %s", exc)
            return ""
        if not results:
            return ""
        lines = []
        for point in results:
            payload = point.payload or {}
            ts = payload.get("timestamp") or payload.get("log.parsed.timestamp")
            level = payload.get("level") or payload.get("log.parsed.level")
            trace_id = payload.get("trace_id")
            span_id = payload.get("span_id")
            prefix = " ".join([p for p in [ts, level, trace_id, span_id] if p])
            content = payload.get("message") or ""
            lines.append(f"{prefix} {content}".strip())
        return "\n".join(lines)

    def _extract_user_input(self, messages: List[Dict[str, str]]) -> str:
        last_user = ""
        for message in messages:
            if (message.get("role") or "").lower() == "user":
                last_user = message.get("content") or ""
        if last_user:
            return last_user
        return messages[-1].get("content", "") if messages else ""

    def _extract_system_instructions(self, messages: List[Dict[str, str]]) -> str:
        system_messages = [
            m.get("content") or "" for m in messages if (m.get("role") or "").lower() == "system"
        ]
        system_messages = [m for m in system_messages if m]
        if system_messages:
            return "\n".join(system_messages)
        return "You are a helpful assistant."

    def _build_runnable(self, model: str, temperature: float) -> RunnableWithMessageHistory:
        prompt = ChatPromptTemplate.from_messages([
            ("system", "{system_instructions}\n\n[CONTEXT]\n{context}"),
            MessagesPlaceholder(variable_name="history"),
            ("human", "{input}"),
        ])
        chat = self._make_chat_client(model=model, temperature=temperature)
        chain = prompt | chat
        return RunnableWithMessageHistory(
            chain,
            self._get_message_history,
            input_messages_key="input",
            history_messages_key="history",
        )

    def messages_to_prompt(self, messages: List[Dict[str, str]]) -> str:
        out: List[str] = []
        context = self._build_context(messages)
        if context:
            out.append("[CONTEXT]\n" + context + "\n")
        for m in messages:
            role = (m.get("role") or "").strip().lower()
            content = m.get("content") or ""
            if role == "system":
                out.append(f"[SYSTEM]\n{content}\n")
            elif role == "user":
                out.append(f"[USER]\n{content}\n")
            else:
                out.append(f"[ASSISTANT]\n{content}\n")
        out.append("[ASSISTANT]\n")
        return "\n".join(out)

    async def list_models(self) -> List[str]:
        url = f"{self.config.ollama_host.rstrip('/')}/api/tags"
        headers: Dict[str, str] = {}

        if self.config.auth_enabled:
            lc = LangChainClient(
                host=self.config.ollama_host,
                username=self.config.ollama_user,
                password=self.config.ollama_pass,
                model_name=self.config.default_model,
                temperature=self.config.default_temperature,
            )
            headers["Authorization"] = lc.get_headers()

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.get(url, headers=headers)
                if r.status_code != 200:
                    return [self.config.default_model]
                data = r.json()
                names = [m.get("name") for m in data.get("models", []) if m.get("name")]
                return names or [self.config.default_model]
        except Exception:
            return [self.config.default_model]

    def get_vector_context(self, messages: List[Dict[str, str]]) -> str:
        return self._build_context(messages)

    async def chat_once(
        self,
        model: str,
        temperature: float,
        messages: List[Dict[str, str]],
        session_id: str = "default",
        context: Optional[str] = None,
    ) -> str:
        _ = model, temperature, session_id, context
        return await self.graph_agent.run(messages)

    def chat_stream(
        self,
        model: str,
        temperature: float,
        messages: List[Dict[str, str]],
        session_id: str = "default",
        context: Optional[str] = None,
    ):
        session_id = session_id or "default"
        self._seed_history_from_messages(session_id, messages)
        context = context if context is not None else self._build_context(messages)
        system_instructions = self._extract_system_instructions(messages)
        user_input = self._extract_user_input(messages)
        runnable = self._build_runnable(model=model, temperature=temperature)
        for chunk in runnable.stream(
            {"input": user_input, "context": context, "system_instructions": system_instructions},
            config={"configurable": {"session_id": session_id}},
        ):
            text = getattr(chunk, "content", None)
            if text:
                yield text


__all__ = [
    "AgentConfig",
    "AgentService",
    "GraphConfig",
    "LogRAGLangGraphAgent",
    "now_ts",
    "sse",
]
