"""Small same-host rebenchmark: matched outputs, 3 warmups / 15 measured trials.

Not the historical paper campaign. --reference points to an extracted, built
historical-source/official directory. All workload generation and oracles are
outside measured CLI wall time.
"""
import argparse, csv, hashlib, json, os, platform, random, shutil, statistics, subprocess, tempfile, time
from pathlib import Path
from tests.test_diff import frames, task_pair
from tests.baseline import FIXTURES, run_oracle
from tests.test_sync import snapshot, expected_state, expected_plan, ids

ROOT=Path(__file__).resolve().parents[1]


def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    try:return Path(p).read_text()
    except OSError:return None


def run(cmd):
    return subprocess.run(list(map(str,cmd)),capture_output=True,text=True).stdout


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('output',type=Path);ap.add_argument('--reference',type=Path);a=ap.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    modes={'current':(ROOT/'bin',ROOT/'bin')}
    if a.reference:
        ref=a.reference.resolve();modes['rebuilt-reference']=(ref/'bin',ref/'directory_sync')
    rng=random.Random(69420261207); rows=[]; workloads={}; configs=[]; paths=set()
    with tempfile.TemporaryDirectory(prefix='submission-benchmark-') as tmp:
        base=Path(tmp)
        def add(name,tag,exe,args,threads,schedule,setup,verify):
            configs.append((name,tag,exe,args,threads,schedule,setup,verify));paths.add(exe)
        def no_setup():pass
        def diff_check(expected):
            def check(r):assert (r.stdout,r.returncode)==expected,(r.returncode,r.stderr[:300])
            return check
        # Single-file wall time (not historical M3 core timer).
        for name,pair in [('sparse-256',(FIXTURES/'sparse_256/old.txt',FIXTURES/'sparse_256/new.txt')),('task-positive',task_pair(base))]:
            oracle=run_oracle(*pair);workloads[name]={'kind':'diff','hashes':[digest(p) for p in pair]}
            for label,(d,_) in modes.items():
                add(name,label+'/serial',d/'histdiff_serial',pair,1,'static',no_setup,diff_check(oracle))
                add(name,label+'/intra-4',d/'histdiff',['--threads','4','--cutoff','64',*pair],4,'static',no_setup,diff_check(oracle))
        # Independent pairs, including task-positive inputs; exact ordered frames.
        pairs=[task_pair(base,k) for k in range(1,5)]+[(FIXTURES/'bulk_256/old.txt',FIXTURES/'bulk_256/new.txt')]*12
        manifest=base/'pairs.tsv';manifest.write_text(''.join(f'{p}\t{q}\n' for p,q in pairs))
        oracles=[run_oracle(*p) for p in pairs];expected=(frames(oracles),max(rc for h,rc in oracles));workloads['batch-16']={'kind':'batch','pair_hashes':[[digest(p),digest(q)] for p,q in pairs]}
        for label,(d,_) in modes.items():
            for mode,n in [('serial',1),('intra',4),('static',4),('dynamic',4)]:
                add('batch-16',label+'/'+mode,d/('histbatch_serial' if mode=='serial' else 'histbatch'),[mode,n,64,manifest],n,'static',no_setup,diff_check(expected))
        # Synchronization uses an independent oracle and reconstructs the destination/manifest each trial.
        for name,count,changed in [('sync-tiny-unchanged',16,0),('sync-many-changed',64,64),('sync-skew-half',128,64)]:
            root=base/name;root.mkdir();s,d,template,m=(root/x for x in ('s','d','template','state'))
            for p in (s,d,template):p.mkdir()
            changed_indices=set(rng.sample(range(count),changed))
            for i in range(count):
                data=rng.randbytes(65536 if name=='sync-skew-half' and i%16==0 else 1024);p=f'f{i:04d}'
                (template/p).write_bytes(data);(s/p).write_bytes(bytes([data[0]^1])+data[1:] if i in changed_indices else data)
            before,after=snapshot(template),snapshot(s);prior=expected_state(s,d,before);final=expected_state(s,d,after);plan=expected_plan(after,before,ids(before))
            workloads[name]={'kind':'sync','files':count,'changed':changed,'source':[(p.hex(),n,h) for p,(n,h) in sorted(ids(after).items())],'destination':[(p.hex(),n,h) for p,(n,h) in sorted(ids(before).items())]}
            def setup(d=d,template=template,m=m,prior=prior):
                shutil.rmtree(d);shutil.copytree(template,d);m.write_bytes(prior)
            def verify(r,s=s,d=d,m=m,after=after,final=final,plan=plan):
                assert r.returncode==0 and r.stdout==plan,(r.returncode,r.stderr[:300]);assert snapshot(s)==after and snapshot(d)==after and m.read_bytes()==final
            for label,(_,sync) in modes.items():
                for mode,n,sched in [('serial',1,'static'),('omp-static',4,'static'),('omp-dynamic',4,'dynamic,1')]:
                    add(name,label+'/'+mode,sync/('parsync' if mode=='serial' else 'parsync-omp'),[s,d,'--manifest',m,'--apply'],n,sched,setup,verify)
                if label=='current':
                    for mode in ('content','copy','verify','candidate'):
                        if (sync/f'parsync-{mode}').is_file():add(name,label+'/'+mode,sync/f'parsync-{mode}',[s,d,'--manifest',m,'--apply'],4,'dynamic,1',setup,verify)
        meta={'campaign':'new submission rebenchmark, not historical paper timings','seed':69420261207,'warmups':3,'measured':15,'platform':platform.platform(),'affinity':sorted(os.sched_getaffinity(0)),'cpu_max':read('/sys/fs/cgroup/cpu.max'),'memory_max':read('/sys/fs/cgroup/memory.max'),'cpu':run(['lscpu']),'compiler':run(['cc','--version']),'git':run(['git','--version']),'openssl':run(['openssl','version']),'storage':run(['df','-T',tmp]),'timing':'CLI wall includes startup/I/O; warm-biased; no core-time claim','binaries':{str(p):digest(p) for p in sorted(paths)},'sources':{str(p.relative_to(ROOT)):digest(p) for p in sorted((ROOT/'src').rglob('*')) if p.is_file()},'omp_env':{'OMP_DYNAMIC':'FALSE','OMP_THREAD_LIMIT':'8','OMP_MAX_ACTIVE_LEVELS':'1','OMP_PROC_BIND':'FALSE','OMP_WAIT_POLICY':'PASSIVE'},'workloads':workloads}
        (out/'environment.json').write_text(json.dumps(meta,indent=2)+'\n')
        with (out/'samples.csv').open('w',newline='') as f:
            writer=csv.writer(f);writer.writerow(['kind','rep','workload','configuration','threads','schedule','wall_ms','returncode','output_sha256']);
            for kind,count in [('warmup',3),('measured',15)]:
                jobs=[(i,*config) for config in configs for i in range(count)];rng.shuffle(jobs)
                for i,name,tag,exe,args,n,sched,setup,verify in jobs:
                    setup();env=dict(os.environ,OMP_NUM_THREADS=str(n),OMP_SCHEDULE=sched,**meta['omp_env']);start=time.perf_counter_ns();r=subprocess.run([str(exe),*map(str,args)],capture_output=True,env=env);ms=(time.perf_counter_ns()-start)/1e6;verify(r)
                    writer.writerow([kind,i,name,tag,n,sched,ms,r.returncode,hashlib.sha256(r.stdout).hexdigest()]);f.flush();rows.append((kind,name,tag,ms))
    with (out/'summary.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['workload','configuration','median_ms','iqr_ms','measured','speedup_vs_own_serial'])
        medians={};groups={}
        for name,tag,*_ in configs:
            v=[ms for kind,ww,tt,ms in rows if kind=='measured' and (ww,tt)==(name,tag)];q=statistics.quantiles(v,n=4,method='inclusive');medians[name,tag]=statistics.median(v);groups[name,tag]=(q[2]-q[0],len(v))
        for (name,tag),median in medians.items():
            w.writerow([name,tag,median,*groups[name,tag],medians[name,tag.split('/')[0]+'/serial']/median])
    print(f'PASS {len(configs)} configurations, {sum(k=="warmup" for k,*_ in rows)} warmups, {sum(k=="measured" for k,*_ in rows)} measured, all exact oracle checks')

if __name__=='__main__':main()
