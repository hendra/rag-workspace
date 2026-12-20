import logging

from fastapi import FastAPI

from app.core.config import Settings

logger = logging.getLogger(__name__)


def setup_otel(app: FastAPI, settings: Settings) -> None:
    """Best-effort OpenTelemetry wiring. No-op unless enabled."""
    if not settings.otel_enabled:
        return
    try:
        from opentelemetry import trace
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
        from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        resource = Resource.create(
            {"service.name": settings.app_name, "deployment.environment": settings.app_env}
        )
        provider = TracerProvider(resource=resource)

        # Exporter: OTLP if endpoint configured, else console.
        otlp_endpoint = getattr(settings, "otel_exporter_otlp_endpoint", "") or ""
        if otlp_endpoint:
            try:
                from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

                exporter = OTLPSpanExporter(endpoint=otlp_endpoint)
            except Exception:
                from opentelemetry.sdk.trace.export import ConsoleSpanExporter

                exporter = ConsoleSpanExporter()
        else:
            from opentelemetry.sdk.trace.export import ConsoleSpanExporter

            exporter = ConsoleSpanExporter()

        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)

        FastAPIInstrumentor.instrument_app(app)
        HTTPXClientInstrumentor().instrument()
        # SQLAlchemy instrumentation attached per-engine when available; also global.
        try:
            SQLAlchemyInstrumentor().instrument()
        except Exception:
            logger.debug("otel_sqlalchemy_global_instrument_skipped")
        logger.info("otel_enabled")
    except Exception:
        logger.exception("otel_setup_failed")
