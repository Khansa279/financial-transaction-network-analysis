"""Top-k selection with a min-heap.

Problem: pick the k highest-scoring accounts out of V without sorting all V.

Idea: keep only the best k items seen so far in a min-heap, whose smallest
item is always at the top. A new item only has to beat that smallest one; if
it does, it replaces it and sinks to its right place.

Time O(V log k) + O(k log k) for the final ordering, extra space O(k).
Sorting everything would take O(V log V).

The heap is a plain list: the children of position i are 2i + 1 and 2i + 2.
"""
from __future__ import annotations

from collections.abc import Iterable


def _sift_up(heap: list, i: int) -> None:
    """Move item i up while it is smaller than its parent."""
    while i > 0 and heap[i] < heap[(i - 1) // 2]:
        parent = (i - 1) // 2
        heap[i], heap[parent] = heap[parent], heap[i]
        i = parent


def _sift_down(heap: list, i: int) -> None:
    """Move item i down while a child is smaller than it."""
    while True:
        smallest = i
        for child in (2 * i + 1, 2 * i + 2):
            if child < len(heap) and heap[child] < heap[smallest]:
                smallest = child
        if smallest == i:
            return
        heap[i], heap[smallest] = heap[smallest], heap[i]
        i = smallest


def top_k(items: Iterable, k: int) -> list:
    """The k largest items, largest first. Items only need to support ``<``."""
    if k <= 0:
        return []
    heap: list = []
    for item in items:
        if len(heap) < k:
            heap.append(item)
            _sift_up(heap, len(heap) - 1)
        elif heap[0] < item:
            heap[0] = item
            _sift_down(heap, 0)

    result = []
    while heap:  # remove the smallest repeatedly, then reverse
        heap[0], heap[-1] = heap[-1], heap[0]
        result.append(heap.pop())
        _sift_down(heap, 0)
    result.reverse()
    return result
