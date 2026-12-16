"""Create a private event loop per Celery task invocation."""
import asyncio

try:
    from uvloop import new_event_loop
except ImportError:  # uvloop is unavailable on some Python platforms.
    new_event_loop = asyncio.new_event_loop


def run_worker(coroutine):
    with asyncio.Runner(loop_factory=new_event_loop) as runner:
        return runner.run(coroutine)
