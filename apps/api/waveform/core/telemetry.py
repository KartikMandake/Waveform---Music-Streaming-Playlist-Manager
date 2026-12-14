"""Trace operations without SQL text, Redis keys, headers or mood transcripts."""
import logging
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SimpleSpanProcessor, SpanExporter, SpanExportResult
from sqlalchemy import event
from redis.asyncio import Redis


class SafeLogExporter(SpanExporter):
    def export(self, spans):
        for span in spans:
            logging.getLogger("waveform.traces").info("span",extra={"trace_id":format(span.context.trace_id,"032x"),"span_id":format(span.context.span_id,"016x"),"parent_span_id":format(span.parent.span_id,"016x") if span.parent else None,"operation":span.name,"duration_ms":round((span.end_time-span.start_time)/1e6,2)})
        return SpanExportResult.SUCCESS


def provider(endpoint=""):
    result = TracerProvider(resource=Resource.create({"service.name":"waveform-api"}))
    if endpoint:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        result.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint,timeout=2),max_queue_size=256,max_export_batch_size=32))
    else:
        result.add_span_processor(SimpleSpanProcessor(SafeLogExporter()))
    return result


def trace_database(engine, tracer):
    def before(connection,cursor,statement,parameters,context,many):
        # Operation class only. Bound values and full statements never enter spans.
        operation = statement.lstrip().split(None,1)[0].upper() if statement.strip() else "QUERY"
        context.waveform_span = tracer.start_span(f"db.{operation}",attributes={"db.system":"postgresql"})
    def finish(connection,cursor,statement,parameters,context,many):
        span=getattr(context,"waveform_span",None)
        if span: span.end(); context.waveform_span=None
    def error(context):
        execution=context.execution_context
        span=getattr(execution,"waveform_span",None)
        if span: span.set_status(trace.StatusCode.ERROR);span.end();execution.waveform_span=None
    event.listen(engine.sync_engine,"before_cursor_execute",before)
    event.listen(engine.sync_engine,"after_cursor_execute",finish)
    event.listen(engine.sync_engine,"handle_error",error)


class TracedRedis(Redis):
    def __init__(self,*args,tracer,**kwargs):
        super().__init__(*args,**kwargs);self.tracer=tracer
    async def execute_command(self,*args,**kwargs):
        operation=str(args[0]).split()[0].upper() if args else "COMMAND"
        # Suppress automatic exception recording: errors can contain sensitive values.
        with self.tracer.start_as_current_span(f"redis.{operation}",record_exception=False,set_status_on_exception=False) as span:
            try: return await super().execute_command(*args,**kwargs)
            except Exception: span.set_status(trace.StatusCode.ERROR);raise
