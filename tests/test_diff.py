"""Fresh Git oracle, explicit task diagnostics and ordered batch frames."""
import os, random, re, subprocess, sys, tempfile
from pathlib import Path
from tests.baseline import FIXTURES, run_oracle


def run(cmd):
    r=subprocess.run(list(map(str,cmd)),capture_output=True,env=dict(os.environ,OMP_DYNAMIC='FALSE',OMP_THREAD_LIMIT='8',OMP_WAIT_POLICY='PASSIVE'))
    assert not any(x in r.stderr for x in (b'AddressSanitizer',b'LeakSanitizer',b'UndefinedBehaviorSanitizer',b'runtime error:')),r.stderr
    return r


def task_pair(root,k=0):
    a=[f'int balanced_{k}_{i}(void) {{ return {i}; }}' for i in range(1400)]
    b=a.copy()
    for i in (*range(5,600,50),*range(805,1400,50)):
        b[i]=f'int balanced_{k}_{i}(void) {{ return {i+100}; }}'
    p,q=root/f'old{k}',root/f'new{k}'
    for path,lines in [(p,a),(q,b)]:path.write_bytes(('\n'.join(lines)+'\n').encode())
    return p,q


def frames(results):
    return b'M4B1\n'+b''.join(f'{i} {rc} {len(h)}\n'.encode()+h for i,(h,rc) in enumerate(results))


def main():
    bin=Path(sys.argv[1]).resolve()
    focused="--sanitizer" in sys.argv[2:]
    pairs=[(p/'old.txt',p/'new.txt') for p in sorted(FIXTURES.iterdir()) if p.is_dir()]
    if focused:
        pairs=[p for p in pairs if p[0].parent.name in {"empty_both","crlf","no_final_newline","newline_change","reorder","many_repeats","sparse_256","bulk_256","tie_ambiguity"}]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp); tasks=[task_pair(root,k) for k in range(3 if focused else 10)]; pairs+=tasks
        expected=[run_oracle(*p) for p in pairs];checks=0;positive=0
        for i,(p,(h,rc)) in enumerate(zip(pairs,expected)):
            for exe,args in [('histdiff_serial',[]),('histdiff',[])]+[('histdiff',['--threads',n,'--cutoff',64,'--diagnostics']) for n in (1,2,4,8)]:
                r=run([bin/exe,*args,*p]);assert (r.stdout,r.returncode)==(h,rc),(p,args,r.stderr)
                if args:
                    assert f'actual={args[1]} '.encode() in r.stderr,r.stderr
                    if i>=len(pairs)-len(tasks):
                        m=re.search(rb'tasks=(\d+)',r.stderr);assert m and int(m[1])>0,r.stderr;positive+=1
                checks+=1
        print(f"PASS fresh Git {checks} comparisons; {positive} task-positive runs",flush=True)
        missing=root/'missing';bad=root/'binary';bad.write_bytes(b'a\x00b');pairs += [(missing,tasks[0][1]),(tasks[0][0],missing),(bad,tasks[0][1])];expected += [(b'',2)]*3
        manifest=root/'pairs.tsv';manifest.write_text(''.join(f'{p}\t{q}\n' for p,q in pairs));want=frames(expected)
        batch=0
        for exe,mode,n in [('histbatch_serial','serial',1),('histbatch','serial',1)]+[('histbatch',mode,n) for mode in ('intra','static','dynamic') for n in (1,2,4,8)]:
            for rep in range(1 if focused else 3):
                r=run([bin/exe,mode,n,64,manifest,'--diagnostics']);assert r.returncode==2 and r.stdout==want,(mode,n,r.stderr,r.stdout[:100]);batch+=1
        print(f'PASS {batch} batch invocations / {batch*len(pairs)} pair frames',flush=True)

if __name__=='__main__':main()
