"""Portable size ordering for the archived Delaney experiment.

Only group sizes in sorted label order enter this algorithm. See
docs/verification.md and docs/third-party/x86-simd-sort.txt for provenance.
These are explicit rules for ties, not a replacement for NumPy argsort.
"""

from collections import deque
from itertools import pairwise


def _network(indices, sizes):
    """Bitonic merge pairs of sorted runs, exchanging only strict inversions."""
    n = len(indices)
    width = 1 << (n - 1).bit_length()
    order = indices + [len(sizes)] * (width - n)
    # A padded slot sorts after every group, including the largest tie.
    keys = sizes + [float("inf")]
    span = 2
    while span <= width:
        # Compare mirror positions, then halve the comparison distance.
        mask = span - 1
        while mask:
            for i in range(width):
                j = i ^ mask
                if i < j and keys[order[i]] > keys[order[j]]:
                    order[i], order[j] = order[j], order[i]
            mask = span // 4 if mask == span - 1 else mask // 2
        span *= 2
    return order[:n]


def _finish(order, sizes, depth):
    """Median-of-three partition with an explicit convention for equal keys."""
    n = len(order)
    if n <= 16 or not depth:
        return sorted(order, key=sizes.__getitem__)
    # Median of the second, middle and last slots. On a three-way tie
    # choose the middle one. Move the pivot out of the scan.
    second, middle, last = 1, n // 2, n - 1
    a, b, c = (sizes[order[i]] for i in (second, middle, last))
    if a < b:
        pos = middle if b < c else (last if a < c else second)
    else:
        pos = second if a < c else (last if b < c else middle)
    order[0], order[pos] = order[pos], order[0]
    pivot = sizes[order[0]]
    i, j = 1, last
    while True:
        while sizes[order[i]] < pivot:
            i += 1
        while sizes[order[j]] > pivot:
            j -= 1
        if i >= j:
            break
        order[i], order[j] = order[j], order[i]
        i += 1
        j -= 1
    return _finish(order[:i], sizes, depth - 1) + _finish(order[i:], sizes, depth - 1)


def _partition(order, sizes, pivot):
    """Split into < pivot and >= pivot in blocks of four eight-item stripes."""
    left, right = 0, len(order)
    for _ in range(len(order) % 32):
        if sizes[order[left]] < pivot:
            left += 1
        else:
            right -= 1
            order[left], order[right] = order[right], order[left]

    low, high = order[:left], deque(order[right:])
    blocks = deque(order[i : i + 32] for i in range(left, right, 32))
    # Keep both end blocks until the interior is consumed. Read from the
    # end with less spare room. On ties, take the left block first.
    ends = [blocks.popleft(), blocks.pop()]
    spare = 32
    while blocks or ends:
        if not blocks:
            block = ends.pop(0)
        elif spare > 32:
            block = blocks.pop()
        else:
            block = blocks.popleft()
            spare += 32
        for offset in range(0, 32, 8):
            stripe = block[offset : offset + 8]
            for index in stripe:
                if sizes[index] < pivot:
                    low.append(index)
                    spare -= 1
            # Place each stripe in front of the preceding high stripes,
            # keeping the indices inside this stripe in their original order.
            high.extendleft(i for i in reversed(stripe) if sizes[i] >= pivot)
    return low, list(high)


def _sort(order, sizes, depth):
    n = len(order)
    if not depth:
        return _finish(order, sizes, 2 * n.bit_length())
    if n <= 256:
        return _network(order, sizes)
    stride = (n - 1) // 8
    pivot = sorted(sizes[order[i * stride]] for i in range(1, 9))[4]
    low, high = _partition(order, sizes, pivot)
    if low:
        low = _sort(low, sizes, depth - 1)
    if any(sizes[i] > pivot for i in high):
        high = _sort(high, sizes, depth - 1)
    return low + high


def group_order(counts):
    """Return group indices in decreasing size order, with fixed tie breaks."""
    sizes = list(map(int, counts))
    order = list(range(len(sizes)))
    if any(a > b for a, b in pairwise(sizes)):
        order = _sort(order, sizes, 2 * (len(order).bit_length() - 1))
    return order[::-1]
