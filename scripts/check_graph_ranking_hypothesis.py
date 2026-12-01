#!/usr/bin/env python3
"""Paired synthetic check: choose by propagated p_eff, rank by p_eff or own p_own."""
from __future__ import annotations
import argparse, json, random
from pathlib import Path
from simulate import (ROOT, bootstrap_seed_ci, classify_run, estimate_population_mastery_prior,
                      prepare_content)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=ROOT / 'docs/sim/config.json')
    parser.add_argument('--out', type=Path, default=ROOT / 'docs/sim/protocol-v3/graph-ranking-hypothesis.json')
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding='utf-8'))
    content, skills, questions = prepare_content()
    params = dict(content['models']['bkt'])
    prior = estimate_population_mastery_prior(skills, config)
    if abs(prior - config['baseline_p_init']) > 1e-8:
        raise ValueError(f"baseline p_init mismatch: {prior:.8f}")
    params['p_init'] = config['baseline_p_init']
    config['misconceptions'] = content.get('misconceptions', [])
    paired = {'p_eff_rank': [], 'p_own_rank': []}
    seed_values = {key: [] for key in paired}
    for seed in range(config['seed_start'], config['seed_start'] + config['seed_count']):
        current = {key: [] for key in paired}
        for learner in range(config['learners_per_seed']):
            participant_seed = seed * 1000003 + learner * 97
            for key, rank_own in (('p_eff_rank', False), ('p_own_rank', True)):
                row = classify_run('information_gain_graph', participant_seed, skills, questions, params, config,
                                   misconception_match=config['misconception_match_probability'],
                                   rank_graph_own_state=rank_own)
                current[key].append(row)
                paired[key].append(row)
        for key in paired:
            seed_values[key].append({metric: sum(row[metric] for row in current[key]) / len(current[key])
                                     for metric in ('precision_at_3','recall_at_3','questions_to_first_root_hit')})
    output = {'synthetic_only': True, 'paired_seeds': config['seed_count'],
              'learners_per_seed': config['learners_per_seed'], 'selection': 'both choose questions using propagated p_eff',
              'ranking': 'p_eff rank: propagated state; p_own rank: unpropagated BKT posterior', 'results': {}}
    for key, rows in paired.items():
        output['results'][key] = {}
        for metric in ('precision_at_3','recall_at_3','questions_to_first_root_hit'):
            means = [row[metric] for row in seed_values[key]]
            ci = bootstrap_seed_ci(means, random.Random(20261107), config['bootstrap_iterations'])
            output['results'][key][metric] = {'mean': sum(means)/len(means), 'ci95': {'low':ci[0], 'high':ci[1]}}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(output, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
