import os, re, hashlib, pathlib, subprocess, json
SRC = pathlib.Path.home()/"workspace/rattle-os/research/rattle-src"
OUT = pathlib.Path.home()/"workspace/rattle-os/os/build/proved"
# generate RattleCallTable
lock = (SRC/"rattle/logic/linux/table/model.lock").read_text().splitlines()
ct = OUT/"call_table"
if ct.exists():
    import shutil; shutil.rmtree(ct)
children={}
def without_license(text):
    if text.startswith("-- Copyright "):
        lines=text.split("\n")
        for i,line in enumerate(lines):
            if line.startswith(("-- SPDX-License-Identifier: ","-- Modified by ")):
                return "\n".join(lines[i+1:])
            if not line.startswith("--"):
                break
    return text
def renamed(text):
    for theirs in ["X86","X86User"]:
        parts=text.split(theirs+".")
        out=[parts[0]]
        for before,after in zip(parts,parts[1:]):
            is_path = after[:1].isupper() and not (before[-1:].isalnum() or before.endswith("_"))
            out.append(("RattleCallTable" if is_path else theirs)+"."+after)
        text="".join(out)
    return text
for line in lock:
    s,_,path=line.partition("  ")
    raw=subprocess.check_output(["git","-C",str(SRC),"show",f"HEAD:x86-model/{path}"],text=True)
    if raw.startswith("../") and "\n" not in raw.strip():
        import posixpath
        target=posixpath.normpath(posixpath.join(posixpath.dirname(path),raw.strip()))
        raw=subprocess.check_output(["git","-C",str(SRC),"show",f"HEAD:x86-model/{target}"],text=True)
    content=without_license(raw)
    assert hashlib.sha256(content.encode()).hexdigest()==s, path
    module=path.split("/",3)[3]
    dest=ct/"src"/module
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(renamed(content))
    parent="src"
    for part in module.removesuffix(".antt").split("/"):
        children.setdefault(parent,{})[f"pub mod {part}\n"]=None
        parent+="/"+part
for parent,lines in children.items():
    if not (ct/(parent+".antt")).exists():
        d=ct/parent; d.mkdir(parents=True,exist_ok=True)
        (d/"Lib.antt").write_text("".join(lines.keys()))
print("call_table files:", sum(1 for _ in ct.rglob('*.antt')))

L="rattle/logic/"
libs=[
 ("std","antt/lib"),("native","antt/lib/native"),("collections","antt/port/collections"),("seplogic","antt/port/seplogic"),
 ("RattleIntegers",L+"semantics/integers"),("RattleTrees",L+"semantics/trees"),("RattleIeee",L+"semantics/ieee"),
 ("RattleLanguage",L+"semantics/language"),("RattleTypeCheck",L+"guarantees/typecheck"),("RattleMemory",L+"semantics/memory"),
 ("RattleDenotation",L+"semantics/denotation"),("RattleMachine",L+"semantics/machine"),("RattleGuarantees",L+"guarantees"),
 ("RattleLinuxInputs",L+"linux/inputs"),("RattleAssembly",L+"assembly"),("RattleRoutines",L+"routines"),
 ("RattleCallTable",None),("RattleLinux",L+"linux/calls"),("RattleAssertions",L+"assertions"),("RattleTriples",L+"triples"),
 ("RattleOwnership",L+"ownership"),("RattleSpecs",L+"specs"),("RattleLinuxSignatures",L+"linux/signatures"),
 ("RattleDescriptions",L+"descriptions"),("RattleGenerated",L+"generated"),("RattleSep",L+"sep"),("RattleTypes",L+"types"),
 ("RattleContracts",L+"contracts"),("RattleStatements",L+"statements"),("RattleCoroutines",L+"coroutines"),
 ("RattleTyping",L+"typing"),("RattleFutures",L+"futures"),("RattleGlue",L+"glue"),("reals","antt/lib/reals"),
 ("RattleFloats",L+"floats"),("RattleForeign",L+"foreign"),("RattleSwapping",L+"swapping"),
 ("text","antt/lib/native-text"),("RattleChecker",L+"checker"),("RattleLinuxDescriptors",L+"linux/descriptors"),
 ("RattleReordering",L+"reordering"),("RattleLinuxHost",L+"linux/host"),
]
assert len(libs)==42, len(libs)
# checked_logic = first 41, linux = 42
def srcdir(folder):
    return ct/"src" if folder is None else SRC/folder/"src"
lines=[]; args=[]
for name,folder in libs:
    d=srcdir(folder)
    assert d.is_dir(), (name,d)
    files=sorted(str(p.relative_to(d)) for p in d.rglob("*.antt"))
    assert files, name
    out=subprocess.check_output(["bash",str(SRC/"rattle/bazel/hash_library.sh"),name,str(d)]+files,text=True)
    lines.append(out.strip())
    args += ["--logic", f"{name}={d}"]
    print(name, len(files))
(OUT/"linux_logic.hashes").write_text("\n".join(lines)+"\n")
(OUT/"checked_logic.hashes").write_text("\n".join(lines[:41])+"\n")
(OUT/"logic_args.json").write_text(json.dumps(args))
(OUT/"logic_args41.json").write_text(json.dumps(args[:82]))
print("hashes written")
