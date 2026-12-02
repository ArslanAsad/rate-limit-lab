import Link from "next/link";
export default function Engineering() {
  return (
    <article className="doc">
      <h1>
        Architecture<span>.</span>
      </h1>
      <p>Follow a request from configuration to the activity feed.</p>
      <section>
        <h2>Admission and dispatch</h2>
        <p>
          FastAPI validates the configuration and reserves a run slot in Redis.
          A bounded generator sends actual HTTP requests across two workers. The
          distributed preset maps five client identities to one allowance.
        </p>
      </section>
      <section>
        <h2>One decision in Redis</h2>
        <p>
          Each worker executes one atomic Lua decision using Redis server time.
          The response includes the limit, remaining allowance, and reset
          timestamp. A rejected request returns HTTP 429 with Retry-After in
          seconds.
        </p>
      </section>
      <section>
        <h2>Measurement and recovery</h2>
        <p>
          The generator records the response, latency, and client identity.
          Either worker can serve progress and records. Owner leases release
          capacity after interruption, and partial results remain inspectable
          for about 15 minutes from admission.
        </p>
      </section>
      <p>
        <Link href="/">Open playground</Link>
      </p>
    </article>
  );
}
