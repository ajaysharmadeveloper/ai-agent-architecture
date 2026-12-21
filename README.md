# AI Agent Architecture: lesson code

This is the code from my YouTube course, AI Agent Architecture, on [@ajaysharmaAI](https://www.youtube.com/@ajaysharmaAI). Every lesson with code has its own folder under `code/`, and each folder is the exact code I run on screen in that lesson. New lessons land here as they come out.

## Running it

Almost everything here runs on a local model through [Ollama](https://ollama.com), so you don't need an API key and nothing leaves your machine. One file is the exception: lesson 10's `support_agent.py` calls Claude and reads `ANTHROPIC_API_KEY` from your environment.

```
ollama pull qwen3:8b
cd code/lesson-16-error-handling-retries-fallbacks
python3 compare.py
```

Most lessons use only the Python standard library. If a lesson needs anything else, its own files say so at the top.

The `*.run.txt` files are the real runs you see in the videos, kept so you can compare your output with mine.

## Lessons

<!-- lessons:start -->
| Lesson | Topic | Code |
|---|---|---|
| 10 | Context Window Budgeting for AI Agents | [code/lesson-10-context-budgeting](code/lesson-10-context-budgeting) |
| 11 | Vector vs Structured Memory for AI Agents | [code/lesson-11-semantic-vs-episodic-memory](code/lesson-11-semantic-vs-episodic-memory) |
| 12 | Agent Checkpointing and Resumability Explained | [code/lesson-12-checkpointing](code/lesson-12-checkpointing) |
| 13 | Tool Schema Design for AI Agents | [code/lesson-13-tool-schema-design](code/lesson-13-tool-schema-design) |
| 14 | Tool Selection and Routing in AI Agents | [code/lesson-14-tool-selection-and-routing](code/lesson-14-tool-selection-and-routing) |
| 15 | Parallel vs Sequential Tool Calls in AI Agents | [code/lesson-15-parallel-tool-calls](code/lesson-15-parallel-tool-calls) |
| 16 | Tool Error Handling and Retries for AI Agents | [code/lesson-16-error-handling-retries-fallbacks](code/lesson-16-error-handling-retries-fallbacks) |
| 17 | MCP Explained: Model Context Protocol for Agents | [code/lesson-17-model-context-protocol](code/lesson-17-model-context-protocol) |
| 18 | RAG Pipeline Design: Chunking to Reranking | [code/lesson-18-rag-pipeline-design](code/lesson-18-rag-pipeline-design) |
| 19 | Agentic RAG Explained: Query Planning and Multi Hop | [code/lesson-19-agentic-rag](code/lesson-19-agentic-rag) |
| 20 | Knowledge Graph RAG Explained | [code/lesson-20-knowledge-graph-rag](code/lesson-20-knowledge-graph-rag) |
| 21 | Grounding, Citations and Freshness in RAG | [code/lesson-21-grounding-citations-freshness](code/lesson-21-grounding-citations-freshness) |
| 22 | Orchestrator Worker Pattern Explained | [code/lesson-22-orchestrator-worker](code/lesson-22-orchestrator-worker) |
| 23 | Hierarchical vs Peer to Peer Agent Topologies | [code/lesson-23-hierarchical-vs-peer-to-peer](code/lesson-23-hierarchical-vs-peer-to-peer) |
| 24 | Shared State vs Message Passing Between Agents | [code/lesson-24-shared-state-vs-message-passing](code/lesson-24-shared-state-vs-message-passing) |
| 25 | Agent Handoffs and Task Decomposition Explained | [code/lesson-25-handoffs-task-decomposition](code/lesson-25-handoffs-task-decomposition) |
| 26 | Conflict Resolution and Consensus Between Agents | [code/lesson-26-conflict-resolution-consensus](code/lesson-26-conflict-resolution-consensus) |
| 27 | Guardrails for AI Agents: Output Validation | [code/lesson-27-guardrails-output-validation](code/lesson-27-guardrails-output-validation) |
| 28 | Deterministic vs Non Deterministic Agent Steps | [code/lesson-28-deterministic-vs-non-deterministic](code/lesson-28-deterministic-vs-non-deterministic) |
| 29 | Timeouts, Budgets and Loop Limits for AI Agents | [code/lesson-29-timeouts-budgets-loop-limits](code/lesson-29-timeouts-budgets-loop-limits) |
<!-- lessons:end -->

## Stuck?

Ask in the course WhatsApp group (the link is in every video description), or leave a comment on the lesson.
