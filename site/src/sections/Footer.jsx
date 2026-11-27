import { useRef } from 'react';
import { team, footer } from '../copy.js';
import { DOCS } from '../sources.js';
import { useInView } from '../motion.js';
import Rich from '../components/Rich.jsx';
import SplitHeading, { Wipe } from '../components/SplitHeading.jsx';

// N-08 team (names only: no e-mails, phone numbers or registration numbers) and the footer.
export function Team() {
  const ref = useRef(null);
  const seen = useInView(ref);
  return (
    <section id="team" className="team-sec" aria-labelledby="team-title">
      <Wipe className="kicker mono">{team.kicker}</Wipe>
      <SplitHeading id="team-title" className="h2 disp" parts={team.title} emClass="plum" />
      <div ref={ref} className={`team-grid rv${seen ? ' in' : ''}`}>
        <div>
          <p className="kicker mono">{team.guideLabel}</p>
          <p className="person disp">{team.guide}</p>
        </div>
        <div>
          <p className="kicker mono">{team.membersLabel}</p>
          <ul className="people">
            {team.members.map((m) => <li key={m} className="person disp">{m}</li>)}
          </ul>
        </div>
        <div>
          <p className="kicker mono">{team.linksLabel}</p>
          <ul className="doc-links">
            {team.links.map(([k, label]) => (
              <li key={k}>
                <a href={DOCS[k]} target="_blank" rel="noopener noreferrer">{label} <span aria-hidden="true">↗</span></a>
              </li>
            ))}
          </ul>
        </div>
      </div>
      <p className="uni">{team.uni}</p>
    </section>
  );
}

export default function Footer() {
  return (
    <footer className="foot">
      <div className="foot-r">
        <p className="name disp"><Rich parts={footer.name} /></p>
        <p className="full">{footer.full}</p>
      </div>
      <div className="foot-r">
        <p>{footer.data}</p>
      </div>
    </footer>
  );
}
