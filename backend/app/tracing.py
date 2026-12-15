"""Send LangGraph traces to Phoenix and Tempo with OpenTelemetry."""

from app.llm import env


def setup_tracing() -> None:
    phoenix, tempo = env("PHOENIX_ENDPOINT"), env("TEMPO_ENDPOINT")
    if not (phoenix or tempo):
        return
    from openinference.instrumentation.langchain import LangChainInstrumentor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider = TracerProvider()
    if phoenix:
        key = env("PHOENIX_API_KEY")
        headers = {"authorization": f"Bearer {key}"} if key else None
        exporter = OTLPSpanExporter(endpoint=phoenix, headers=headers)
        provider.add_span_processor(BatchSpanProcessor(exporter))
    if tempo:
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=tempo)))
    LangChainInstrumentor().instrument(tracer_provider=provider)
