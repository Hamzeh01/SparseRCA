# Algorithm notes

The implementation follows this pipeline:

1. Validate spans and build a parent-child tree.
2. Compute inclusive latency and subtract the union of direct-child intervals
   to obtain exclusive latency. Overlapping children are never double-counted.
3. Describe each span by its root-to-current service context and direct child
   service set. Repeated child calls become regression features.
4. Fit one least-squares exclusive-latency model per recorded pattern. Residual
   variance provides the initial uncertainty estimate.
5. Estimate unseen patterns from same-service, child-overlapping patterns using
   Levenshtein similarity. Service and global averages are fallbacks.
6. Score observed latency using the paper-like score (or optional z-score or
   relative-deviation modes).
7. Propagate scores over the undirected span topology for a fixed number of
   personalized PageRank-like iterations.
8. Assign each service the maximum score of its spans and sort deterministically.

## Practical choices

- Least squares and residual variance replace a complete EM reconstruction.
- Child intervals extending beyond a parent are clipped to the parent window.
- The topology matrix is column-normalized and uses undirected parent-child
  links; isolated nodes receive self-loops.
- Unseen-pattern percentile filtering defaults to `q=75`.
- Standard deviations and scoring denominators use epsilon floors.
