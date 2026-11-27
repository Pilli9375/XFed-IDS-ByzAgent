import { useRef } from 'react';
import { results } from '../copy.js';
import { d, src } from '../data.js';
import { f3, f4 } from '../format.js';
import { AFTER_CURTAIN, useCurtain, useInView } from '../motion.js';
import SplitHeading, { Wipe } from '../components/SplitHeading.jsx';
import Src from '../components/Src.jsx';

// N-05: detection accuracy (FedAvg vs the one preregistered FedAvgM evaluation) and the cost of
// running the system. Kept apart from the explanation and trust checks.
export default function Results() {
  const secRef = useRef(null);
  const curtainRef = useRef(null);
  const tRef = useRef(null);
  const cRef = useRef(null);
  const seenT = useInView(tRef, { rootMargin: AFTER_CURTAIN });
  const seenC = useInView(cRef);
  useCurtain(secRef, curtainRef);
  const ALPHAS = ['0.1', '0.5', '5.0'];
  return (
    <section id="results" ref={secRef} className="limits-sec" aria-labelledby="results-title">
      <div ref={curtainRef} className="curtain curtain-cream" aria-hidden="true" />
      <div className="results">
        <Wipe className="kicker mono" rootMargin={AFTER_CURTAIN}>{results.kicker}</Wipe>
        <SplitHeading id="results-title" className="h2 disp" parts={results.title} rootMargin={AFTER_CURTAIN} />

        <div ref={tRef} className={`acc rv${seenT ? ' in' : ''}`}>
          <p className="sub mono">{results.accHead}</p>
          <div className="acc-scroll">
            <table className="acc-t">
              <thead>
                <tr>
                  <th scope="col">{results.colAlpha}</th>
                  <th scope="col">{results.colFedAvg} <Src href={src('macroF1')} /></th>
                  <th scope="col" className="pre">
                    {results.colFedAvgM(d)} <Src href={src('prereg')} />
                    <span className="tag mono">{results.preregTag}</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {ALPHAS.map((a) => (
                  <tr key={a}>
                    <th scope="row">{results.alphaLabel[a]}</th>
                    <td className="mono">{f3(d.fedF1[a])} <span className="pm">± {f3(d.fedF1Std[a])}</span></td>
                    <td className="mono pre">{f4(d.prereg.byAlpha[a].mean)} <span className="pm">± {f4(d.prereg.byAlpha[a].std)}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="fine">{results.refs(d)} <Src href={src('centralF1')} label="source: centralized MLP" /> <Src href={src('xgbF1')} label="source: XGBoost" /></p>
          <p className="fine">{results.prereg(d)} <Src href={src('preregDoc')} /></p>
          <p className="fine why">{results.whyF1(d)} <Src href={src('flows')} /></p>
        </div>

        <p className="sub mono cost-h">{results.costHead}</p>
        <ul ref={cRef} className="costs">
          {results.cards.map((c, i) => (
            <li key={c.key} className={`cost rv lift${seenC ? ' in' : ''}`} style={{ transitionDelay: `${i * 0.08}s` }}>
              <p className="k mono">{c.k}</p>
              <p className="v mono">{c.v(d)}</p>
              <p className="dd">{c.d(d)} <Src href={src(c.src)} /></p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
