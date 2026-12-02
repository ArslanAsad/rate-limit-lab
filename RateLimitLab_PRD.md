# RateLimitLab --- Product Requirements Document (PRD)

**Product:** RateLimitLab\
**Category:** Backend Infrastructure / Developer Tools\
**Version:** 1.0\
**Status:** Proposed\
**Target implementation:** 2--3 weeks\
**Primary objective:** Build a publicly accessible, interactive
rate-limiting playground that demonstrates real API traffic control,
distributed rate limiting, and backend performance.

------------------------------------------------------------------------

# 1. Product Overview

## 1.1 What is RateLimitLab?

RateLimitLab is an interactive web application that allows users to
experiment with API rate limiting.

Users can configure rate-limiting algorithms, define request limits,
generate concurrent API traffic, and observe how a real backend handles
incoming requests.

The platform provides a visual interface for understanding concepts such
as:

-   Rate limiting and throttling
-   Token Bucket, Sliding Window, and Fixed Window algorithms
-   Distributed rate limiting using Redis
-   Burst traffic handling
-   Concurrent request processing
-   HTTP 429 responses
-   API performance and latency

Unlike a conventional educational simulator, RateLimitLab implements
actual rate-limiting middleware. Traffic is sent to real API endpoints,
and the backend makes genuine allow/reject decisions.

The visualization layer displays the results of those real decisions.

## 1.2 Core Value Proposition

A user should be able to open RateLimitLab, configure a rate-limiting
scenario, run a traffic test, and understand how the system behaves
within approximately two minutes.

The product should demonstrate both:

1.  A useful, approachable interactive experience for non-technical
    users.
2.  Meaningful backend engineering and distributed-systems concepts for
    technical reviewers.

## 1.3 Product Positioning

RateLimitLab is not intended to be a production API gateway or a full
observability platform.

It is a focused, functional demonstration of real rate-limiting
infrastructure, packaged in an accessible interactive experience.

------------------------------------------------------------------------

# 2. Target Users

### Primary: Recruiters and engineering reviewers

People evaluating the developer's engineering capabilities.

They should be able to: - Open the application without creating an
account. - Understand what the application does. - Run a predefined
demonstration. - Experiment with rate limits. - See actual accepted and
rejected requests. - Understand the technical decisions behind the
implementation.

### Secondary: Developers and students

People who want to understand or experiment with rate-limiting
algorithms.

They should be able to: - Configure their own limits. - Compare
algorithms. - Observe burst handling. - Experiment with concurrent
traffic. - Inspect API responses and rate-limit headers.

------------------------------------------------------------------------

# 3. Product Goals

## 3.1 Must-Have Goals

1.  Implement three genuine rate-limiting algorithms.
2.  Support Redis-backed distributed rate limiting.
3.  Provide a working traffic-generation mechanism.
4.  Handle concurrent requests correctly.
5.  Display real-time or near-real-time test results.
6.  Expose actual HTTP 429 responses when limits are exceeded.
7.  Provide an accessible, polished web interface.
8.  Offer a predefined demo that can be tested without registration.
9.  Keep hosting and infrastructure costs low.
10. Include sufficient documentation to explain the engineering
    decisions.

## 3.2 Non-Goals

The initial release will NOT attempt to build:

-   A commercial API gateway.
-   A general-purpose load-testing service.
-   A Kubernetes-based deployment platform.
-   A microservices ecosystem.
-   A full authentication and subscription system.
-   A complex user-management dashboard.
-   A billing system.
-   A production-grade distributed observability platform.
-   An unrestricted public endpoint for arbitrary traffic generation.

Avoid adding infrastructure simply to make the project appear more
sophisticated.

------------------------------------------------------------------------

# 4. Core Features and Requirements

## 4.1 Rate-Limiting Algorithms

Implement the following algorithms as independent, testable components.

### A. Fixed Window Counter

**Description:** Divides time into fixed intervals and tracks the number
of requests received within each interval.

Example: - Limit: 10 requests - Window: 60 seconds - First 10 requests:
allowed - Subsequent requests: rejected until the next window

