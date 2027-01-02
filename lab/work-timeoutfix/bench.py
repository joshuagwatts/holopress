#!/usr/bin/env python3
"""Dev-split bench (tuning) + isolated test hash repro.
Usage: bench.py <variants,csv> <jobs> <out.jsonl> [items,csv]
Variants: merge15-archive merge15-fast timeoutfix-archive
timeoutfix-fast plainfix-archive plainfix-fast (esc fix only,
HP_TIMEOUTFIX unset). Hash-exact RGBA8, hostile decode env.
Per-child CPU via wait4 rusage. Resumable."""
import hashlib, json, os, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor, as_completed
BASE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.path.join(BASE, '..', 'work-heldout', 'corpus')
REF = os.path.join(BASE, '..', 'work-merge15', 'hp6merge15')
NEW = os.path.join(BASE, 'hp6timeoutfix')
VAR = {
 'merge15-archive': (REF, dict(HP_TIER='archive', HP_MERGE15='1')),
 'merge15-fast': (REF, dict(HP_TIER='fast', HP_MERGE15='1')),
 'timeoutfix-archive': (NEW, dict(HP_TIER='archive', HP_MERGE15='1', HP_TIMEOUTFIX='1')),
 'timeoutfix-fast': (NEW, dict(HP_TIER='fast', HP_MERGE15='1', HP_TIMEOUTFIX='1')),
 'plainfix-archive': (NEW, dict(HP_TIER='archive', HP_MERGE15='1')),
 'plainfix-fast': (NEW, dict(HP_TIER='fast', HP_MERGE15='1')),
}
DEV = ([f'photo-dev-{i:03d}' for i in range(4)] +
       [f'alpha-dev-{i:03d}' for i in range(4)] +
       [f'gradient-dev-{i:03d}' for i in range(2)] +
       [f'flat-art-dev-{i:03d}' for i in range(2)] +
       [f'screenshot-ui-dev-{i:03d}' for i in range(2)] +
       [f'texture-noise-dev-{i:03d}' for i in range(2)] +
       [f'palette-text-dev-{i:03d}' for i in range(2)])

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
        t = time.time()
        while True:
            wpid, status, ru = os.wait4(pid, os.WNOHANG)
            if wpid:
                break
            if time.time() - t > timeout:
                os.kill(pid, 9)
                wpid, status, ru = os.wait4(pid, 0)
                fout.seek(0); ferr.seek(0)
                return -9, fout.read(), ferr.read(), time.time() - t, \
                    ru.ru_utime + ru.ru_stime
            time.sleep(0.2)
        fout.seek(0); ferr.seek(0)
        rc = os.waitstatus_to_exitcode(status)
        return rc, fout.read(), ferr.read(), time.time() - t, \
            ru.ru_utime + ru.ru_stime

def one(task):
    name, var = task
    raw = open(os.path.join(CORPUS, name + '.rgba'), 'rb').read()
    binpath, extra = VAR[var]
    env = {k: v for k, v in os.environ.items() if not k.startswith('HP_')}
    env.update(extra)
    for kv in os.environ.get('EXTRA_ENV', '').split(','):
        if '=' in kv:
            k, v = kv.split('=', 1); env[k] = v
    rc, out, err, wall, cpu = run_child([binpath, 'e', '256', '256'],
                                        raw, env)
    dec_ok, dec_cpu, hdr = False, 0.0, ''
    if rc == 0 and out:
        hdr = out[3] if len(out) > 3 else -1
        env2 = {k: v for k, v in os.environ.items()
                if not k.startswith('HP_')}
        # hostile: timeoutfix/budget env must not affect decode
        env2.update(HP_TIMEOUTFIX='1', HP_BUDGET_CPU='0.001',
                    HP_MERGE15='0')
        rc2, back, err2, wall2, dec_cpu = run_child([binpath, 'd'],
                                                    out, env2)
        dec_ok = (rc2 == 0 and back == raw)
    tail = err.decode(errors='replace').strip().splitlines()
    chosen = [l for l in tail if l.startswith('chosen')]
    skips = [l for l in tail if 'budget skip' in l]
    return dict(id=name, var=var, size=len(out) if rc == 0 else 0,
                pass_=dec_ok, hdr=hdr, enc_cpu=round(cpu, 3),
                dec_cpu=round(dec_cpu, 3), wall=round(wall, 1),
                chosen=chosen[-1] if chosen else '',
                skips=skips, sha=hashlib.sha256(out).hexdigest()[:16])

if __name__ == '__main__':
    variants = sys.argv[1].split(',')
    jobs = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    out_path = os.path.join(BASE, sys.argv[3] if len(sys.argv) > 3
                            else 'bench.jsonl')
    items = sys.argv[4].split(',') if len(sys.argv) > 4 else DEV
    done = set()
    if os.path.exists(out_path):
        for l in open(out_path):
            d = json.loads(l); done.add((d['id'], d['var']))
    tasks = [(i, v) for i in items for v in variants
             if (i, v) not in done]
    print('tasks', len(tasks), flush=True)
    with open(out_path, 'a') as f, \
            ThreadPoolExecutor(max_workers=jobs) as ex:
        for fut in as_completed([ex.submit(one, t) for t in tasks]):
            row = fut.result()
            f.write(json.dumps(row) + '\n'); f.flush()
            print(row, flush=True)
    print('done')
