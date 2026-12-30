"""Read-only KiCad CLI checks. Exit 2 = incomplete, 1 = findings, 0 = no active findings in requested checks."""
import argparse, collections, json, subprocess, sys, shutil
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path,help="project stem, .kicad_pro, .kicad_sch or .kicad_pcb")
    p.add_argument("out",type=Path,help="new report directory")
    p.add_argument("--cli",default="kicad-cli")
    a=p.parse_args()
    b=a.input.resolve()
    if b.suffix in (".kicad_pro",".kicad_pcb",".kicad_sch"):
        if not b.is_file(): p.error("Input missing")
        b=b.with_suffix("")
    sch,pcb,pro=[Path(str(b)+s) for s in (".kicad_sch",".kicad_pcb",".kicad_pro")]
    if not (sch.is_file() or pcb.is_file()): p.error("No matching schematic or PCB")
    if not shutil.which(a.cli): p.error("Missing KiCad CLI")
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    record={"base":str(b),"project":pro.is_file(),"sch":sch.is_file(),"pcb":pcb.is_file(),
            "parity":False,"refill":False,"commands":[],"issues":[],"counts":{},"ignored":{}}
    findings=0
    def run(*args):
        cmd=[a.cli,*map(str,args)]
        res=subprocess.run(cmd,capture_output=True,text=True,errors="replace",timeout=300)
        record["commands"].append(dict(argv=cmd,rc=res.returncode,stdout=res.stdout,stderr=res.stderr))
        if res.returncode: raise RuntimeError(res.stderr or res.stdout or str(res.returncode))
        return res.stdout+res.stderr
    run("version")
    # Keep diagnostics in commands[].stderr, separate from the version string.
    record["version"]=record["commands"][-1]["stdout"].strip()
    if not pro.is_file(): record["issues"].append("No matching project. Rules unconfirmed.")
    for mode,src in [("sch",sch),("pcb",pcb)]:
        if not src.is_file(): continue
        check="erc" if mode=="sch" else "drc"
        try:
            helptext=run(mode,check,"--help")
            if "--format" not in helptext or "json" not in helptext: raise ValueError("Need JSON support. Use native text report.")
            flags=["--format","json","--units","mm"]
            if "--severity-all" in helptext: flags.append("--severity-all")
            else: record["issues"].append(check+": exclusions not requested")
            if mode=="pcb":
                if "--all-track-errors" in helptext: flags.append("--all-track-errors")
                for opt,field in [("--refill-zones","refill"),("--schematic-parity","parity")]:
                    if field=="parity" and not sch.is_file(): continue
                    if opt in helptext: flags.append(opt)
                    else: record["issues"].append(opt+" unavailable")
            report=out/(check+".json")
            run(mode,check,*flags,"-o",report,src)
            d=json.loads(report.read_text(encoding="utf-8-sig"))
            record["ignored"][check]=d.get("ignored_checks","unknown")
            if mode=="sch":
                if not d["sheets"]: raise ValueError("No schematic sheets")
                groups={"erc":[x for sheet in d["sheets"] for x in sheet["violations"]]}
            else:
                groups={k:d[k] for k in ("violations","unconnected_items")}
                if "--schematic-parity" in flags:
                    groups["schematic_parity"]=d["schematic_parity"]
                    record["parity"]=True
                record["refill"]="--refill-zones" in flags
            for k,rows in groups.items():
                c=collections.Counter("excluded" if x.get("excluded") else x["severity"] for x in rows)
                record["counts"][k]=dict(c)
                findings+=sum(n for key,n in c.items() if key not in ("excluded","exclusion","ignore"))
        except Exception as exc: record["issues"].append(check+": "+str(exc))
    if sch.is_file():
        try:
            run("sch","export","netlist","--format","kicadxml","-o",out/"nets.xml",sch)
            if not (out/"nets.xml").stat().st_size: raise ValueError("empty netlist")
        except Exception as exc: record["issues"].append("nets: "+str(exc))
    (out/"summary.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in record.items() if k not in ("commands","ignored")},ensure_ascii=False,indent=2))
    return 2 if record["issues"] else int(findings>0)

if __name__=="__main__": sys.exit(main())
