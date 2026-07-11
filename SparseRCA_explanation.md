# SparseRCA: Unsupervised Root Cause Analysis in Sparse Microservice Testing Traces

## Complete, Easy-to-Follow Explanation

**Paper:** *SparseRCA: Unsupervised Root Cause Analysis in Sparse Microservice Testing Traces*  
**Authors:** Zhenhe Yao, Haowei Ye, Changhua Pei, Guang Cheng, Guangpei Wang, Zhiwei Liu, Hongwei Chen, Hang Cui, Zeyan Li, Jianhui Li, Gaogang Xie, Dan Pei  
**Venue:** IEEE ISSRE 2024  
**Topic:** Root Cause Analysis (RCA) for microservice testing environments  
**Main idea:** Find the microservice most likely responsible for a failed end-to-end test, even when traces are sparse and the system keeps changing.

---

## 1. Big Picture

Modern software systems are often built using **microservices**. Instead of one huge application, the system is split into many small services. Each service does a specific job, and services communicate with each other to complete a user request.

For example, in an e-commerce application, one user request might involve:

1. An authentication service,
2. A product service,
3. A cart service,
4. A payment service,
5. A database service,
6. A logging service.

When everything works, the request completes normally. But when a test fails or becomes too slow, engineers need to answer:

> Which microservice caused the failure?

This is called **Root Cause Analysis**, or **RCA**.

SparseRCA is a method for doing RCA in a very specific but important situation: **microservice testing environments**.

Testing environments are different from production environments. Production systems usually have lots of traffic and many traces. Testing environments often have very few traces, because test cases are expensive to create and do not run continuously like real user traffic. Also, testing systems change frequently because developers are constantly updating code before deployment.

SparseRCA is designed for this difficult setting:

> There are few traces, the system changes often, and engineers still need to quickly locate the faulty service.

---

## 2. What the Abstract Says

The abstract says that microservice architecture is widely used in industry, but it requires strong end-to-end testing to make sure all components work together before deployment. When a test case fails, quickly locating the faulty microservice is important because it improves software development efficiency.

However, existing RCA methods do not work well in testing environments because:

1. **Trace data is sparse.**
2. **The system is continuously upgraded.**
3. **Existing methods often rely on dense traces, stable system behavior, or human knowledge.**

SparseRCA addresses these problems by focusing on **exclusive latency**. It checks whether a service spent an abnormal amount of time doing its own work. It also reconstructs exclusive latency using small atomic span units, which helps the method handle new trace structures caused by frequent upgrades.

The authors evaluate SparseRCA using real-world testing data from a large e-commerce system. Their results show that SparseRCA improves over existing RCA models.

In simple terms:

> SparseRCA is a detective for failed microservice tests. It looks inside sparse traces, checks which service behaved unusually, and ranks the most likely faulty services.

---

## 3. Why RCA Is Hard in Testing Environments

The paper explains that testing environments have special challenges that are not always present in production.

### 3.1 Knowledge Becomes Obsolete

In production, engineers may build knowledge about the system over time. They may know typical service behavior, common failure patterns, or common dependencies.

But in testing environments, the system changes frequently:

- New code is added.
- Bugs are fixed.
- Features are modified.
- Service call structures may change.
- New trace patterns may appear.

This means old knowledge can quickly become outdated.

For example, yesterday a request might follow this path:

```text
A → B → C
```

After a software update, the request might follow:

```text
A → B → D → C
```

A model trained only on the old structure may not understand the new structure. SparseRCA is designed to handle this kind of change.

---

### 3.2 Trace Sparsity

A **trace** records the path of one request through the microservice system. In production, there may be millions or billions of traces. In testing, there may be only thousands of traces over many days.

The paper compares production and testing trace density. The testing dataset used in the study has about **6,000 traces over 37 days and 507 services**, which is extremely sparse compared with production datasets.

This sparsity creates problems for traditional RCA methods.

Many RCA algorithms rely on aggregated metrics such as:

- Average latency per minute,
- Error rate per minute,
- Response success rate,
- Request throughput.

These metrics work well when many traces arrive continuously. But when traces are sparse, the metrics become unstable.

For example, suppose a service only receives two test requests in a minute. If one request fails, the failure rate becomes 50%. That sounds huge, but it may not represent stable behavior. With sparse data, one or two events can dramatically change the metric.

SparseRCA avoids depending on these unstable aggregated metrics. Instead, it analyzes individual spans inside individual traces.

---

### 3.3 New Trace Structures

