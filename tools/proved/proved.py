#!/usr/bin/env python3
import subprocess, sys, time, resource, os, json, shutil, pathlib
ROOT=pathlib.Path.home()/"workspace/rattle-os/os"
SRC=pathlib.Path.home()/"workspace/rattle-os/research/rattle-src"
RATTLE=str(pathlib.Path.home()/"workspace/rattle-os/toolchain/extracted/rattle-3237c1496-x86_64-linux/rattle")
OUT=ROOT/"build/proved"; LIB=ROOT/"build/lib"
ENV=dict(os.environ, GLIBC_TUNABLES="glibc.malloc.top_pad=67108864:glibc.malloc.hugetlb=1:glibc.malloc.tcache_count=1000")
LOGIC41=json.loads((OUT/"logic_args41.json").read_text())
LOGIC42=json.loads((OUT/"logic_args.json").read_text())
def run(name,cmd):
    log=OUT/f"{name}.log"; print(f"== {name}: {' '.join(cmd[:8])} ...",flush=True)
    t=time.time()
    with open(log,"wb") as f: p=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,env=ENV)
    ru=resource.getrusage(resource.RUSAGE_CHILDREN)
    print(f"   exit={p.returncode} elapsed={time.time()-t:.1f}s peak_rss_children={ru.ru_maxrss/1024:.0f}MiB log={log}",flush=True)
    if p.returncode: print(log.read_text(errors='replace')[-3000:])
    return p.returncode
DEPS={"core":[],"os":["core"],"access":["core","os"],"heap":["core","access","os"],"global":["core"],"alloc":["core","global"]}
BELOW={"core":[],"os":["core"],"access":["core","os"],"heap":["core","os","access"],"global":["core"],"alloc":["core","global"]}
DEPTH={"core":2,"os":1,"access":0,"heap":4,"global":None,"alloc":6}
UNPROVED={"core":["any-outline-unproved","mem-unproved","object-unproved","slice-disjoint-unproved"],
 "alloc":["alloc-unproved","object-unproved","vec-unproved"]}
CONST_EVAL={"heap","alloc"}
def antt_files(crate,folder,option,only_impls=False):
    base=SRC/"rattle/library"/crate; out=[]
    if folder=="specs":
        files=sorted((base/"specs").rglob("*.antt")) if (base/"specs").exists() else []
        files+=sorted((base/"lemmas").rglob("*.antt")) if (base/"lemmas").exists() else []
        for f in files:
            rel=str(f.relative_to(base))
            name=("Lemmas/"+rel[7:]) if rel.startswith("lemmas/") else rel[6:]
            out+=[option,f"{name}={f}"]
        impls=sorted((base/"proofs").rglob("*.antt")) if (base/"proofs").exists() else []
        for f in impls:
            rel=str(f.relative_to(base))
            if rel=="proofs/Impls.antt" or rel.startswith("proofs/Impls/"):
                out+=[option,f"../{rel}={f}"]
    else:
        files=sorted((base/"proofs").rglob("*.antt")) if (base/"proofs").exists() else []
        for f in files:
            out+=[option,f"{f.relative_to(base/'proofs')}={f}"]
    return out
