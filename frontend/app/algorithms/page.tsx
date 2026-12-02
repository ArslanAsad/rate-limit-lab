import Link from "next/link";
export default function Algorithms() {
  return (
    <article className="doc">
      <h1>
        Algorithms<span>.</span>
      </h1>
      <p>Three ways to decide when the next request can pass.</p>
      <section>
        <h2>Fixed Window</h2>
        <p>
          A counter resets at aligned boundaries. A limit of ten per minute
          allows ten requests just before a boundary and another ten just after
          it. Use the basic preset to inspect the reset timestamp.
        </p>
      </section>
      <section>
        <h2>Sliding Window</h2>
        <p>
          Each accepted request holds a slot until its own window expires. This
          smooths boundary bursts and uses a Redis sorted set to track
          individual admissions. The rolling preset runs for 68 seconds so you
          can see slots reopen.
        </p>
      </section>
      <section>
        <h2>Token Bucket</h2>
        <p>
          A full bucket admits an initial burst. Each request spends one token
          and elapsed time earns credit up to capacity. Use it when occasional
          bursts are acceptable and the average rate matters.
        </p>
      </section>
      <p>
        <Link href="/">Open playground</Link>
      </p>
    </article>
  );
}
