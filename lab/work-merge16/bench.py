#!/usr/bin/env python3
"""Merge16 bench: hash-exact RGBA8, hostile-env decode, per-child CPU
(wait4 rusage, contention-robust). Resumable jsonl.
Usage: bench.py <variants,csv> <items> <jobs> <out.jsonl>
Variants: merge16-{archive,fast} (HP_MERGE16=1),
  merge16tf-{archive,fast} (+HP_TIMEOUTFIX=1 budget/scout),
  merge15-{archive,fast} (ref binary), plain16-{archive,fast}
  (esc fix only, no lane env), gradfix-{t}, photoalpha-{t},
  timeoutfix-{t} (HP_TIMEOUTFIX=1+HP_MERGE15=1, merge16 binary).
Items: csv of held-out ids | dev18 | dev-extra | curated-archive |
  curated-fast | test-archive70 | test-fast-gpa
Test-split ids require ALLOW_TEST=1 (one deliberate test run only;
dev split is the tuning split).
Creator: Joshua Garrett Watts / Holowatts."""
import hashlib, json, os, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor, as_completed
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
NEW = os.path.join(BASE, 'hp6merge16')
REF = os.path.join(BASE, 'hp6merge15-ref')
VAR = {}
for tier in ('archive', 'fast'):
    VAR[f'merge16-{tier}'] = (NEW, dict(HP_TIER=tier, HP_MERGE16='1'))
    VAR[f'merge16tf-{tier}'] = (NEW, dict(HP_TIER=tier, HP_MERGE16='1',
                                          HP_TIMEOUTFIX='1'))
    VAR[f'merge15-{tier}'] = (REF, dict(HP_TIER=tier, HP_MERGE15='1'))
    VAR[f'plain16-{tier}'] = (NEW, dict(HP_TIER=tier))
    VAR[f'gradfix-{tier}'] = (NEW, dict(HP_TIER=tier, HP_GRADFIX='1'))
    VAR[f'photoalpha-{tier}'] = (NEW, dict(HP_TIER=tier, HP_PHOTOALPHA='1'))
    VAR[f'timeoutfix-{tier}'] = (NEW, dict(HP_TIER=tier, HP_MERGE15='1',
                                           HP_TIMEOUTFIX='1'))
DEV18 = ([f'photo-dev-{i:03d}' for i in range(4)] +
         [f'alpha-dev-{i:03d}' for i in range(4)] +
         [f'gradient-dev-{i:03d}' for i in range(2)] +
         [f'flat-art-dev-{i:03d}' for i in range(2)] +
         [f'screenshot-ui-dev-{i:03d}' for i in range(2)] +
         [f'texture-noise-dev-{i:03d}' for i in range(2)] +
         [f'palette-text-dev-{i:03d}' for i in range(2)])
DEV_EXTRA = (['photo-dev-024', 'photo-dev-048', 'alpha-dev-002',
              'alpha-dev-004'] +
             [f'gradient-dev-{i:03d}' for i in range(2, 10)])
MAN = [json.loads(l) for l in open(os.path.join(HP, 'work-heldout',
                                                'manifest.jsonl'))]
CLS = {r['id']: r['cls'] for r in MAN}
META = json.load(open(os.path.join(HP, 'work-cjxl2/corpus/meta.json')))
sys.path.insert(0, os.path.join(HP, 'work-flat2'))
import corpus as flatcorpus
CUR_ALL = list(META.keys()) + [n for n, _ in flatcorpus.ITEMS
                               if n not in META]
CUR_ARCH = open(os.path.join(
    HP, 'work-merge3/archive-items.txt')).read().strip().split(',')

def items(spec):
    if spec == 'dev18': return DEV18
    if spec == 'dev-extra': return DEV_EXTRA
    if spec == 'curated-archive': return CUR_ARCH
    if spec == 'curated-fast': return CUR_ALL
    if spec == 'test-archive70':
        return [r['id'] for r in MAN if r['split'] == 'test'
                and int(r['id'].rsplit('-', 1)[1]) < 10]
    if spec == 'test-fast-gpa':
        return [r['id'] for r in MAN if r['split'] == 'test'
                and r['cls'] in ('gradient', 'photo', 'alpha')]
    return spec.split(',')

def load(name):
    if name in CLS:
        raw = open(os.path.join(HP, 'work-heldout/corpus',
                                name + '.rgba'), 'rb').read()
        return 256, 256, raw
    if name in META:
        w, h = META[name]
        raw = open(os.path.join(HP, 'work-cjxl2/corpus',
                                name + '.rgba'), 'rb').read()
        assert len(raw) == w * h * 4, name
        return w, h, raw
    return flatcorpus.load(name)