Requirements: - Correct window boundary handling. - Atomic counter
increments. - Automatic expiration of counters. - Accurate
remaining-request calculation. - Correct reset time.

### B. Sliding Window

**Description:** Tracks requests across a rolling time interval rather
than resetting at fixed boundaries.

Use an implementation that is appropriate for Redis-backed concurrent
execution.

Requirements: - Accurate rolling-window enforcement. - Expiration of old
request records. - Atomic execution of the check-and-update operation. -
Correct handling of simultaneous requests. - Accurate remaining-request
calculation.

A Redis sorted-set implementation with Lua scripting is a suitable
approach.

### C. Token Bucket

**Description:** Maintains a bucket of tokens. Each incoming request
consumes one token. Tokens replenish over time at a configured rate.

Requirements: - Configurable bucket capacity. - Configurable token
refill rate. - Support for burst traffic. - Correct token replenishment
over elapsed time. - Atomic token consumption. - Accurate retry-after
calculation when the bucket is empty.

Use Redis-backed state and atomic operations.

### Algorithm Comparison

Users should be able to understand the differences through: - Requests
allowed. - Requests rejected. - Burst handling. - Recovery behaviour. -
How the algorithm treats time windows.

The interface should explain each algorithm in plain language.

------------------------------------------------------------------------

## 4.2 Configurable Rate-Limiting Rules

Users should be able to configure:

  Setting               Description                     Suggested default
  --------------------- ------------------------------- -------------------
  Algorithm             Rate-limiting strategy          Token Bucket
  Request limit         Maximum allowed requests        10
  Time window           Duration of the limit           60 seconds
  Bucket capacity       Maximum token count             10
  Refill rate           Tokens replenished per second   1
  Client count          Number of simulated clients     5
  Requests per client   Requests generated per client   20
  Request concurrency   Maximum simultaneous requests   10

Only display settings relevant to the selected algorithm.

Validate user inputs and enforce sensible upper bounds.

------------------------------------------------------------------------

## 4.3 Traffic Generation Engine

This is a central feature of RateLimitLab.

The application must generate actual HTTP requests against the backend's
rate-limited endpoint.

Example scenario:

-   5 simulated clients.
-   20 requests per client.
-   100 total requests.
-   Configured limit: 10 requests per minute.
-   Algorithm: Token Bucket.

The backend must process these requests and return genuine responses.

Requirements:

1.  Generate requests using actual HTTP calls.
2.  Support concurrent execution.
3.  Assign requests to identifiable simulated clients.
4.  Associate requests with a unique test/run identifier.
5.  Capture each response's status code.
6.  Record request latency.
7.  Capture rate-limit headers.
8.  Aggregate the results after execution.
9.  Display progress while the test is running, where practical.

The traffic generator may operate server-side to avoid browser
connection limitations and to ensure consistent testing.

It must not bypass the rate-limiting middleware.

### Important

Do not fabricate requests, response codes, latency values, or metrics
for the dashboard.

All displayed test results must originate from actual requests and
backend responses.

------------------------------------------------------------------------

## 4.4 Live Traffic Dashboard

Build an interactive dashboard that presents the outcome of each traffic
test.

### Primary metrics

-   Total requests.
-   Successful requests.
-   Rejected requests.
-   Success rate.
-   Rejection rate.
-   Average latency.
-   Minimum latency.
-   Maximum latency.
-   Requests per second.

### Visualizations

Include:

**Request Distribution** - Allowed vs rejected requests. - Clearly
distinguish HTTP 2xx and HTTP 429 responses.

**Traffic Timeline** - Show requests over time. - Distinguish accepted
and rejected traffic.

**Request Activity Feed** - Show individual requests as they are
processed. - Include client identifier, status code, latency, and
timestamp.

**Algorithm Configuration** - Display the algorithm and configured
limits used during the test.

### Dashboard Behaviour

-   Update while a test is running where feasible.
-   Display a clear completed state.
-   Support running another test.
-   Provide a way to clear/reset the current test results.
-   Handle failed tests and interrupted connections gracefully.

