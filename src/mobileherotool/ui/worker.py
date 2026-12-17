"""Qt background worker runner keeping long-running tasks off the UI thread."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Generic, TypeVar

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

T = TypeVar("T")


class _WorkerSignals(QObject):
    finished = Signal(object)
    failed = Signal(object)


class _FunctionRunnable(QRunnable, Generic[T]):
    def __init__(self, fn: Callable[[], T]) -> None:
        super().__init__()
        self.setAutoDelete(False)
        self._fn = fn
        self.signals = _WorkerSignals()

    def run(self) -> None:
        try:
            result = self._fn()
            self.signals.finished.emit(result)
        except Exception as exc:
            self.signals.failed.emit(exc)


class QtWorkerRunner:
    """Executes background tasks on QThreadPool and delivers results on the Qt thread."""

    def __init__(self, thread_pool: QThreadPool | None = None) -> None:
        self._pool = thread_pool or QThreadPool.globalInstance()
        self._active: set[_FunctionRunnable[Any]] = set()

    def submit(
        self,
        task_name: str,
        fn: Callable[[], T],
        *,
        on_success: Callable[[T], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
    ) -> _FunctionRunnable[T]:
        """Schedule fn on QThreadPool and wire success/error callbacks."""
        del task_name
        runnable = _FunctionRunnable(fn)
        self._active.add(runnable)

        def _cleanup_and_succeed(result: Any) -> None:
            self._active.discard(runnable)
            if on_success is not None:
                on_success(result)

        def _cleanup_and_fail(exc: Exception) -> None:
            self._active.discard(runnable)
            if on_error is not None:
                on_error(exc)

        runnable.signals.finished.connect(_cleanup_and_succeed)
        runnable.signals.failed.connect(_cleanup_and_fail)
        self._pool.start(runnable)
        return runnable