Testing environments often contain new traces that were never seen during training. This happens because software changes can introduce new service calls or change the structure of existing calls.

Many older RCA methods cannot process untrained trace topology. SparseRCA specifically includes a mechanism for estimating behavior for unseen span patterns.

This is one of its most important contributions.

---

## 4. Important Concepts

Before understanding SparseRCA, we need a few key concepts.

---

### 4.1 Trace

A **trace** is the full journey of one request through the microservice system.

Example:

```text
User request
   ↓
Service A
   ↓
Service B
   ↓
Service C
```

A trace shows which services were called and how long each call took.

---

### 4.2 Span

A **span** is one service call inside a trace.

If the trace is the whole journey, a span is one step in that journey.

A span usually records:

- The trace ID,
- The span ID,
- The parent span,
- The target service,
- The start time,
- The end time,
- The response time.

For example:

```json
{
  "TraceID": "T1",
  "SpanID": "S1",
  "parent": "User",
  "target": "Service1",
  "costTime": "88ms"
}
```

This span means that the user request called Service1 and it took 88 milliseconds.

---

### 4.3 Inclusive Latency

**Inclusive latency** is the total time of a service call, including time spent waiting for child services.

Imagine Service A calls Service B and Service C. If Service A takes 100 ms total, that 100 ms includes both:

- Time spent by Service A itself,
- Time spent waiting for B and C.

So inclusive latency can be misleading. Service A might look slow even if the real problem is Service C.

---

### 4.4 Exclusive Latency

**Exclusive latency** is the time a service spends doing its own work, excluding time spent in child calls.

This is the key idea in SparseRCA.

If Service A takes 100 ms total, but 70 ms are spent waiting for child services, then Service A’s exclusive latency is only about 30 ms.

SparseRCA focuses on exclusive latency because it is closer to the true behavior of the service itself.

In simple words:

> Inclusive latency asks: “How long did this whole service call take?”  
> Exclusive latency asks: “How long did this service itself actually work?”

That distinction helps avoid blaming parent services for delays caused by child services.

---

## 5. Main Insight of SparseRCA

SparseRCA is built on this insight:

> A microservice is suspicious if its exclusive latency is abnormal for its current trace context and child-call pattern.

This means SparseRCA does not simply ask:

> “Which service took the longest?”

Instead, it asks a more precise question:

> “Given where this service appears in the trace and which child services it calls, is its own execution time unusually high?”

That is much more useful for RCA.

A service may normally take longer in one context than another. For example, Service A might behave differently when called from Service G than when called from Service X. It may also behave differently depending on whether it calls one child service or five child services.

SparseRCA models these differences.

---

## 6. SparseRCA Methodology

SparseRCA has two main phases:

1. **Training phase**
2. **Root cause inference phase**

The training phase learns normal exclusive-latency behavior from historical traces. The inference phase uses that learned behavior to score suspicious spans and rank likely root cause services.

---

# 6.1 Training Phase

During training, SparseRCA learns how long each kind of span should normally take.

The training process has three main parts:

1. Trace preprocessing,
2. Span exclusive-latency modeling,
3. Pattern parameter learning.

---

## 6.1.1 Trace Preprocessing

SparseRCA first breaks each trace into spans.

For each span, it extracts three things:

### 1. Span Exclusive Latency

SparseRCA calculates the span’s exclusive latency from inclusive latency.

Roughly:

```text
Exclusive latency = Span inclusive latency - non-overlapping child span latencies
```

This tells the model how much time the service itself spent.

---

### 2. Span Pattern

SparseRCA defines a **span pattern** using:

- The span’s **context**,
- The span’s **children set**.

The context describes the upstream path leading to the span.

Example:

```text
User → Service G → Service A
```

The children set describes which child services the span calls.

Example:

```text
{Service B, Service C}
```

So a span pattern may look like:

```text
Context: [G, A]
Children set: {B, C}
```

This means:

> Service A is being called in the context of G → A, and it calls B and C.

SparseRCA uses this pattern because the same service can have different behavior in different contexts.

---

### 3. Child Call Numbers

SparseRCA also counts how many times each child service is called.

For example:

```text
Service A calls Service B 2 times
Service A calls Service C 5 times
```

This matters because calling child services can add overhead. More child calls may naturally increase the exclusive latency of the parent span.

---

## 6.1.2 Span Exclusive-Latency Modeling

SparseRCA models exclusive latency as two components:

1. A component unrelated to the number of child calls,
2. A component related to the number of child calls.