Do not use arbitrary animation to imply that traffic is being processed.

------------------------------------------------------------------------

## 4.5 API Response Inspection

Users should be able to inspect actual API responses.

Implement appropriate rate-limit headers, including:

-   `X-RateLimit-Limit`
-   `X-RateLimit-Remaining`
-   `X-RateLimit-Reset`
-   `Retry-After` when applicable

For accepted requests, return an appropriate success response.

For rejected requests, return:

HTTP status: `429 Too Many Requests`

The response body should contain a useful explanation and retry
information.

Provide a request inspection view showing: - HTTP method. - Endpoint. -
Response status. - Response headers. - Response body. - Request latency.

Use consistent response formats across algorithms.

------------------------------------------------------------------------

## 4.6 Predefined Demo Scenarios

Provide ready-to-run scenarios so recruiters can explore the product
without configuring everything themselves.

Suggested scenarios:

### Scenario 1: Basic Rate Limiting

-   Fixed Window.
-   10 requests per 60 seconds.
-   30 incoming requests.

Purpose: Demonstrate how requests exceeding a limit are rejected.

### Scenario 2: Burst Traffic

-   Token Bucket.
-   Bucket capacity: 10.
-   Refill rate: 1 token per second.
-   30 concurrent incoming requests.

Purpose: Demonstrate how Token Bucket handles bursts.

### Scenario 3: Rolling Window

-   Sliding Window.
-   10 requests per 60 seconds.
-   Requests distributed across the time window.

Purpose: Demonstrate the difference between fixed and rolling windows.

### Scenario 4: Distributed Clients

-   Redis-backed rate limiting.
-   Multiple simulated clients.
-   Shared rate-limit key.

Purpose: Demonstrate that multiple application requests/workers respect
a shared limit.

All scenarios must execute against the actual implementation.

------------------------------------------------------------------------

# 5. Technical Architecture

The initial architecture should prioritize simplicity, correctness, and
low deployment costs.

## 5.1 Suggested Technology Stack

### Frontend

-   Next.js.
-   TypeScript.
-   Tailwind CSS.
-   shadcn/ui.
-   Recharts or an equivalent charting library.

### Backend

-   Python.
-   FastAPI.
-   Redis integration using an asynchronous Redis client.
-   Pydantic for validation.

### Infrastructure

-   Redis for distributed rate-limit state.
-   Docker for local development and reproducible deployment.
-   GitHub Actions for automated testing and CI.

PostgreSQL is optional and should only be introduced if there is a
concrete requirement for persistent test history or additional
configuration storage.

Avoid introducing unnecessary dependencies.

## 5.2 High-Level Architecture

The system should contain the following logical components:

1.  Frontend dashboard.
2.  Configuration and scenario management API.
3.  Traffic generation engine.
4.  Rate-limiting middleware.
5.  Algorithm implementations.
6.  Redis state management.
7.  Metrics aggregation and result reporting.

A suggested request flow:

1.  User configures a test in the frontend.
2.  Frontend submits a test configuration.
3.  Backend validates the configuration.
4.  Traffic generator creates actual HTTP requests.
5.  Requests pass through the rate-limiting middleware.
6.  Middleware executes the selected algorithm using Redis.
7.  Requests receive success or rate-limit responses.
8.  Backend collects response information.
9.  Results are returned to the frontend.
10. Dashboard displays the measured outcome.

## 5.3 Redis and Distributed Enforcement

Redis is essential to the distributed rate-limiting demonstration.

Requirements: - Shared rate-limit state. - Atomic updates. - Correct
concurrent behaviour. - Appropriate key expiration. - Isolation between
independent test runs. - Separation between different client identities
when configured. - Protection against accidental key collisions.

Use Lua scripts or another suitable atomic mechanism where necessary.

Do not implement distributed rate limiting using ordinary
application-level dictionaries.

The application must behave correctly across multiple backend workers
sharing the same Redis instance.

## 5.4 Test Isolation

Each test run should have a unique identifier.