def run_child(cmd, inp, env, timeout=3600):
    with tempfile.TemporaryFile() as fin, \
         tempfile.TemporaryFile() as fout, \
         tempfile.TemporaryFile() as ferr:
        fin.write(inp); fin.seek(0)
        pid = os.fork()
        if pid == 0:
            os.dup2(fin.fileno(), 0); os.dup2(fout.fileno(), 1)
            os.dup2(ferr.fileno(), 2)
            os.execve(cmd[0], cmd, env)
            os._exit(127)
        t = time.time()
        while True:
            wpid, status, ru = os.wait4(pid, os.WNOHANG)
            if wpid: break
            if time.time() - t > timeout:
                os.kill(pid, 9)
                wpid, status, ru = os.wait4(pid, 0)
                fout.seek(0); ferr.seek(0)
                return -9, fout.read(), ferr.read(), time.time() - t, \
                    ru.ru_utime + ru.ru_stime, ru.ru_maxrss
            time.sleep(0.2)
        fout.seek(0); ferr.seek(0)
        return os.waitstatus_to_exitcode(status), fout.read(), \
            ferr.read(), time.time() - t, ru.ru_utime + ru.ru_stime, \
            ru.ru_maxrss

def one(task):
    name, var = task
    w, h, raw = load(name)
    binpath, extra = VAR[var]
    env = {k: v for k, v in os.environ.items() if not k.startswith('HP_')}
    env.update(extra)
    for kv in os.environ.get('EXTRA_ENV', '').split(','):
        if '=' in kv:
            k, v = kv.split('=', 1); env[k] = v
    rc, out, err, wall, cpu, rss = run_child(
        [binpath, 'e', str(w), str(h)], raw, env)
    dec_ok, dec_cpu, hdr = False, 0.0, -1
    if rc == 0 and out:
        hdr = out[3] if len(out) > 3 else -1
        env2 = {k: v for k, v in os.environ.items()
                if not k.startswith('HP_')}
        env2.update(HP_MERGE16='0', HP_GRADFIX='0', HP_PHOTOALPHA='0',
                    HP_TIMEOUTFIX='1', HP_BUDGET_CPU='0.001',
                    HP_MERGE15='0', HP_TIER='edit')
        rc2, back, err2, wall2, dec_cpu, _ = run_child(
            [binpath, 'd'], out, env2)
        dec_ok = (rc2 == 0 and
                  hashlib.sha256(back).digest() ==
                  hashlib.sha256(raw).digest())
    tail = err.decode(errors='replace').strip().splitlines()
    chosen = [l for l in tail if l.startswith('chosen')]
    skips = [l for l in tail if 'budget skip' in l]
    return dict(id=name, cls=CLS.get(name, 'curated'), var=var,
                w=w, h=h, size=len(out) if rc == 0 else 0, pass_=dec_ok,
                hdr=hdr, enc_cpu=round(cpu, 3), dec_cpu=round(dec_cpu, 3),
                wall=round(wall, 1), maxrss_kb=rss,
                chosen=chosen[-1] if chosen else '', skips=skips,
                sha=hashlib.sha256(out).hexdigest()[:16])

if __name__ == '__main__':
    variants = sys.argv[1].split(',')
    sel = items(sys.argv[2])
    jobs = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    out_path = os.path.join(BASE, sys.argv[4] if len(sys.argv) > 4
                            else 'bench.jsonl')
    if any('-test-' in i for i in sel) and \
            os.environ.get('ALLOW_TEST') != '1':
        sys.exit('test-split ids: set ALLOW_TEST=1 for the one test run')
    done = set()
    if os.path.exists(out_path):
        for l in open(out_path):
            d = json.loads(l); done.add((d['id'], d['var']))
    tasks = [(i, v) for i in sel for v in variants
             if (i, v) not in done]
    print('tasks', len(tasks), 'items', len(sel), flush=True)
    with open(out_path, 'a') as f, \
            ThreadPoolExecutor(max_workers=jobs) as ex:
        for fut in as_completed([ex.submit(one, t) for t in tasks]):
            row = fut.result()
            f.write(json.dumps(row) + '\n'); f.flush()
            print(row['id'], row['var'], row['size'], row['pass_'],
                  'hdr', row['hdr'], 'cpu', row['enc_cpu'], flush=True)
    print('done')
