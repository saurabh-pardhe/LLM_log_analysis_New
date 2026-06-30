""" Utility functions for log preprocessing. """

from .log_streamer import LogStreamer, MultiFileLogStreamer

try:
    from .otel_instrumentation import OTELInstrumentation, initialize_otel, get_instrumentation
    __all__ = ['LogStreamer', 'MultiFileLogStreamer', 'OTELInstrumentation', 'initialize_otel', 'get_instrumentation']
except ImportError:
    __all__ = ['LogStreamer', 'MultiFileLogStreamer']