Redis keys should be namespaced to prevent interference between
independent tests.

For example:

`ratelimit:{run_id}:{algorithm}:{client_id}`

The exact key structure can be improved during implementation.

Ensure test state expires automatically after an appropriate period.

------------------------------------------------------------------------

# 6. API Design

Design a clean REST API.

Suggested endpoints:

  --------------------------------------------------------------------------------
  Method                  Endpoint                         Purpose
  ----------------------- -------------------------------- -----------------------
  GET                     `/health`                        Health check

  GET                     `/api/algorithms`                Available algorithms
                                                           and descriptions

  GET                     `/api/scenarios`                 Predefined scenarios

  POST                    `/api/tests`                     Create and execute a
                                                           traffic test

  GET                     `/api/tests/{run_id}`            Retrieve test
                                                           status/results

  GET                     `/api/tests/{run_id}/requests`   Retrieve individual
                                                           request records

  POST                    `/api/ratelimited/{algorithm}`   Actual rate-limited
                                                           endpoint
  --------------------------------------------------------------------------------

The exact endpoint design may be refined after inspecting implementation
requirements.

API responses should be typed, consistent, and documented.

Include appropriate error handling and HTTP status codes.

If a test runs asynchronously, expose a clear lifecycle such as queued,
running, completed, failed, and cancelled.

------------------------------------------------------------------------

# 7. Frontend Experience and Design

## 7.1 Design Direction

The product should feel like a polished infrastructure testing tool
rather than a generic admin dashboard.

Visual direction: - Modern developer-tool aesthetic. - Dark interface as
the primary theme. - Clear typography. - Restrained use of accent
colours. - Strong information hierarchy. - Clean charts and metric
cards. - Responsive layout. - Minimal unnecessary decoration.

The interface should be understandable to someone who has never studied
rate limiting.

## 7.2 Suggested Pages

### A. Landing / Playground Page

The main entry point.

Should include: - Product name and short explanation. - Algorithm
selector. - Configuration controls. - Predefined demo scenarios. - Run
Test button. - Short explanation of how rate limiting works.

A user should not need to navigate multiple pages to run their first
test.

### B. Test Results

Display: - Overall metrics. - Traffic visualizations. - Request
activity. - HTTP response distribution. - Algorithm configuration. -
Test completion status.

### C. Algorithm Explainer

Explain the three algorithms using: - Simple descriptions. - Visual
illustrations where useful. - Advantages and limitations. - Examples of
appropriate use cases.

### D. Engineering / Architecture Page

Explain: - System architecture. - Redis-backed distributed
enforcement. - Concurrency handling. - Atomic operations. - API response
headers. - Important engineering trade-offs.

This page should make the technical depth accessible to engineering
reviewers.

------------------------------------------------------------------------

# 8. Security and Abuse Prevention

Since the application will be publicly accessible, abuse prevention is
mandatory.

Requirements:

1.  Restrict the maximum requests per test.
2.  Restrict maximum concurrency.
3.  Limit the duration of each test.
4.  Apply rate limits to test-creation endpoints.
5.  Prevent users from targeting arbitrary external URLs.
6.  Validate all user-supplied configuration.
7.  Isolate test runs.
8.  Apply Redis key expiration.
9.  Avoid exposing Redis credentials or internal infrastructure details.
10. Implement appropriate CORS and request-size restrictions.

The traffic generator must only send requests to approved internal test
endpoints.

Do not create a public load-testing proxy.

Consider a global concurrency cap and a cooldown between test runs.

No account registration should be required for the initial demo.

------------------------------------------------------------------------

# 9. Testing Requirements

Testing is a major part of this project.

## 9.1 Algorithm Unit Tests

Each algorithm must have tests covering:

-   Requests below the limit.
-   Requests exactly at the limit.
-   Requests exceeding the limit.
-   Time-window expiration.
-   Burst traffic.
-   Token replenishment.
-   Boundary conditions.
-   Invalid configurations.

## 9.2 Concurrency Tests

Verify that simultaneous requests cannot bypass the configured limits.

For example:

