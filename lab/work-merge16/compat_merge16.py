#!/usr/bin/env python3
"""Merge16 compat: synthetic + dev items only (no test split).
Hostile-env decode exact; hdr39 gradfix / hdr40 photoalpha-route
clean-reject by merge15 ref; off-switches; truncations no-crash.
Creator: Joshua Garrett Watts / Holowatts."""
import hashlib, os, random, subprocess, sys
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
NEW = os.path.join(BASE, 'hp6merge16'); REF = os.path.join(BASE, 'hp6merge15-ref')
fails = []
def run(binpath, args, inp, env_extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith('HP_')}
    env.update(env_extra)
    p = subprocess.run([binpath] + args, input=inp, capture_output=True,
                       env=env, timeout=1200)
    return p
def check(name, cond, extra=''):
    print(('PASS' if cond else 'FAIL'), name, extra, flush=True)
    if not cond: fails.append(name)
HOSTILE = dict(HP_MERGE16='0', HP_GRADFIX='0', HP_PHOTOALPHA='0',
               HP_TIMEOUTFIX='1', HP_BUDGET_CPU='0.001', HP_MERGE15='0',
               HP_TIER='edit')
def synth(kind, w, h, seed=7):
    rnd = random.Random(seed); px = bytearray()
    for y in range(h):
        for x in range(w):
            if kind == 'white': r = g = b = 255; a = 255
            elif kind == 'random':
                r, g, b, a = (rnd.randrange(256) for _ in range(4))
            elif kind == 'smooth':
                import math
                r = int(127 + 120 * math.sin(x * 0.11 + y * 0.03))
                g = int(127 + 120 * math.sin(y * 0.09 - x * 0.02))
                b = int(127 + 120 * math.cos((x + y) * 0.05)); a = 255
            elif kind == 'alpha':
                # flat translucent shapes over noise (route-shaped)
                if (x // 16 + y // 16) % 3 == 0:
                    r, g, b, a = 200, 40, 90, 128
                elif (x // 16) % 2 == 0:
                    r, g, b, a = 10, 220, 60, 64
                else:
                    r, g, b = (rnd.randrange(256) for _ in range(3)); a = 255
            else:  # photo-ish
                r = (x * 2 + rnd.randrange(24)) % 256
                g = (y * 2 + rnd.randrange(24)) % 256
                b = ((x + y) + rnd.randrange(24)) % 256; a = 255
            px += bytes((r, g, b, a))
    return bytes(px)
cases = [(k, 128, 128) for k in ('white', 'random', 'smooth', 'alpha',
                                 'photo')] + \
        [('smooth', 1, 1), ('alpha', 3, 2), ('random', 17, 5)]
for kind, w, h in cases:
    raw = synth(kind, w, h)
    for tier in ('fast', 'archive'):
        if tier == 'archive' and kind not in ('smooth', 'alpha', 'photo'):
            continue
        labels = (('merge16', dict(HP_MERGE16='1')),) if tier == 'archive' else \
            (('merge16', dict(HP_MERGE16='1')),
             ('merge16tf', dict(HP_MERGE16='1', HP_TIMEOUTFIX='1')),
             ('plain16', {}))
        for label, extra in labels:
            env = dict(HP_TIER=tier, **extra)
            p = run(NEW, ['e', str(w), str(h)], raw, env)
            ok = p.returncode == 0 and len(p.stdout) > 9
            hdr = p.stdout[3] if ok else -1
            q = run(NEW, ['d'], p.stdout, HOSTILE) if ok else None
            exact = bool(q) and q.returncode == 0 and q.stdout == raw
            check(f'{kind}{w}x{h}-{tier}-{label}', exact,
                  f'size={len(p.stdout)} hdr={hdr}')
            if hdr in (39, 40):
                r = run(REF, ['d'], p.stdout, {})
                check(f'{kind}-{tier}-{label}-hdr{hdr}-ref-reject',
                      r.returncode == 1 and not r.stdout,
                      f'rc={r.returncode}')
            elif ok:
                r = run(REF, ['d'], p.stdout, {})
                check(f'{kind}-{tier}-{label}-hdr{hdr}-ref-decode',
                      r.returncode == 0 and r.stdout == raw)
# dev items: gradient hdr39, alpha route hdr40, photo pa wins
dev = [('gradient-dev-000', 'fast'), ('gradient-dev-000', 'archive'),
       ('alpha-dev-000', 'fast'), ('photo-dev-000', 'fast')]
for name, tier in dev:
    raw = open(os.path.join(HP, 'work-heldout/corpus', name + '.rgba'),
               'rb').read()
    p = run(NEW, ['e', '256', '256'], raw,
            dict(HP_TIER=tier, HP_MERGE16='1'))
    q = run(NEW, ['d'], p.stdout, HOSTILE)
    check(f'{name}-{tier}-merge16', p.returncode == 0 and
          q.returncode == 0 and q.stdout == raw,
          f'size={len(p.stdout)} hdr={p.stdout[3] if p.stdout else -1}')
    # off-switch: merge16 with both lanes off == merge15 tournament
    # (esc fix may change bytes where the bug bit; decode must exact)
    p2 = run(NEW, ['e', '256', '256'], raw,
             dict(HP_TIER=tier, HP_MERGE16='1', HP_GRADFIX='0',
                  HP_PHOTOALPHA='0'))
    q2 = run(NEW, ['d'], p2.stdout, HOSTILE)
    check(f'{name}-{tier}-lanes-off', p2.returncode == 0 and
          q2.returncode == 0 and q2.stdout == raw,
          f'size={len(p2.stdout)} hdr={p2.stdout[3] if p2.stdout else -1}')
    # truncations of the merge16 file: no crash (rc 0/1, not signal)
    for cut in (10, len(p.stdout) // 2, len(p.stdout) - 1):
        r = run(NEW, ['d'], p.stdout[:cut], HOSTILE)
        check(f'{name}-{tier}-trunc{cut}', r.returncode in (0, 1),
              f'rc={r.returncode}')
print('FAILURES', fails)
sys.exit(1 if fails else 0)
