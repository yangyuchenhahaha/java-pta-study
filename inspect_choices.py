"""Separate diagnostic: export instance method choices, not timing data."""
import gzip
import subprocess as sp
import sys
from pathlib import Path
from run import BENCH, JDK, VM


def inspect(dest, b):
    base='cache/dacapo-2006/'+b
    cmd=[str(JDK/'java'), *VM, '-cp','cache:cache/taie.jar','Inspect',
         '-java','6','--jre-dir','cache/JREs/jre1.6','-acp',base+'.jar','-cp',base+'-deps.jar',
         '-m','Harness','-a','pta=cs:ci;reflection-log:'+base+'-refl.log',
         '--output-dir','cache/inspect/'+b]
    text=sp.check_output(cmd,timeout=180).decode()
    lines=sorted(x.split('\t',1)[1] for x in text.splitlines() if x.startswith('DECISION\t'))
    if not lines or any('null' in x.split('\t')[1:] for x in lines):
        raise ValueError('Incomplete diagnostic: '+b)
    with gzip.open(dest/(b+'.tsv.gz'),'wt') as out:
        out.write('method\tZ\tS1\tS10\tS30\n')
        out.write('\n'.join(lines)+'\n')
    print(b,len(lines),'instance methods',flush=True)


if __name__=='__main__':
    dest=Path(sys.argv[1])/'choices'
    dest.mkdir(exist_ok=True)
    sp.run([str(JDK/'javac'),'-cp','cache/taie.jar','-d','cache','Inspect.java'],check=True)
    for b in BENCH:
        inspect(dest,b)