The paper writes this idea as:

```text
ET(Si) = R(θ(P(Si))) + C(θ(P(Si))) · N(Si)
```

Where:

- `ET(Si)` is the exclusive latency of span `Si`,
- `P(Si)` is the pattern of the span,
- `N(Si)` is the number of child calls,
- `R` is the latency part not related to child call count,
- `C` is the latency part that grows with child call count,
- `θ(P(Si))` represents the learned parameters for the pattern.

In plain English:

> The time a service spends doing its own work has a base part, plus an extra part that depends on how many child calls it performs.

This is a simple but effective model.

---

## 6.1.3 Why Not Use a Deep Model?

The paper mentions that a Variational Autoencoder (VAE) could be used for learning distributions, but SparseRCA does not use it.

Why?

Because the testing traces are sparse. Sparse data can make deep models overfit or fail to converge. SparseRCA instead uses simpler statistical methods:

- Least squares for estimating expectations,
- EM algorithm for estimating variance.

This makes the method more suitable for small and uneven testing datasets.

---

# 6.2 Root Cause Inference Phase

When a test fails, SparseRCA analyzes the abnormal trace and ranks candidate root cause services.

The inference phase has four main steps:

1. Preprocess the testing trace,
2. Estimate expected exclusive latency,
3. Calculate span anomaly scores,
4. Modify scores using topology and produce service ranking.

---

## 6.2.1 Preprocess the Testing Trace

SparseRCA processes the testing trace the same way it processed training traces.

For each span, it extracts:

- Exclusive latency,
- Span pattern,
- Child call numbers,
- Trace topology.

---

## 6.2.2 Estimate Expected Exclusive Latency

For each span, SparseRCA estimates what the exclusive latency should normally be.

There are two cases:

---

### Case 1: Recorded Span Pattern

If the span pattern appeared in training data, SparseRCA uses the learned parameters for that pattern.

For example, if the model has already seen:

```text
Context: [G, A]
Children set: {B, C}
```

Then it can directly estimate the normal exclusive-latency distribution for that pattern.

---

### Case 2: Unrecorded Span Pattern

If the span pattern is new, SparseRCA uses **pattern prediction**.

This is important because testing systems change often. A new trace may contain a pattern that never appeared before.

SparseRCA handles this by:

1. Finding recorded patterns related to the new pattern,
2. Measuring similarity using edit distance,
3. Filtering the most useful related patterns,
4. Estimating parameters for the new pattern using weighted averages.

Example:

Historical patterns:

```text
P1: Service A calls {B, C}
P2: Service A calls {B, D}
```

New pattern:

```text
P3: Service A calls {B, C, D}
```

SparseRCA can use P1 and P2 to estimate behavior for P3 because P3 is similar to both.

This lets SparseRCA generalize to unseen trace structures.

---

## 6.2.3 Calculate Span Anomaly Score

Once SparseRCA estimates the normal exclusive-latency distribution for a span, it compares the actual observed exclusive latency with the expected value.

If the actual exclusive latency is much larger than expected, the span gets a high anomaly score.

The paper’s score combines:

- Standardized deviation,
- Relative deviation.

In intuitive terms:

> A span is suspicious if it is much slower than expected, especially relative to its normal behavior.

This produces a raw root cause score for each span.

---

## 6.2.4 Modify Scores Using Personalized PageRank

A service can look suspicious because of a problem in a child service. For example:

```text
Service A → Service B → Service C
```

If Service C is slow, Service B and Service A may also look slow because they wait for C.

SparseRCA uses trace topology to correct this problem.

It applies **personalized PageRank** to reallocate some suspiciousness from ancestor spans back toward child spans. The goal is to reduce false blame on parent services and better identify the downstream service that truly caused the problem.

The final service score is computed from span scores. If a service appears in multiple spans, SparseRCA uses the highest final span score for that service.

Finally, SparseRCA outputs a ranked list:

```text
1. Most likely root cause service
2. Second most likely root cause service
3. Third most likely root cause service
...
```

---

## 7. How SparseRCA Differs from Previous Methods

SparseRCA is different from many earlier RCA approaches in several ways.

---

### 7.1 It Does Not Need Human Labels

Some RCA methods need engineers to label traces or root causes. SparseRCA is unsupervised. It learns from historical traces without requiring manual fault labels for training.

This is useful in testing environments because manual labeling is expensive and quickly becomes outdated.

---

### 7.2 It Does Not Depend on Dense Aggregated Metrics