Given a limit of 10 requests, if 100 concurrent requests arrive against
the same rate-limit key, the implementation must not accidentally allow
more than the configured number within the relevant window.

Test across multiple backend workers sharing Redis.

## 9.3 Integration Tests

Test: - Backend and Redis connectivity. - Rate-limit middleware. -
Actual HTTP status codes. - Response headers. - Independent test-run
isolation. - Multiple clients. - Traffic-generation behaviour.

## 9.4 Frontend Tests

Verify: - Configuration validation. - Scenario selection. - Test
execution. - Loading and progress states. - Result rendering. - Error
handling. - Responsive behaviour.

## 9.5 CI

Use GitHub Actions to run automated tests on pushes and pull requests.

------------------------------------------------------------------------

# 10. Deployment Requirements

The product must be deployable without requiring a complex cloud
infrastructure setup.

Suggested deployment:

  Component   Hosting preference
  ----------- -------------------------------------------------------------
  Frontend    Vercel
  Backend     Container-compatible hosting
  Redis       Managed Redis service with a suitable free or low-cost tier

Use environment variables for all credentials and connection strings.

Provide: - Dockerfile for the backend. - Docker Compose for local
development. - `.env.example`. - Deployment instructions. - Health
checks. - Production configuration guidance.

The frontend and backend should be independently deployable.

Do not hardcode deployment URLs.

### Cost objective

Minimize recurring costs.

Prefer free tiers or inexpensive services where available, but do not
compromise the correctness of the distributed rate limiter.

The application should also be runnable entirely locally using Docker
Compose.

------------------------------------------------------------------------

# 11. Documentation

The repository must include:

### README.md

-   What RateLimitLab is.
-   Screenshots or demo visuals.
-   Live demo link.
-   Features.
-   Technology stack.
-   Local setup.
-   Deployment instructions.

### ARCHITECTURE.md

-   High-level architecture.
-   Component responsibilities.
-   Request lifecycle.
-   Redis data model.
-   Distributed rate-limiting design.
-   Concurrency strategy.

### ALGORITHMS.md

-   Fixed Window explanation.
-   Sliding Window explanation.
-   Token Bucket explanation.
-   Implementation details.
-   Trade-offs and edge cases.

### API.md

-   Endpoint documentation.
-   Request/response examples.
-   Rate-limit headers.
-   Error responses.

Documentation should describe what is genuinely implemented. Do not
claim features that are not present.

------------------------------------------------------------------------

# 12. Acceptance Criteria

The project is considered complete when all of the following are
satisfied.

  -----------------------------------------------------------------------
  ID                      Requirement             Completion condition
  ----------------------- ----------------------- -----------------------
  AC-01                   Fixed Window            Correctly enforces
                                                  configured limits

  AC-02                   Sliding Window          Correctly enforces
                                                  rolling limits

  AC-03                   Token Bucket            Supports configurable
                                                  capacity and refill

  AC-04                   Redis                   Shared state works
                                                  across backend workers

  AC-05                   Atomicity               Concurrent requests
                                                  cannot bypass limits

  AC-06                   HTTP responses          Actual 2xx and 429
                                                  responses are generated

  AC-07                   Headers                 Correct rate-limit
                                                  headers are returned

  AC-08                   Traffic generator       Generates real HTTP
                                                  requests

  AC-09                   Dashboard               Displays metrics
                                                  derived from actual
                                                  requests

  AC-10                   Demo scenarios          All predefined
                                                  scenarios work

  AC-11                   Isolation               Separate tests do not
                                                  interfere with one
                                                  another

  AC-12                   Abuse prevention        Public
                                                  traffic-generation
                                                  limits are enforced

  AC-13                   Deployment              Application can be
                                                  deployed and accessed
                                                  publicly

  AC-14                   Documentation           Setup and architecture
                                                  are documented
  -----------------------------------------------------------------------

------------------------------------------------------------------------

# 13. Suggested Implementation Phases

These phases are a starting point, not a rigid implementation plan.

### Phase 1 --- Foundation

