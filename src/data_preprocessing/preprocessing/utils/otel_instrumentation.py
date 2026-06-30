"""
OpenTelemetry instrumentation for log streaming and preprocessing.

This module provides observability for the log streaming pipeline using OpenTelemetry,
including metrics, traces, and log export capabilities.
"""

import logging
from typing import Optional, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)

# Suppress noisy OpenTelemetry exporter warnings when collector is unavailable
logging.getLogger("opentelemetry.exporter.otlp.proto.grpc.exporter").setLevel(logging.ERROR)

# Try to import OpenTelemetry, gracefully handle if not installed
try:
    from opentelemetry import trace, metrics
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader, ConsoleMetricExporter
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.semconv.resource import ResourceAttributes
    from opentelemetry.trace import Status, StatusCode

    try:
        from opentelemetry._logs import set_logger_provider, get_logger
        from opentelemetry.sdk._logs import LoggerProvider
        from opentelemetry.sdk._logs.export import BatchLogRecordProcessor, ConsoleLogExporter
        from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
        OTEL_LOGS_AVAILABLE = True
    except ImportError:
        OTEL_LOGS_AVAILABLE = False
    
    OTEL_AVAILABLE = True
except ImportError:
    OTEL_AVAILABLE = False
    OTEL_LOGS_AVAILABLE = False
    logger.warning("OpenTelemetry not installed. Install with: pip install opentelemetry-api opentelemetry-sdk opentelemetry-exporter-otlp")


