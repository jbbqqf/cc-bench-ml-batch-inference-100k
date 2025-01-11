"""Batch chunking helpers for the scoring path.

The TF ``predict`` call wants a chunk that's big enough to amortise the graph
call but small enough to stay under the executor heap. ``settings.score_batch_size``
is the tuned default (4096); these helpers slice frames / iterables into those
chunks without ever materialising the whole thing twice.

Kept dependency-light on purpose: pandas is only touched inside the functions
that actually need a frame, so importing this module costs nothing.   -- maya
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Iterable, Iterator, Sequence, TypeVar

from driftwood.config import settings
from driftwood.logging_utils import get_logger

if TYPE_CHECKING:  # pragma: no cover - type-only imports
    import pandas as pd

log = get_logger(__name__)

T = TypeVar("T")


def resolve_batch_size(batch_size: int | None = None) -> int:
    """Fall back to the configured default when no explicit size is given.

    Guards against a zero / negative override sneaking in from an env tweak --
    those would make ``chunk_frame`` loop forever, so we clamp to at least 1.
    """
    bs = batch_size if batch_size is not None else settings.score_batch_size
    if bs < 1:
        log.warning("chunking.bad_batch_size", extra={"requested": bs})
        return 1
    return bs


def chunk_indices(n_rows: int, batch_size: int | None = None) -> Iterator[tuple[int, int]]:
    """Yield ``(start, stop)`` half-open slices covering ``range(n_rows)``.

    The last slice is whatever's left over -- it can be smaller than
    ``batch_size`` but is never empty (we don't yield a final empty tail).
    """
    bs = resolve_batch_size(batch_size)
    for start in range(0, n_rows, bs):
        stop = min(start + bs, n_rows)
        yield start, stop


def chunk_frame(
    frame: "pd.DataFrame",
    batch_size: int | None = None,
) -> Iterator["pd.DataFrame"]:
    """Slice a DataFrame into row-contiguous chunks (preserving row order).

    Uses positional ``iloc`` slicing so a non-range index doesn't reshuffle the
    rows -- the inference layer relies on the customer order being stable across
    the chunk boundary.
    """
    bs = resolve_batch_size(batch_size)
    n = len(frame)
    for start in range(0, n, bs):
        yield frame.iloc[start : start + bs]


def chunked(iterable: Iterable[T], batch_size: int | None = None) -> Iterator[list[T]]:
    """Group any iterable into lists of at most ``batch_size`` items.

    Handy for chunking ScoreRow streams before a BQ load job so we don't build
    one giant JSON payload.
    """
    bs = resolve_batch_size(batch_size)
    batch: list[T] = []
    for item in iterable:
        batch.append(item)
        if len(batch) >= bs:
            yield batch
            batch = []
    if batch:
        yield batch


def estimate_num_chunks(n_rows: int, batch_size: int | None = None) -> int:
    """How many chunks ``n_rows`` will produce -- used for progress logging."""
    if n_rows <= 0:
        return 0
    bs = resolve_batch_size(batch_size)
    # ceil division without importing math
    return (n_rows + bs - 1) // bs


def rebalance(sizes: Sequence[int], batch_size: int | None = None) -> list[int]:
    """Given per-partition row counts, report the chunk count for each.

    Diagnostic only (the metrics job logs it to spot skew); doesn't move data.
    """
    bs = resolve_batch_size(batch_size)
    return [estimate_num_chunks(s, bs) for s in sizes]
