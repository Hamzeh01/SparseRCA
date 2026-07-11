# Trace data format

SparseRCA reads UTF-8 JSON Lines (JSONL): each non-empty line contains one
complete trace. A trace has a unique `trace_id`, an optional evaluation-only
`root_cause`, and a list of spans.

```json
{"trace_id":"T1","root_cause":"ServiceB","spans":[{"span_id":"S1","parent_span_id":null,"service":"Frontend","start_time":0.0,"end_time":100.0,"metadata":{"region":"test"}},{"span_id":"S2","parent_span_id":"S1","service":"ServiceB","start_time":10.0,"end_time":80.0}]}
```

Each span requires:

- `span_id`: identifier unique within its trace;
- `parent_span_id`: direct parent ID, or `null` for the root;
- `service`: service name used in patterns and final rankings;
- `start_time` and `end_time`: numeric timestamps in one consistent unit;
- `metadata`: optional JSON object not used by the current algorithm.

Validation rejects reversed timestamps, duplicate span IDs, unknown parent IDs,
and traces that cannot be built as one connected, single-root tree.

Inference output is also JSONL. Each record contains the input `trace_id` and a
descending service ranking:

```json
{"trace_id":"T1","ranking":[{"service":"ServiceB","score":12.91},{"service":"Frontend","score":3.22}]}
```