class OTELInstrumentation:
    """
    OpenTelemetry instrumentation for log streaming.
    
    Provides:
    - Distributed tracing for log processing
    - Metrics for log streaming performance
    - Log export in OTLP format
    """
    
    def __init__(
        self,
        service_name: str = "log-streamer",
        otlp_endpoint: Optional[str] = None,
        enable_console_export: bool = False,
        enable_otlp_export: bool = False,
        enable_log_export: bool = False
    ):
        """
        Initialize OpenTelemetry instrumentation.
        
        Args:
            service_name: Name of the service for resource attributes
            otlp_endpoint: OTLP endpoint URL (e.g., "http://localhost:4317")
            enable_console_export: Export traces/metrics to console
            enable_otlp_export: Export traces/metrics via OTLP
        """
        if not OTEL_AVAILABLE:
            logger.warning("OpenTelemetry not available. Instrumentation disabled.")
            self.enabled = False
            return
        
        self.enabled = True
        self.service_name = service_name
        
        # Create resource
        self.resource = Resource.create({
            ResourceAttributes.SERVICE_NAME: service_name,
            ResourceAttributes.SERVICE_VERSION: "0.1.0",
        })
        
        # Setup tracing
        self._setup_tracing(otlp_endpoint, enable_console_export, enable_otlp_export)
        
        # Setup metrics
        self._setup_metrics(otlp_endpoint, enable_console_export, enable_otlp_export)
        
        # Get tracer and meter
        self.tracer = trace.get_tracer(__name__)
        self.meter = metrics.get_meter(__name__)

        self.log_enabled = False
        self.log_provider = None
        self.log_emitter = None
        if enable_log_export:
            self._setup_logs(otlp_endpoint, enable_console_export, enable_otlp_export)
        
        # Create metrics instruments
        self.lines_streamed_counter = self.meter.create_counter(
            "log_lines_streamed_total",
            description="Total number of log lines streamed"
        )
        
        self.streaming_duration = self.meter.create_histogram(
            "log_streaming_duration_seconds",
            description="Duration of log streaming operations"
        )
        
        self.log_file_size = self.meter.create_up_down_counter(
            "log_file_size_bytes",
            description="Size of log files being processed"
        )
        
        logger.info(f"OpenTelemetry instrumentation initialized for service: {service_name}")
        if otlp_endpoint:
            logger.info(f"OTLP endpoint: {otlp_endpoint}")
            logger.info("Note: If collector is unavailable, connection errors are expected and can be ignored")
        if otlp_endpoint:
            logger.info(f"OTLP endpoint: {otlp_endpoint}")
            logger.info("Note: If collector is unavailable, connection errors are expected and can be ignored")
    
    def _setup_tracing(self, otlp_endpoint: Optional[str], console: bool, otlp: bool):
        """Setup OpenTelemetry tracing."""
        provider = TracerProvider(resource=self.resource)
        trace.set_tracer_provider(provider)
        
        exporters = []
        
        if console:
            exporters.append(ConsoleSpanExporter())
        
        if otlp and otlp_endpoint:
            try:
                # Configure OTLP exporter with timeout and retry settings
                otlp_exporter = OTLPSpanExporter(
                    endpoint=otlp_endpoint,
                    timeout=5,  # 5 second timeout
                )
                exporters.append(otlp_exporter)
            except Exception as e:
                logger.warning(f"Failed to setup OTLP trace exporter: {e}")
        
        if exporters:
            for exporter in exporters:
                # Use batch processor with longer export interval to reduce connection attempts
                # schedule_delay_millis: delay before first export (5 seconds)
                # max_queue_size: buffer size
                # export_timeout_millis: timeout for export operations
                provider.add_span_processor(
                    BatchSpanProcessor(
                        exporter, 
                        max_queue_size=2048, 
                        export_timeout_millis=30000,
                        schedule_delay_millis=5000
                    )
                )
    
    def _setup_metrics(self, otlp_endpoint: Optional[str], console: bool, otlp: bool):
        """Setup OpenTelemetry metrics."""
        exporters = []
        
        if console:
            exporters.append(ConsoleMetricExporter())
        
        if otlp and otlp_endpoint:
            try:
                # Configure OTLP exporter with timeout
                otlp_exporter = OTLPMetricExporter(
                    endpoint=otlp_endpoint,
                    timeout=5,  # 5 second timeout
                )
                exporters.append(otlp_exporter)
            except Exception as e:
                logger.warning(f"Failed to setup OTLP metric exporter: {e}")
        
        if exporters:
            # Use longer export interval (60s) to reduce connection attempts when collector is unavailable
            # This reduces noise when collector isn't running
            readers = [PeriodicExportingMetricReader(
                exporter, 
                export_interval_millis=60000  # Export every 60 seconds instead of 5
            ) for exporter in exporters]
            provider = MeterProvider(resource=self.resource, metric_readers=readers)
            metrics.set_meter_provider(provider)

    def _setup_logs(self, otlp_endpoint: Optional[str], console: bool, otlp: bool):
        """Setup OpenTelemetry logs."""
        if not OTEL_LOGS_AVAILABLE:
            logger.warning("OpenTelemetry logs not available. Log export disabled.")
            self.log_enabled = False
            return
        
        exporters = []
        if console:
            exporters.append(ConsoleLogExporter())
        
        if otlp and otlp_endpoint:
            try:
                otlp_exporter = OTLPLogExporter(
                    endpoint=otlp_endpoint,
                    timeout=5,
                )
                exporters.append(otlp_exporter)
            except Exception as e:
                logger.warning(f"Failed to setup OTLP log exporter: {e}")
        
        if exporters:
            provider = LoggerProvider(resource=self.resource)
            set_logger_provider(provider)
            for exporter in exporters:
                provider.add_log_record_processor(BatchLogRecordProcessor(exporter))
            self.log_provider = provider
            self.log_emitter = get_logger(__name__)
            self.log_enabled = True
    
    def start_streaming_span(self, log_file: str, mode: str) -> Any:
        """
        Start a span for log streaming operation.
        
        Args:
            log_file: Path to log file being streamed
            mode: Streaming mode
            
        Returns:
            Span context manager
        """
        if not self.enabled:
            return None
        
        span = self.tracer.start_span("log_streaming")
        span.set_attribute("log.file.path", log_file)
        span.set_attribute("log.streaming.mode", mode)
        return span
    
    def record_line_streamed(self, log_type: Optional[str] = None, source_file: Optional[str] = None):
        """
        Record that a log line was streamed.
        
        Args:
            log_type: Type of log (e.g., "linux", "apache")
            source_file: Source file path
        """
        if not self.enabled:
            return
        
        attributes = {}
        if log_type:
            attributes["log.type"] = log_type
        if source_file:
            attributes["log.source.file"] = source_file
        
        self.lines_streamed_counter.add(1, attributes)
    
    def record_streaming_duration(self, duration_seconds: float, log_type: Optional[str] = None):
        """
        Record streaming duration.
        
        Args:
            duration_seconds: Duration in seconds
            log_type: Type of log
        """
        if not self.enabled:
            return
        
        attributes = {}
        if log_type:
            attributes["log.type"] = log_type
        
        self.streaming_duration.record(duration_seconds, attributes)
    
    def record_file_size(self, size_bytes: int, log_file: str):
        """
        Record log file size.
        
        Args:
            size_bytes: File size in bytes
            log_file: File path
        """
        if not self.enabled:
            return
        
        self.log_file_size.add(size_bytes, {"log.file.path": log_file})
    
    def create_log_record(
        self,
        log_line: str,
        severity: str = "INFO",
        attributes: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Create an OpenTelemetry log record from a log line.
        
        Args:
            log_line: The log line content
            severity: Log severity level
            attributes: Additional attributes
            
        Returns:
            Dictionary representing OTLP log record
        """
        if not self.enabled:
            return {}
        
        log_record = {
            "timestamp": int(datetime.now().timestamp() * 1_000_000_000),  # nanoseconds
            "severity_text": severity,
            "body": log_line,
            "attributes": attributes or {}
        }
        
        return log_record

    def emit_log_line(
        self,
        log_line: str,
        severity: str = "INFO",
        attributes: Optional[Dict[str, Any]] = None
    ):
        """Emit a log line via OpenTelemetry logs (OTLP)."""
        if not self.log_enabled or not self.log_emitter:
            return
        
        try:
            self.log_emitter.emit(
                severity_text=severity,
                body=log_line,
                attributes=attributes or {}
            )
        except Exception as e:
            logger.debug(f"Failed to emit OTEL log line: {e}")
    
    def shutdown(self):
        """Shutdown OpenTelemetry exporters."""
        if not self.enabled:
            return
        
        try:
            trace.get_tracer_provider().shutdown()
            metrics.get_meter_provider().shutdown()
            if self.log_provider:
                self.log_provider.shutdown()
            logger.info("OpenTelemetry instrumentation shut down")
        except Exception as e:
            logger.warning(f"Error shutting down OpenTelemetry: {e}")


# Global instrumentation instance
_global_instrumentation: Optional[OTELInstrumentation] = None


def get_instrumentation() -> Optional[OTELInstrumentation]:
    """Get the global OpenTelemetry instrumentation instance."""
    return _global_instrumentation


def initialize_otel(
    service_name: str = "log-streamer",
    otlp_endpoint: Optional[str] = None,
    enable_console_export: bool = False,
    enable_otlp_export: bool = False,
    enable_log_export: bool = False
) -> Optional[OTELInstrumentation]:
    """
    Initialize global OpenTelemetry instrumentation.
    
    Args:
        service_name: Service name
        otlp_endpoint: OTLP endpoint URL
        enable_console_export: Export to console
        enable_otlp_export: Export via OTLP
        
    Returns:
        OTELInstrumentation instance
    """
    global _global_instrumentation
    
    if not OTEL_AVAILABLE:
        logger.warning("OpenTelemetry not available. Install with: pip install opentelemetry-api opentelemetry-sdk opentelemetry-exporter-otlp")
        return None
    
    _global_instrumentation = OTELInstrumentation(
        service_name=service_name,
        otlp_endpoint=otlp_endpoint,
        enable_console_export=enable_console_export,
        enable_otlp_export=enable_otlp_export,
        enable_log_export=enable_log_export
    )
    
    return _global_instrumentation

