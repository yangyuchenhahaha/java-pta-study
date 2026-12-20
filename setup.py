"""Fetch pinned inputs and build the measurement driver (Python standard library)."""
import hashlib
import os
import subprocess as sp
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BENCH = 'antlr bloat chart fop luindex lusearch pmd xalan'.split()
REV = '4707f82f173659d3fd47d1e0d981a7255c5659db'
BASE = 'https://raw.githubusercontent.com/pascal-lab/java-benchmarks/' + REV + '/'
TAIE = 'https://github.com/pascal-lab/Tai-e/releases/download/v0.5.4/tai-e-all-0.5.4.jar'
JDK = Path(os.environ.get('JAVA_HOME', '/usr')) / 'bin'


def fetch(path):
    target = ROOT / 'cache' / path
    target.parent.mkdir(parents=True, exist_ok=True)
    url = TAIE if path == 'taie.jar' else BASE + path
    if not target.exists():
        tmp = target.with_suffix('.part')
        sp.run(['curl', '-fsSL', '--retry', '3', url, '-o', str(tmp)], check=True)
        tmp.replace(target)
    sha = hashlib.sha256(target.read_bytes()).hexdigest()
    if sha + '  ' + path not in (ROOT / 'inputs.sha256').read_text().splitlines():
        raise ValueError('Checksum mismatch: ' + path)


def prepare(benchmarks):
    paths = ['taie.jar'] + ['JREs/jre1.6/' + n + '.jar' for n in ['rt','charsets','jce','jsse']]
    paths += ['dacapo-2006/' + b + ext for b in benchmarks for ext in ('.jar','-deps.jar','-refl.log')]
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(fetch, paths))


def build():
    sp.run([str(JDK / 'javac'), '-cp', 'cache/taie.jar', '-d', 'cache', 'Measure.java'], check=True)
    sp.run([str(JDK / 'javac'), '--release', '8', '-g', '-d', 'cache/micro', 'Cases.java'], check=True)


if __name__ == '__main__':
    os.chdir(ROOT)
    prepare(BENCH)
