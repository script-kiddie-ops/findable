"""Single-thread SQLite writer queue."""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable
from concurrent.futures import Future
from pathlib import Path
from typing import TypeVar, cast

from findable.store import DbConnection, open_writer

T = TypeVar("T")


class SqliteWriter:
    def __init__(self, db_path: Path | str) -> None:
        self._db_path = Path(db_path)
        self._work: queue.Queue[tuple[Callable[[DbConnection], object], Future[object]] | None] = (
            queue.Queue()
        )
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="sqlite-writer", daemon=True)
        self._thread.start()
        self._ready.wait()

    def _run(self) -> None:
        conn = open_writer(self._db_path)
        self._ready.set()
        while True:
            item = self._work.get()
            if item is None:
                break
            fn, future = item
            if future.cancelled():
                continue
            try:
                future.set_result(fn(conn))
            except Exception as exc:
                future.set_exception(exc)
        conn.close()

    def submit(self, fn: Callable[[DbConnection], object]) -> Future[object]:
        future: Future[object] = Future()
        self._work.put((fn, future))
        return future

    def call(self, fn: Callable[[DbConnection], T]) -> T:
        return cast(T, self.submit(fn).result())

    def close(self) -> None:
        self._work.put(None)
        self._thread.join()
