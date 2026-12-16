"""Send LangGraph node runs and LLM calls to Phoenix with OpenTelemetry."""

from llm import env


def setup_tracing() -> None:
    endpoint = env("PHOENIX_ENDPOINT")
    if not endpoint:
        return
    from openinference.instrumentation.langchain import LangChainInstrumentor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    # The project name groups these traces in the Phoenix page.
    provider = TracerProvider(resource=Resource({"openinference.project.name": "chatbot"}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
    # Hooks LangChain and LangGraph: every graph run, node and LLM call becomes a span.
    LangChainInstrumentor().instrument(tracer_provider=provider)