Many methods use metrics aggregated over time windows, such as average latency or error rate. SparseRCA avoids relying on these unstable metrics.

Instead, it works at **span granularity**.

This is why it can handle sparse traces better.

---

### 7.3 It Uses Exclusive Latency

SparseRCA focuses on the time a service spends doing its own work. This helps distinguish between:

- A service that is truly slow,
- A service that only looks slow because it is waiting for a child service.

---

### 7.4 It Can Handle New Trace Patterns

SparseRCA includes a pattern prediction module for unseen span patterns. This helps it adapt to changing testing environments.

---

### 7.5 It Uses Topology to Refine Blame

SparseRCA does not rely only on latency abnormality. It also considers the trace structure and uses personalized PageRank to adjust scores.

This helps address failure propagation.

---

## 8. Experimental Evaluation

The authors evaluate SparseRCA using a real-world dataset from the testing environment of a large e-commerce company.

The dataset contains approximately:

- **6,080 training traces**
- **120 testing traces**
- **29 days of data**
- **507 microservices**
- **10.6 average services per trace**
- **38.7 average spans per trace**

The test traces are abnormal traces labeled by experts with root causes. The remaining unlabeled traces are used for training.

---

## 9. Evaluation Metric: Top-k Accuracy

The paper uses **top-k accuracy**.

This means:

> Did the true root cause appear in the top k services ranked by the RCA algorithm?

Examples:

- **A@1**: true root cause is ranked first.
- **A@3**: true root cause is in the top 3.
- **A@5**: true root cause is in the top 5.

This metric is useful because RCA tools often provide a ranked list of suspects. Even if the root cause is not ranked first, being in the top 3 or top 5 can still greatly help engineers.

---

## 10. Main Results

SparseRCA is compared with several baseline methods:

- MicroHECL,
- AutoMap,
- MicroScope,
- MicroRank.

The reported results are:

| Method | A@1 | A@3 | A@5 |
|---|---:|---:|---:|
| MicroHECL | 19.3% | 26.4% | 39.5% |
| AutoMap | 40.7% | 50.6% | 61.5% |
| MicroScope | 40.3% | 66.3% | 73.0% |
| MicroRank | 61.2% | 67.6% | 73.0% |
| **SparseRCA** | **66.1%** | **86.4%** | **88.1%** |

SparseRCA performs best across all three metrics.

The improvement is especially strong at A@3 and A@5. This means SparseRCA is particularly good at putting the true root cause near the top of the recommended list.

The paper also reports that SparseRCA trains in about **12 minutes** on the full training set and takes about **0.2 seconds per trace** during inference.

---

## 11. Ablation Study

The paper also studies whether different parts of SparseRCA actually matter.

The complete model includes three important components:

1. Pattern-based modeling,
2. Distribution-based anomaly scoring,
3. Root cause score modification using topology.

When these components are removed, performance decreases.

This shows that SparseRCA’s performance does not come from just one trick. Its effectiveness comes from combining:

- Span-level exclusive latency,
- Pattern-aware modeling,
- Handling of child call counts,
- Topology-based score refinement.

---

## 12. Robustness Under Even Sparser Traces

The authors also test SparseRCA with smaller training subsets.

The goal is to see whether the model still works when traces become even sparser.

The result is encouraging: SparseRCA maintains good top-k accuracy even when trained with fewer traces. It can outperform the best baseline with only a fraction of the training data.

This supports the paper’s main argument:

> SparseRCA is suitable for sparse testing environments.

---

## 13. What the Conclusion Says

The conclusion states that SparseRCA is a trace-based RCA algorithm designed for end-to-end software testing scenarios with:

- Frequent system updates,
- Sparse traces,
- Discontinuous trace-aggregated metrics,
- Newly appearing trace span patterns.

SparseRCA performs RCA at span granularity by analyzing exclusive latency decomposition. This helps overcome the limitations of traditional metrics aggregated from traces. It can also estimate pattern parameters for new span patterns, allowing it to infer exclusive latency anomalies more accurately.

The authors conclude that experiments on more than 6,000 traces from a large e-commerce testing environment show SparseRCA outperforms existing baselines in top-k accuracy and adapts well to dynamic microservice testing environments.

---

## 14. Strengths of SparseRCA

SparseRCA has several important strengths.

### 14.1 Practical for Testing Environments

It is designed for testing environments, not only production systems. This makes it useful for software development pipelines.

### 14.2 Works with Sparse Data

