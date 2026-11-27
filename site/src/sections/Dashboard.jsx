import { useRef } from 'react';
import { dashboard } from '../copy.js';
import { useInView } from '../motion.js';
import SplitHeading, { Wipe } from '../components/SplitHeading.jsx';

// N-06: three screenshots of dashboard v2 (docs/dashboard_v2/screens/, converted to webp).
export default function Dashboard() {
  const ref = useRef(null);
  const seen = useInView(ref);
  return (
    <section id="dashboard" className="dash" aria-labelledby="dashboard-title">
      <Wipe className="kicker mono">{dashboard.kicker}</Wipe>
      <SplitHeading id="dashboard-title" className="h2 disp" parts={dashboard.title} emClass="plum" />
      <p className="lede">{dashboard.body}</p>
      <div ref={ref} className="shots">
        {dashboard.shots.map((s, i) => (
          <figure key={s.src} className={`shot shot-${s.src} rv${seen ? ' in' : ''}`} style={{ transitionDelay: `${i * 0.1}s` }}>
            <a href={`/dashboard/${s.src}-1440.webp`} target="_blank" rel="noopener noreferrer" aria-label={`Open full-size screenshot: ${s.cap}`}>
              <img
                src={`/dashboard/${s.src}-1440.webp`}
                srcSet={`/dashboard/${s.src}-720.webp 720w, /dashboard/${s.src}-1440.webp 1440w`}
                sizes="(max-width: 900px) 100vw, 60vw"
                width={s.w}
                height={s.h}
                alt={s.alt}
                loading="lazy"
                decoding="async"
              />
            </a>
            <figcaption>{s.cap}</figcaption>
          </figure>
        ))}
      </div>
    </section>
  );
}
