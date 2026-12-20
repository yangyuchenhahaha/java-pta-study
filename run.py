import argparse
import concurrent.futures as cf
import json
import os
import platform
import random
import re
import subprocess as sp
import time
from pathlib import Path
from setup import ROOT, BENCH, JDK, build, prepare

POLICIES = {
    'CI':'cs:ci', 'C1':'cs:1-call', 'O1':'cs:1-obj', 'T2':'cs:2-type',
    'O2':'cs:2-obj-1h', 'Z':'cs:2-obj-1h;advanced:zipper',
    'S30':'advanced:scaler', 'S1':'advanced:scaler=1000000',
    'S10':'advanced:scaler=10000000'
}
ABLATIONS = {'O2H0':'cs:2-obj-0h', 'O1H1':'cs:1-obj-1h',
             'C1H1':'cs:1-call-1h', 'C2H0':'cs:2-call-0h'}
SEED = 417
VM = ['-Xmx4g', '-XX:ActiveProcessorCount=3']
LIMIT = 80


def run(task):
    b, policy, rep, dest = task
    key = f'{b}-{policy}-{rep}'
    folder = Path('cache/logs') / dest.name / key
    folder.mkdir(parents=True, exist_ok=True)
    opts = (ABLATIONS if policy in ABLATIONS else POLICIES)[policy]
    if b == 'micro':
        args = ['-acp','cache/micro','-m','Cases']
        opts += ';implicit-entries:false'
    else:
        base = 'cache/dacapo-2006/' + b
        args = ['-acp',base+'.jar','-cp',base+'-deps.jar','-m','Harness']
        opts += ';reflection-log:' + base + '-refl.log'
    cmd = ['/usr/bin/time','-f','%M','-o',str(folder/'rss'), 'timeout','-k','3s',str(LIMIT),
           str(JDK/'java'), *VM, '-cp','cache:cache/taie.jar','Measure',str(dest/(key+'.gz')),
           '-java','6','--jre-dir','cache/JREs/jre1.6', *args, '-a','pta='+opts,'--output-dir',str(folder)]
    start = time.monotonic()
    p = sp.run(cmd, stdout=sp.PIPE, stderr=sp.STDOUT)
    seconds = round(time.monotonic()-start, 3)
    text = p.stdout.decode(errors='replace')
    (folder/'console').write_text(text)
    rss = int((folder/'rss').read_text().splitlines()[-1])
    metrics = re.search(r'^METRICS (\d+) (\d+) (\d+)$', text, re.M)
    row = dict(benchmark=b,policy=policy,rep=rep,seconds=seconds,rss_kib=rss,exit=p.returncode)
    if p.returncode == 0 and metrics:
        app, reach, contexts = map(int, metrics.groups())
        row.update(status='ok',app=app,reach=reach,contexts=contexts,
                   solver_s=[float(x) for x in re.findall(r'\[Pointer analysis\] elapsed time: ([\d.]+)s',text)])
        if b == 'micro':
            row['probes'] = dict(re.findall(r'^PROBE (\w+)=(.*)$', text, re.M))
    else:
        row['status'] = ('timeout' if p.returncode == 124 else
                         'oom' if 'OutOfMemoryError' in text else 'failed')
        row['error'] = [s for s in text.splitlines() if 'Exception' in s or 'Error' in s][-3:]
    (dest/(key+'.json')).write_text(json.dumps(row,sort_keys=True)+'\n')
    print(key, row['status'], seconds, row.get('error',''), flush=True)


def main():
    os.chdir(ROOT)
    parser = argparse.ArgumentParser()
    parser.add_argument('--jobs',type=int,default=1)
    parser.add_argument('--full',action='store_true')
    parser.add_argument('--out',type=Path,default=Path('local-results'))
    args = parser.parse_args()
    prepare(BENCH if args.full else [])
    build()
    sp.run([str(JDK/'java'),'-cp','cache/micro','Cases'],check=True)
    d = args.out / 'raw'
    d.mkdir(parents=True,exist_ok=False)
    env = dict(cpu=next(s.split(':')[1].strip() for s in Path('/proc/cpuinfo').read_text().splitlines()
                        if s.startswith('model name')),os=platform.release(),seed=SEED,jobs=args.jobs,
               java=sp.check_output([str(JDK/'java'),'-version'],stderr=sp.STDOUT).decode(),
               vm=VM,limit=LIMIT,options=POLICIES)
    (args.out/'environment.json').write_text(json.dumps(env,indent=2)+'\n')
    rng = random.Random(SEED)
    tasks = [('micro',k,1,d) for k in POLICIES]
    if args.full:
        for rep in range(6):
            block = [(b,k,rep,d) for b in BENCH for k in POLICIES]
            rng.shuffle(block)
            tasks.extend(block)
    with cf.ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(run,tasks))
    ablate(d)


def ablate(dest):
    for k in ABLATIONS:
        run(('micro', k, 1, dest))


if __name__ == '__main__':
    main()
