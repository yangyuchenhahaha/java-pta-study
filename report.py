"""Validate measured runs, match methods, and rebuild the paper's CSV and vector plots."""
import csv
import gzip
import json
import sys
from pathlib import Path
from statistics import median
from run import BENCH, ABLATIONS

CASES = 'box generic direct dispatch single recursion factory nested shared wrapped'.split()
ORDER = 'CI C1 O1 T2 O2 Z S1 S10 S30'.split()


def save(path, rows):
    with path.open('w', newline='') as out:
        writer = csv.DictWriter(out, list(dict.fromkeys(k for row in rows for k in row)), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def record(root, b, k, i):
    name = root/'raw'/f'{b}-{k}-{i}.json'
    r = json.loads(name.read_text())
    if (r['benchmark'], r['policy'], r['rep']) != (b,k,i):
        raise ValueError(name)
    return r


def micro(root):
    output = []
    for k in ORDER + list(ABLATIONS):
        row = record(root, 'micro', k, 1)
        for case in CASES:
            values = [row['probes'][case+str(i)].split('+') for i in range(2)]
            if not all(expected in v for expected,v in zip(['Cases$A','Cases$B'],values)):
                raise ValueError(f'Missing expected target: {case} {k}')
            output.append(dict(policy=k,case=case,extra=sum(map(len,values))-2))
    save(root/'micro.csv',output)
    print('Extra targets per policy:', {k:sum(r['extra'] for r in output if r['policy']==k) for k in ORDER+list(ABLATIONS)})


def methods(root, r):
    fn = root/'raw'/"{benchmark}-{policy}-{rep}.gz".format(**r)
    with gzip.open(fn,'rt') as f:
        lines = [s.rstrip().split('\t') for s in f]
    result = {name:tuple(map(int,nums)) for name,*nums in lines}
    if len(result) != r['app'] or not result or any(len(v)!=5 for v in result.values()):
        raise ValueError(fn)
    return result


def summarize(root,b):
    groups = {k:[record(root,b,k,i) for i in range(1,6)] for k in ORDER}
    data = {(k,r['rep']):methods(root,r) for k,runs in groups.items() for r in runs if r['status']=='ok'}
    common = set.intersection(*(set(d) for d in data.values()))
    if not common:
        raise ValueError('No shared methods: '+b)
    rows = {}
    for k,runs in groups.items():
        ok = [r for r in runs if r['status']=='ok']
        # GNU timeout exits with 137 if its three-second kill grace expires.
        s = dict(benchmark=b,policy=k,n=len(ok),common=len(common),
                 timeouts=sum(r['status']=='timeout' for r in runs),
                 killed=sum(r['exit']==137 and r['seconds']>=83 for r in runs),
                 oom=sum(r['status']=='oom' for r in runs))
        rows[k] = s
        if not ok:
            continue
        seconds = sorted(r['seconds'] for r in ok)
        s.update(time=median(seconds),rss=round(median(r['rss_kib'] for r in ok)/1024),
                 app=median(r['app'] for r in ok),contexts=median(r['contexts'] for r in ok),
                 solver=median(r['solver_s'][-1] for r in ok),
                 pre=median(sum(r['solver_s'][:-1]) for r in ok))
        if len(ok)==5:
            s.update(q1=seconds[1],q3=seconds[3])
        totals = [tuple(map(sum,zip(*(data[k,r['rep']][m] for m in common)))) for r in ok]
        s.update(zip(['vars','pts','poly','fail','empty'],map(median,zip(*totals))))
        s.update(apts=round(s['pts']/s['vars'],4),variants=len(set(totals)))
    if len({s['vars'] for s in rows.values() if s['n']}) != 1:
        raise ValueError('Different variable counts: '+b)
    ci, ref = rows['CI'],rows['O2']
    for s in rows.values():
        if min(s['n'],ref['n'],ci['n']) == 5:
            s.update(speed=round(ref['time']/s['time'],4),saving=round(100*(1-s['rss']/ref['rss']),2))
            for field in ('pts','poly','fail'):
                diff = ci[field]-ref[field]
                if diff:
                    s['R_'+field] = round(100*(ci[field]-s[field])/diff,2)
    return rows


def svg(path,w,h,parts):
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">\n'
                    '<g font-family="TeX Gyre Termes, Liberation Serif, serif" font-size="17" fill="#192d43">\n'
                    +'\n'.join(parts)+'</g></svg>\n')


def label(x,y,s,attr=''):
    return f'<text x="{x}" y="{y}" text-anchor="middle" {attr}>{s}</text>'


