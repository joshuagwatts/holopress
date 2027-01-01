#!/usr/bin/env python3
"""Aggregate merge9 bench vs published merge8 rows (work-merge8
results.jsonl/edit.jsonl/kodak-*.jsonl). Kodak: aggregates only."""
import json, collections, os
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
def rows(p):
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []
m8 = {(r['variant'], r['item']): r for r in rows(f'{HP}/work-merge8/results.jsonl')}
m8e = {r['item']: r for r in rows(f'{HP}/work-merge8/edit.jsonl')}
for tier, items in [('fast', 34), ('archive', 32)]:
    rs = [r for r in rows(f'{BASE}/results.jsonl') if r['variant'] == f'merge9-{tier}']
    if not rs: continue
    W = T = L = 0; wins = []
    for r in rs:
        b = m8[(f'merge8-{tier}', r['item'])]
        d = r['size'] - b['size']
        if d < 0: W += 1; wins.append((r['item'], r['size'], b['size'], d, r['hdr3']))
        elif d == 0: T += 1
        else: L += 1; wins.append(('LOSS ' + r['item'], r['size'], b['size'], d, r['hdr3']))
    print(tier, len(rs), 'size', sum(r['size'] for r in rs),
          'merge8', sum(m8[(f'merge8-{tier}', r['item'])]['size'] for r in rs),
          'W/T/L', W, T, L, 'pass', sum(r['pass'] for r in rs),
          'enc_cpu', round(sum(r['enc_cpu'] for r in rs), 1),
          'dec_cpu', round(sum(r.get('dec_cpu', 0) for r in rs), 2),
          'hdr', dict(collections.Counter(r['hdr3'] for r in rs)))
    for x in sorted(wins, key=lambda x: x[3]): print('  ', x)
    # trial spend from logs
    for key in ['hostcost cjxl adapt', 'hostcost jlm adapt', 'pattern-ctx trial',
                'kodak4 trial', 'pattern-basis trial', 'pixbit cfg']:
        print('   spend', key, sum(1 for r in rs for l in r['log'] if key in l))
rs = [r for r in rows(f'{BASE}/edit.jsonl') if r['variant'] == 'merge9-edit']
if rs:
    print('edit', len(rs), sum(r['size'] for r in rs),
          'merge8', sum(m8e[r['item']]['size'] for r in rs),
          'pass', sum(r['pass'] for r in rs),
          'enc_cpu', round(sum(r['enc_cpu'] for r in rs), 1))
for f, label in [('kodak-fast.jsonl', 'kodak fast'), ('kodak-archive-held.jsonl', 'kodak archive held')]:
    rs = rows(f'{BASE}/{f}')
    if not rs: continue
    by = collections.defaultdict(list)
    for r in rs: by[r['variant']].append(r)
    for v, vrs in by.items():
        print(label, v, len(vrs), 'size', sum(r['bytes'] for r in vrs),
              'pass', sum(r['pass'] for r in vrs),
              'enc_cpu', round(sum(r.get('enc_cpu', 0) for r in vrs), 1),
              'dec_cpu', round(sum(r.get('dec_cpu', 0) for r in vrs), 2),
              'hdr', dict(collections.Counter(r['hdr3'] for r in vrs)))
        for key in ['hostcost cjxl adapt', 'hostcost jlm adapt', 'pattern-ctx trial',
                    'kodak4 trial', 'pattern-basis trial', 'pixbit cfg']:
            print('   spend', key, sum(1 for r in vrs for l in r['log'] if key in l))
