"""Re-run the archived controlled batch test against exact active C bytes.

The historical checker keeps the original fixture/frame hashes. Its recorded
source hashes are replaced only after raw or CRLF-normalized correspondence
is established. No failing control may be ignored.
"""
import ast, hashlib, subprocess, sys, tarfile, tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    out=Path(sys.argv[1]).resolve();out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='diff-race-') as tmp:
        tmp=Path(tmp)
        with tarfile.open(ROOT/'reproduce/historical-source.tar.gz') as t:
            # Trusted bundled archive; prevent traversal/link extraction.
            members=[m for m in t.getmembers() if m.name.startswith('tester/m4/') and (m.isdir() or m.isfile()) and '..' not in Path(m.name).parts]
            t.extractall(tmp,members=members)
        prior=tmp/'tester/m4';script=prior/'ci_race.py';text=script.read_text();hashes=ast.literal_eval(text[text.index('HASHES=')+7:text.index('\ndef sha')])
        for name,want in hashes.items():
            if name.endswith('race_control.c'):continue
            p=ROOT/'src/diff'/Path(name).name
            data=p.read_bytes();raw=hashlib.sha256(data).hexdigest();lf=hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest()
            assert want in (raw,lf),(name,want,raw,lf)
            target=prior/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data);text=text.replace(want,raw)
        script.write_text(text)
        subprocess.run([sys.executable,str(script),str(out),str(tmp/'project'),'/usr/lib/llvm-18'],check=True)
        # Executables are transient, not evidence files.
        for name in ('race_control','tsan_omp'):(out/name).unlink(missing_ok=True)

if __name__=='__main__':main()
