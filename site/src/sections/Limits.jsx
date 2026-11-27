import { useRef } from 'react';
import { limits } from '../copy.js';
import { d, src } from '../data.js';
import { useInView } from '../motion.js';
import SplitHeading, { Wipe } from '../components/SplitHeading.jsx';
import Src from '../components/Src.jsx';

// N-07: test-set use, negative results and the checks we ran on ourselves.
export default function Limits() {
  const ref = useRef(null);
  const seen = useInView(ref);
  let n = 0;
  return (
    <section id="limits" className="limits" aria-labelledby="limits-title">
      <Wipe className="kicker mono">{limits.kicker}</Wipe>
      <SplitHeading id="limits-title" className="h2 disp" parts={limits.title} />
      <div ref={ref}>
        {limits.groups.map((g, gi) => (
          <div key={g.h} className="lim-g">
            <h3 className="lim-h disp">{g.h}</h3>
            <ol className="lims" style={{ listStyle: 'none', margin: 0, padding: 0 }}>
              {g.items.map((it, i) => {
                n += 1;
                return (
                  <li key={n} className={`lim rv${seen ? ' in' : ''}`} style={{ transitionDelay: `${(gi * 2 + i) * 0.06}s` }}>
                    <div className="n mono">{String(n).padStart(2, '0')}</div>
                    <p>{it.t(d)}{it.s && <> <Src href={src(it.s)} /></>}</p>
                  </li>
                );
              })}
            </ol>
          </div>
        ))}
      </div>
    </section>
  );
}