def draw(root,d):
    parts = [label(123+77*j,19,k,'font-weight="bold"') for j,k in enumerate(ORDER)]
    for i,b in enumerate(BENCH):
        y=26+31*i
        parts.append(label(40,y+20,b))
        for j,k in enumerate(ORDER):
            x=86+77*j
            s=d[b][k]
            if s['n']<5:
                bg,fg,t='#f9e7da','#873710',str(s['n'])+'/5'
            else:
                idx=min(4,int(s['time']//16))
                bg=['#eef6fa','#c6e1ed','#8ebfcf','#39748d','#1d485f'][idx]
                fg='#ffffff' if idx>=3 else '#142b43'
                t=f"{s['time']:.1f}"
            parts += [f'<rect x="{x}" y="{y}" width="74" height="28" fill="{bg}"/>',
                      label(x+37,y+20,t,f'fill="{fg}"')]
    svg(root/'time.svg',780,275,parts)
    # Compare only policies with all five trials in each of the three arms.
    parts=[]
    eligible=[b for b in BENCH if all(d[b][k]['n']==5 for k in ['CI','O2','Z','S30'])]
    if not eligible:
        print('No benchmarks with five successful runs in all four arms.')
        return
    for i,b in enumerate(eligible):
        y=32+116*i
        parts.append(label(56,y+31,b,'font-weight="bold"'))
        for j,k in enumerate(['O2','Z','S30']):
            s=d[b][k]
            y0=y+30*j
            parts.append(label(126,y0+5,k))
            for x,field,base in [(164,'time',80),(486,'rss',5500)]:
                v=s[field];width=215*v/base
                color=['#284968','#14796c','#b45727'][j]
                parts.append(f'<rect x="{x}" y="{y0-9}" width="{width}" height="17" fill="{color}"/>')
                parts.append(label(x+width+30,y0+5,f'{v:.1f}' if field=='time' else str(v)))
                if field=='time':
                    a=x+215*s['q1']/base; z=x+215*s['q3']/base
                    parts.append(f'<path d="M{a} {y0} H{z} M{a} {y0-6} v12 M{z} {y0-6} v12" stroke="#0e1724" stroke-width="2.5"/>')
    parts += [label(270,14,'Time (s)'),label(588,14,'Peak RSS (MiB)')]
    svg(root/'paired.svg',780,116*len(eligible)+5,parts)
    # Show the same paired observations under three different client objectives.
    fields = [('R_pts','APTS'), ('R_poly','Poly'), ('R_fail','Cast')]
    marks = [label(727,18,'Speedup')]
    for j,(_,title) in enumerate(fields):
        x=144+j*179
        marks.append(label(x+68,18,title+' (%)','font-weight="bold"'))
    for i,b in enumerate(eligible):
        y=44+62*i
        marks.append(label(43,y+17,b,'font-weight="bold"'))
        for offset,k,color in [(0,'Z','#14796c'), (24,'S30','#a84b21')]:
            cy=y+offset
            s=d[b][k]
            marks.append(label(108,cy+5,k,f'fill="{color}"'))
            marks.append(label(727,cy+5,f"{s['speed']:.2f}"))
            for j,(key,_) in enumerate(fields):
                x=144+j*179
                v=s.get(key)
                if v is None:
                    marks.append(label(x+66,cy+5,'N/A'))
                    continue
                marks.append(f'<path d="M{x} {cy}h100" stroke="#d5e2e8" stroke-width="4"/>')
                marks.append(f'<path d="M{x+95} {cy-7}v14" stroke="#536370"/>')
                if 0<=v<=100:
                    marks.append(f'<circle cx="{x+v}" cy="{cy}" r="5" fill="{color}"/>')
                marks.append(label(x+132,cy+5,f'{v:.1f}'))
    svg(root/'retention.svg',780,31+62*len(eligible),marks)


def choices(root):
    rows = []
    for b in BENCH:
        with gzip.open(root/'choices'/(b+'.tsv.gz'),'rt') as f:
            methods = list(csv.DictReader(f,delimiter='\t'))
        for k in ['Z','S1','S10','S30']:
            row = dict(benchmark=b,policy=k,instance=len(methods))
            for kind in ['ci','1-type','2-type','2-obj']:
                row[kind] = sum(m[k]==kind for m in methods)
            if sum(row[kind] for kind in ['ci','1-type','2-type','2-obj']) != len(methods):
                raise ValueError(b)
            rows.append(row)
    save(root/'choices.csv',rows)
    parts=[]
    colors=['#d9e0e5','#b4562c','#4e91a4','#254968']
    labels=['ci','1-type','2-type','2-obj']
    for j,name in enumerate(labels):
        parts += [f'<rect x="{95+166*j}" y="5" width="28" height="14" fill="{colors[j]}"/>',
                  label(165+166*j,18,name)]
    for i,b in enumerate(BENCH):
        x=4+(i%4)*194
        y=40+(i//4)*146
        parts.append(label(x+95,y+3,b,'font-weight="bold"'))
        for j,r in enumerate(row for row in rows if row['benchmark']==b):
            yy=y+13+j*26
            parts.append(label(x+20,yy+14,r['policy']))
            start=x+41
            for kind,color in zip(labels,colors):
                width=139*r[kind]/r['instance']
                parts.append(f'<rect x="{start}" y="{yy}" width="{width}" height="17" fill="{color}"/>')
                start+=width
    svg(root/'choices.svg',780,310,parts)


def report(root):
    micro(root)
    if not list((root/'raw').glob('antlr-*.json')):
        return
    d = {b:summarize(root,b) for b in BENCH}
    rows = [s for group in d.values() for s in group.values()]
    save(root/'summary.csv',rows)
    choices(root)
    draw(root,d)
    print('Completed trials:',sum(r['n'] for r in rows),'/ 360')
    print('Groups with variable client totals:',sum(r.get('variants',0)>1 for r in rows))


if __name__ == '__main__':
    report(Path(sys.argv[1]))