-   Repository and architecture setup.
-   Backend project structure.
-   Redis integration.
-   Health checks.
-   Initial frontend shell.
-   Local Docker Compose setup.

### Phase 2 --- Rate-Limiting Engine

-   Fixed Window.
-   Sliding Window.
-   Token Bucket.
-   Atomic Redis operations.
-   Unit and concurrency tests.

### Phase 3 --- Traffic Generation

-   Test configuration API.
-   Actual HTTP traffic generation.
-   Concurrent simulated clients.
-   Request metrics collection.
-   Test lifecycle management.

### Phase 4 --- Frontend Playground

-   Algorithm selector.
-   Configuration interface.
-   Preset scenarios.
-   Live or near-live results.
-   Request inspection.
-   Charts and metrics.

### Phase 5 --- Hardening and Deployment

-   Security and abuse protection.
-   Integration testing.
-   CI pipeline.
-   Deployment.
-   Documentation.
-   Final UI polish.

------------------------------------------------------------------------

# 14. Prioritization

## P0 --- Required for Initial Release

-   Three working algorithms.
-   Redis-backed state.
-   Atomic rate-limit enforcement.
-   Real HTTP traffic generation.
-   2xx/429 response handling.
-   Basic dashboard.
-   Predefined scenarios.
-   Public demo.
-   Basic abuse protection.

## P1 --- Important Improvements

-   Detailed request inspection.
-   Traffic timeline.
-   Algorithm comparison.
-   Engineering documentation.
-   Multi-worker concurrency verification.
-   Better test progress reporting.

## P2 --- Future Possibilities

-   Persistent test history.
-   Export test results.
-   Custom rate-limit policies.
-   Additional algorithms.
-   Advanced performance benchmarking.
-   Configurable rate-limit identities and policies.

Do not implement P2 features during the initial 2--3 week build unless
the core requirements are already complete.

------------------------------------------------------------------------

# 15. Product Quality Principles

The following principles should guide every implementation decision.

1.  **Real functionality over visual imitation.** Every metric must
    represent actual backend activity.
2.  **Correctness over complexity.** A correct Redis-backed algorithm is
    more valuable than unnecessary distributed infrastructure.
3.  **Usability over feature count.** A recruiter should be able to
    understand and test the product quickly.
4.  **Measurable engineering.** Demonstrate concurrency, rate-limit
    enforcement, and actual HTTP behaviour.
5.  **Cost awareness.** Avoid expensive always-on infrastructure.
6.  **Clear architecture.** Keep components modular and responsibilities
    understandable.
7.  **Honest documentation.** Clearly distinguish implemented features
    from planned capabilities.

------------------------------------------------------------------------

# 16. Instructions for Codex

Use this PRD as the product specification.

**Your first task is NOT to start implementing the application.**

First, inspect the existing repository (if one exists), understand its
current state, and produce a detailed implementation plan.

The plan must cover:

1.  Existing repository structure and technologies.
2.  Recommended architecture.
3.  Proposed directory structure.
4.  Backend component design.
5.  Rate-limiting algorithm implementation strategy.
6.  Redis data structures and atomic operations.
7.  Traffic-generation architecture.
8.  API endpoint contracts.
9.  Frontend page and component structure.
10. Testing strategy, especially concurrency and correctness.
11. Deployment strategy and cost considerations.
12. Potential technical risks and mitigation.
13. A realistic 2--3 week development breakdown.
14. Dependencies and their justification.

For every major technical decision, explain why it is appropriate for
this project.

Identify requirements that may be unnecessarily ambitious for the
initial release and recommend sensible simplifications without
compromising the core product.

Pay particular attention to: - Correctness of distributed rate
limiting. - Redis atomicity. - Concurrent request handling. - Isolation
between test runs. - Avoiding self-inflicted load and resource
exhaustion. - Ensuring dashboard metrics come from actual requests. -
Keeping the deployment affordable.

**Do not start coding until the implementation plan has been presented
and reviewed.**

The final implementation should be a polished, working, publicly
accessible product that a recruiter can test without cloning the
repository or configuring anything locally.