def lib_step(crate,step,threads):
    outdir=OUT/"lib"; outdir.mkdir(exist_ok=True)
    output=outdir/f"{crate}.{step}"
    cache=pathlib.Path(str(output)+".cache")
    if cache.exists() and not os.environ.get("KEEP_CACHE"): shutil.rmtree(cache)
    library=BELOW[crate]+[crate]
    cmd=[RATTLE,step,"--crate-name",crate]
    cmd+=["--library-crates",",".join(library if step=="contracts" else [crate])]
    cmd+=["--output",str(output),"--threads",str(threads),
          "--logic-hashes",str(OUT/"checked_logic.hashes")]+LOGIC41
    cmd+=["--checked-logic",str(OUT/"checked_logic")]
    if DEPTH[crate] is not None: cmd+=["--max-type-depth",str(DEPTH[crate])]
    for d in DEPS[crate]: cmd+=["--interface",str(LIB/f"{d}.rti")]
    if crate in CONST_EVAL:
        for d in DEPS[crate]: cmd+=["--codegen-interface",str(LIB/f"{d}.rtc")]
    contracts=list(BELOW[crate])
    if step=="theorem": contracts=contracts+[crate]
    for d in contracts: cmd+=["--contracts",str(outdir/f"{d}.contracts")]
    if step=="contracts":
        cmd+=antt_files(crate,"specs","--antt")
    else:
        for m in UNPROVED.get(crate,[]): cmd+=["--unproved-module",m]
        cmd+=antt_files(crate,"proofs","--antt")+["--sliced"]
    cmd+=["--untracked",str(SRC/f"rattle/library/{crate}/src/lib.rt")]
    return run(f"lib-{crate}-{step}",cmd)
if __name__=="__main__":
    what=sys.argv[1]
    if what=="lib":
        crate,step=sys.argv[2],sys.argv[3]; threads=int(sys.argv[4]) if len(sys.argv)>4 else 4
        sys.exit(lib_step(crate,step,threads))
    if what=="linux-logic":
        dst=OUT/"checked_linux_logic"
        if dst.exists(): shutil.rmtree(dst)
        shutil.copytree(OUT/"checked_logic",dst)
        cmd=[RATTLE,"logic","--crate-name","checked_linux_logic","--output",str(dst),
             "--threads","2","--logic-hashes",str(OUT/"linux_logic.hashes")]+LOGIC42
        sys.exit(run("logic-linux",cmd))

LIB6=["core","os","access","heap","global","alloc"]
def app_theorem(name,root,extra_ifaces=[],extra_contracts=[],threads=4):
    output=OUT/f"{name}.theorem"
    cache=pathlib.Path(str(output)+".cache")
    if cache.exists() and not os.environ.get("KEEP_CACHE"): shutil.rmtree(cache)
    cmd=[RATTLE,"theorem","--crate-name",name,"--output",str(output),"--threads",str(threads),
         "--logic-hashes",str(OUT/"checked_logic.hashes")]+LOGIC41
    cmd+=["--checked-logic",str(OUT/"checked_logic")]
    for d in LIB6: cmd+=["--interface",str(LIB/f"{d}.rti"),"--codegen-interface",str(LIB/f"{d}.rtc")]
    for f in extra_ifaces:
        cmd+=["--interface",str(f),"--codegen-interface",str(f).replace(".rti",".rtc")]
    for d in LIB6: cmd+=["--contracts",str(OUT/f"lib/{d}.contracts")]
    for f in extra_contracts: cmd+=["--contracts",str(f)]
    pf=pathlib.Path(root).parent.parent/"proofs"
    if pf.exists():
        for f in sorted(pf.rglob("*.antt")): cmd+=["--antt",f"{f.relative_to(pf)}={f}"]
    cmd+=["--untracked",str(root)]
    return run(f"app-{name}-theorem",cmd)
def rt_step(step,threads=4):
    output=OUT/f"rt.{step}"
    cache=pathlib.Path(str(output)+".cache")
    if cache.exists() and not os.environ.get("KEEP_CACHE"): shutil.rmtree(cache)
    below=["core","global","alloc"]
    cmd=[RATTLE,step,"--crate-name","rt"]
    if step=="contracts": cmd+=["--library-crates",",".join(below)]
    cmd+=["--output",str(output),"--threads",str(threads),
          "--logic-hashes",str(OUT/"checked_logic.hashes")]+LOGIC41
    cmd+=["--checked-logic",str(OUT/"checked_logic")]
    for d in ["core","alloc"]: cmd+=["--interface",str(LIB/f"{d}.rti")]
    contracts=below+([] if step=="contracts" else ["rt"])
    for d in contracts:
        f=OUT/f"lib/{d}.contracts" if d!="rt" else OUT/"rt.contracts"
        cmd+=["--contracts",str(f)]
    if step=="theorem":
        pass  # unsliced: sliced crate may not call foreign code in verdict
        pf=ROOT/"user/rt/proofs"
        if pf.exists():
            for f in sorted(pf.rglob("*.antt")): cmd+=["--antt",f"{f.relative_to(pf)}={f}"]
    cmd+=["--untracked",str(ROOT/"user/rt/src/lib.rt")]
    return run(f"rt-{step}",cmd)