It avoids relying on dense time-series metrics and instead uses span-level information.

### 14.3 Does Not Require Manual Labels for Training

Its unsupervised nature reduces the burden on engineers.

### 14.4 Handles Changing Trace Structures

Its pattern prediction module helps with new trace topologies introduced by software updates.

### 14.5 Uses a Clear Latency Model

Exclusive latency provides a more direct signal about which service itself is abnormal.

---

## 15. Limitations and Threats to Validity

The paper also discusses limitations.

### 15.1 Dataset Scope

SparseRCA is evaluated on data from a large e-commerce company’s testing environment. The results are promising, but more evaluation across different industries and systems would strengthen the evidence.

### 15.2 Expert Labels

The test set root cause labels are manually annotated by operations engineers. These labels reflect practical expertise, but labeling standards may vary across organizations.

### 15.3 Linear Assumption

SparseRCA assumes that a span’s exclusive latency increases approximately linearly with the number of child calls. This worked well in the studied dataset, but real-world microservice interactions may sometimes be more complex.

### 15.4 Root Cause Definition

The paper defines the root cause as the microservice most responsible for a trace being abnormal due to SLO violation. This is clear and actionable, but root causes in complex systems can sometimes involve multiple services, infrastructure, configuration, or external dependencies.

---

## 16. Simple Example

Suppose a failed trace looks like this:

```text
User request
   ↓
Service A
   ├── Service B
   └── Service C
```

The inclusive latencies are:

```text
Service A: 100 ms
Service B: 20 ms
Service C: 70 ms
```

A naive method might blame Service A because it has the largest total latency.

SparseRCA asks:

```text
How much time did A itself spend?
How much time did B itself spend?
How much time did C itself spend?
```

If Service A spent only 10 ms doing its own work, and most of its time was waiting for Service C, then A is probably not the root cause.

If Service C normally takes 20 ms but now takes 70 ms, SparseRCA gives C a high anomaly score.

Then topology-based score modification helps push suspicion from A back toward C.

Final ranking might be:

```text
1. Service C
2. Service A
3. Service B
```

This is much more useful for engineers.

---

## 17. Final Takeaway

SparseRCA is important because it changes how RCA is done in microservice testing.

Traditional methods often assume:

> “I have many traces, stable behavior, and enough historical data to build reliable aggregated metrics.”

SparseRCA assumes a harder but more realistic testing scenario:

> “I have few traces, changing service call structures, and no reliable aggregated metrics.”

Its solution is to analyze each trace at span granularity, model each span’s exclusive latency according to its context and child-call pattern, detect abnormal exclusive latency, and refine root cause scores using topology.

In one sentence:

> **SparseRCA is an unsupervised trace-based RCA method that finds likely faulty microservices in sparse and fast-changing testing environments by modeling abnormal exclusive latency at the span level and refining suspicion using trace topology.**

---

## 18. Quick Summary

SparseRCA solves root cause analysis for sparse microservice testing traces.

It is needed because:

- Testing traces are sparse,
- Systems change frequently,
- Human knowledge becomes outdated,
- Aggregated metrics become unstable,
- New trace structures appear after updates.

It works by:

1. Breaking traces into spans,
2. Calculating exclusive latency,
3. Modeling normal span behavior using context and child-call counts,
4. Predicting behavior for unseen span patterns,
5. Scoring abnormal spans,
6. Using personalized PageRank to refine root cause scores,
7. Ranking suspicious services.

Its results show:

- 66.1% A@1,
- 86.4% A@3,
- 88.1% A@5,
- Better performance than baseline methods,
- Fast inference at about 0.2 seconds per trace.

The paper’s main contribution is making RCA more practical for real testing environments where traces are sparse and microservices evolve quickly.

---

## Sources

1. Zhenhe Yao et al., *SparseRCA: Unsupervised Root Cause Analysis in Sparse Microservice Testing Traces*, ISSRE 2024.  
   https://netman.aiops.org/wp-content/uploads/2024/09/SparseRCA__Unsupervised_Root_Cause_Analysis_in_Sparse_Microservice_Testing_Traces__ISSRE24_Camera_Ready_.pdf

2. IEEE Xplore record for the paper.  
   https://ieeexplore.ieee.org/document/10771488/

3. ISSRE 2024 Research Track program, “Root Cause Analysis and Program Repair.”  
   https://issre.github.io/2024/program_research.html

4. DBLP ISSRE 2024 proceedings listing.  
   https://dblp.org/db/conf/issre/issre2024
