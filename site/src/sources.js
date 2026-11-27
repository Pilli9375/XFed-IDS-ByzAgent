// Source links. Every link target is an entry of a JSON file's own `source` list,
// selected by a substring; paths are never typed here. Entries like
// "tools/x.py::fn" or "tools/x.py (note)" link to the file part only.

export const REPO = 'https://github.com/Pilli9375/XFed-IDS-ByzAgent';
const BLOB = REPO + '/blob/master/';

export const filePart = (entry) => entry.split('::')[0].replace(/\s*\(.*$/, '').trim();

export function pick(sourceList, match) {
  const hit = sourceList.find((s) => filePart(s).includes(match));
  if (!hit) throw new Error(`source "${match}" not found in [${sourceList.join(', ')}]`);
  return filePart(hit);
}

export const ghUrl = (path) => BLOB + path;

// Which source entry backs each displayed number. Where the computing file is
// git-ignored (flip_log.csv, streamed_pool.npz), the link goes to the tracked
// file in the same source list instead.
export const SRC = {
  flows: ['headline', 'data/processed/clean_log.json'],
  classes: ['headline', 'data/processed/clean_log.json'],
  orgs: ['headline', 'data/processed/partitions/manifest.json'],
  centralF1: ['headline', 'results/aggregated/centralized_headline.csv'],
  macroF1: ['headline', 'results/aggregated/federated_headline.csv'],
  servedModel: ['headline', 'results/inspection/best_rounds_manifest.json'],
  agreement: ['agreement', 'results/inspection/agreement_metrics.csv'],
  floor: ['agreement', 'results/inspection/centralized_instability_floor.csv'],
  chance: ['agreement', 'tools/agreement_metrics.py'],
  ci: ['ci', 'tools/chat04_closeout.py'],
  composition: ['story', 'silo_family_composition_'],
  perSilo: ['story', 'results/inspection/per_silo_agreement.csv'],
  multiKrum: ['baselines', 'multikrum_f3_a0.5_s42_poisoned_f3_sudden_silos0-3-5/krum_selection.jsonl'],
  krumCost: ['baselines', 'krumclassical_f3_a0.5_s42/final_metrics.json'],
  attackSignal: ['baselines', 'docs/contribution_b_results.md'],
  trendRange: ['byz', 'docs/contribution_b_results.md'],
  lockedClaim: ['byz', 'docs/contribution_b_results.md'],
  alerts: ['replay', 'results/explanations/fedavg_a0.5_s42/sentences.json'],
  xgbF1: ['headline', 'results/aggregated/xgboost_headline.csv'],
  prereg: ['prereg', 'results/federated_methods/test_once/result.json'],
  preregDoc: ['prereg', 'docs/preregistration_accuracy.md'],
  audit: ['prereg', 'docs/test_set_exposure_audit.md'],
  latency: ['efficiency', 'results/efficiency/inference_speed_summary.json'],
  bytes: ['efficiency', 'results/efficiency/communication.json'],
  compression: ['efficiency', 'results/efficiency/update_compression.json'],
  prescreen: ['efficiency', 'results/efficiency/agent_prescreen_replay.json'],
  checkNumbers: ['checks', 'paper/number_check.md'],
  checkNumbersReport: ['checks', 'docs/report/number_check.md'],
  checkCitations: ['checks', 'paper/citation_check.md'],
  checkOverlap: ['checks', 'paper/overlap_check.md'],
  checkOverlapReport: ['checks', 'docs/report/overlap_check.md'],
};

// Documents the page links to by name (not numbers). Public files only: never private/ or the
// Word paper (it carries the guide's e-mail). Checked by scripts/check-sources.mjs.
export const DOCS = {
  repo: REPO,
  paper: BLOB + 'paper/main.pdf',
  report: BLOB + 'docs/report/XFed_Capstone_Report.pdf',
};
export const DOC_PATHS = { paper: 'paper/main.pdf', report: 'docs/report/XFed_Capstone_Report.pdf' };