def verdict(name,output,image,axioms,theorems,bodies,table,stack,threads=4):
    cache=pathlib.Path(str(output)+".cache")
    if cache.exists() and not os.environ.get("KEEP_CACHE"): shutil.rmtree(cache)
    cmd=[RATTLE,"verdict","--crate-name",name,"--output",str(output),"--threads",str(threads),
         "--logic-hashes",str(OUT/"linux_logic.hashes")]+LOGIC42
    cmd+=["--checked-logic",str(OUT/"checked_linux_logic"),"--image",str(image),
          "--table-space",str(table),"--stack-size",str(stack)]
    for a in axioms: cmd+=["--axiom",a]
    for b in bodies: cmd+=["--bodies",str(b)]
    cmd+=[str(t) for t in theorems]
    return run(f"verdict-{name}",cmd)

if __name__=="__main__" and len(sys.argv)>1 and sys.argv[1] in ("kernel-theorem","kernel-verdict","rt","shell-theorem","shell-verdict","prog-theorem","prog-verdict"):
    w=sys.argv[1]
    if w=="kernel-theorem": sys.exit(app_theorem("rattleos",ROOT/"kernel/src/main.rt"))
    if w=="rt": sys.exit(rt_step(sys.argv[2]))
    if w=="shell-theorem": sys.exit(app_theorem("shell",ROOT/"user/shell/src/main.rt",[ROOT/"build/user/rt.rti"],[OUT/"rt.contracts"]))
    if w=="kernel-verdict":
        th=[OUT/f"lib/{d}.theorem" for d in ["core","os","access","heap","global","alloc"]]+[OUT/"rattleos.theorem"]
        bodies=[LIB/f"{d}.rtb" for d in LIB6]+[ROOT/"build/rattleos.rtb"]
        sys.exit(verdict("rattleos",ROOT/"build/kernel-proved.elf",ROOT/"build/image.elf",["rattleos::prim::*"],th,bodies,4194304,8388608))
    if w=="prog-theorem":
        prog=sys.argv[2]
        sys.exit(app_theorem(prog,ROOT/f"user/{prog}/src/main.rt",[ROOT/"build/user/rt.rti"],[OUT/"rt.contracts"]))
    if w=="prog-verdict":
        prog=sys.argv[2]
        th=[OUT/f"lib/{d}.theorem" for d in ["core","os","access","heap","global","alloc"]]+[OUT/"rt.theorem",OUT/f"{prog}.theorem"]
        bodies=[LIB/f"{d}.rtb" for d in LIB6]+[ROOT/"build/user/rt.rtb",ROOT/f"build/user/{prog}.rtb"]
        sys.exit(verdict(prog,ROOT/f"build/user/{prog}-proved.elf",ROOT/f"build/user/{prog}-image.elf",["rt::*"],th,bodies,1048576,2097152))
    if w=="shell-verdict":
        th=[OUT/f"lib/{d}.theorem" for d in ["core","os","access","heap","global","alloc"]]+[OUT/"rt.theorem",OUT/"shell.theorem"]
        bodies=[LIB/f"{d}.rtb" for d in LIB6]+[ROOT/"build/user/rt.rtb",ROOT/"build/user/shell.rtb"]
        sys.exit(verdict("shell",ROOT/"build/user/shell-proved.elf",ROOT/"build/user/shell-image.elf",["rt::*"],th,bodies,1048576,2097152))
