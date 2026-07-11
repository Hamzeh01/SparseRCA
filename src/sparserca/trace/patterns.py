"""Context-path and direct-child span pattern extraction."""

from collections import Counter
from dataclasses import dataclass, field

from sparserca.trace.tree import SpanNode

PatternIdentity = tuple[tuple[str, ...], frozenset[str]]


@dataclass(frozen=True, slots=True)
class SpanPattern:
    """A span's structural context and direct-child call observations.

    Child call counts are deliberately excluded from equality and hashing so
    pattern identity consists only of the context and child-service set.
    """

    context: tuple[str, ...]
    child_services: frozenset[str]
    child_call_counts: dict[str, int] = field(compare=False, hash=False)

    @property
    def identity(self) -> PatternIdentity:
        """Return the stable identity used to group pattern observations."""
        return self.context, self.child_services


def extract_span_patterns(root: SpanNode) -> dict[str, SpanPattern]:
    """Extract one span pattern per node, keyed by span identifier."""
    patterns: dict[str, SpanPattern] = {}
    pending: list[tuple[SpanNode, tuple[str, ...]]] = [(root, ())]

    while pending:
        node, parent_context = pending.pop()
        context = (*parent_context, node.span.service)
        child_call_counts = dict(
            Counter(child.span.service for child in node.children)
        )
        child_services = frozenset(child_call_counts)

        patterns[node.span.span_id] = SpanPattern(
            context=context,
            child_services=child_services,
            child_call_counts=child_call_counts,
        )

        pending.extend(
            (child, context) for child in reversed(node.children)
        )

    return patterns
