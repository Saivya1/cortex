# [TELEMETRY/OTEL]: OpenTelemetry Spans & Real-Time Token Tracing Export (`/telemetry`)

### 🚀 Goal
Add an OpenTelemetry (OTel) instrumentation layer to Cortex (`cortex/telemetry.py`) to record distributed trace spans for LLM calls, tool executions, subagent lifecycles, and token cost metrics, exportable to Jaeger, Datadog, or Prometheus endpoints.

### 📝 Technical Specification
- Create `cortex/telemetry.py` with `TelemetryManager` wrapping OTel trace SDK.
- Create spans for every `LLMProvider.generate()`, tool execution in `registry`, and swarm task.
- Attach attributes: `llm.provider`, `llm.model`, `llm.input_tokens`, `llm.output_tokens`, `llm.cost_usd`, `tool.name`, `tool.duration_ms`.
- Expose `/telemetry [status|export]` slash command to inspect active trace exporters.
