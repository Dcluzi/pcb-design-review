"""Generate a new simple KiCad 10 single sheet from a pin map; verify every net by CLI roundtrip."""
import argparse, json, re, subprocess, uuid, math
from xml.etree import ElementTree as ET
from pathlib import Path

def q(x): return json.dumps(str(x),ensure_ascii=False)
def uid(): return str(uuid.uuid4())
def expr(s,pos):
    depth=0
    for m in re.finditer(r'"(?:[^"\\]|\\.)*"|[()]',s[pos:]):
        c=m.group()
        if c=='(': depth+=1
        elif c==')':
            depth-=1
            if depth==0: return s[pos:pos+m.end()]
    raise ValueError("Unbalanced symbol")
def symbol(root,libid):
    lib,name=libid.split(":")
    if not re.fullmatch(r'[A-Za-z0-9_+.-]+',lib) or not re.fullmatch(r'[A-Za-z0-9_+.,()-]+',name): raise ValueError(libid)
    fn=root/(lib+".kicad_sym")
    if not fn.exists(): fn=root/(lib+".kicad_symdir")/(name+".kicad_sym")
    text=fn.read_text(encoding="utf-8-sig")
    match=re.search(r'\(symbol\s+'+re.escape(q(name))+r'(?=\s)',text)
    if not match: raise ValueError("Symbol missing "+libid)
    body=expr(text,match.start())
    if re.search(r'\((?:extends|power|units_locked)\b',body): raise ValueError("Resolve inherited, power or complex units natively: "+libid)
    pins={}
    for match in re.finditer(r'\(symbol\s+"[^"]*_(\d+)_(\d+)"',body):
        if int(match[1])>1 or int(match[2])>1: raise ValueError("Multiple units/styles: "+libid)
        sub=expr(body,match.start())
        for i in re.finditer(r'\(pin\s+',sub):
            item=expr(sub,i.start())
            if re.search(r'\(hide\s+yes\)|\sHide\b',item): raise ValueError("Hidden pin")
            num=re.search(r'\(number\s+"([^"]+)"',item)[1]
            if num in pins: raise ValueError("Duplicate pin "+num)
            pins[num]=tuple(map(float,re.search(r'\(at\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\)',item).groups()))
    if not pins: raise ValueError("No supported pins "+libid)
    return body.replace(q(name),q(libid),1),pins
def create(spec,root,stem):
    libs={}; used=set(); objs=[]; page=uid(); expect={}; refs=set()
    if not spec.get("parts"): raise ValueError("Empty parts")
    for item in spec["parts"]:
        ref=item["ref"]; value=item["value"]; fid=item["fp"]; sid=item["lib"]; x,y=item["at"]; nets=item["pins"]
        if not re.fullmatch('[A-Za-z]+[0-9]+',ref) or ref in refs or not value or ':' not in fid: raise ValueError(ref)
        refs.add(ref)
        if sid not in libs: libs[sid]=symbol(root,sid)
        pins=libs[sid][1]
        if set(nets)!=set(pins): raise ValueError(f"{ref} must map every pin: {sorted(pins)}")
        if not (10<x<285 and 10<y<185): raise ValueError("A4 anchor out of bounds")
        obj=f'(symbol (lib_id {q(sid)}) (at {x} {y} 0) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid "{uid()}")'
        for field,val,dx,dy in [('Reference',ref,4,-1.27),('Value',value,4,1.27),('Footprint',fid,0,0)]:
            hide='(hide yes)' if field=='Footprint' else ''
            obj+=f'(property "{field}" {q(val)} (at {x+dx:.5f} {y+dy:.5f} 0) (effects(font(size 1.27 1.27))(justify left){hide}))'
        for pin,(dx,dy,ang) in pins.items():
            obj+=f'(pin {q(pin)}(uuid "{uid()}"))'
            a=round(x+dx,5); b=round(y-dy,5)
            if (a,b) in used or not(5<a<290 and 5<b<190): raise ValueError("Stacked or off-sheet pin")
            used.add((a,b)); net=nets[pin]
            if net is None:
                objs.append(f'(no_connect (at {a} {b}) (uuid "{uid()}"))')
                continue
            if not isinstance(net,str) or not re.fullmatch(r'[a-zA-Z0-9_+.-]+',net): raise ValueError("Simple net names only")
            expect[(ref,pin)]='/'+net
            if ang not in (0,90,180,270): raise ValueError("Unsupported pin angle")
            angle=int((ang+180)%360)
            j='right' if angle in (180,270) else 'left'
            objs.append(f'(label {q(net)}(at {a} {b} {angle})(effects(font(size 1.27 1.27))(justify {j} bottom))(uuid "{uid()}"))')
        objs.append(obj+f'(instances(project {q(stem)}(path "/{page}" (reference {q(ref)})(unit 1)))))')
    return '\n'.join([f'(kicad_sch (version 20250114) (generator "pcb_design_review") (uuid "{page}") (paper "A4") (lib_symbols',*[v[0] for v in libs.values()],')',*objs,'(sheet_instances(path "/"(page "1"))))']),expect
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("spec",type=Path);ap.add_argument("new_dir",type=Path)
    ap.add_argument("--symbols",required=True,type=Path);ap.add_argument("--cli",default="kicad-cli")
    ap.add_argument("--footprints",type=Path,help="Footprint library root, required with board")
    ap.add_argument("--template",type=Path,help="KiCad stock template folder for project defaults and library tables")
    a=ap.parse_args(); name=a.spec.stem
    if not re.fullmatch('[a-zA-Z0-9_-]+',name): ap.error('Use simple basename')
    if subprocess.check_output([a.cli,'version'],text=True).strip().split('.')[0]!='10': ap.error('Targets KiCad 10')
    spec=json.loads(a.spec.read_text(encoding="utf-8-sig"))
    data,expect=create(spec,a.symbols,name)
    folder=a.new_dir.resolve(); folder.mkdir(parents=True,exist_ok=False)
    sch=folder/(name+".kicad_sch"); sch.write_text(data,encoding="utf-8")
    if a.template:
        pro=json.loads((a.template/"kicad.kicad_pro").read_text(encoding="utf-8"))
        pro["meta"]["filename"]=name+".kicad_pro"
        (folder/(name+".kicad_pro")).write_text(json.dumps(pro,indent=2),encoding="utf-8")
        for kind,key in [("sym","lib"),("fp","fp")]:
            names={r[key].split(":")[0] for r in spec["parts"]}
            tbl=kind+"-lib-table"
            lines=(a.template/tbl).read_text(encoding="utf-8").splitlines()
            chosen=[line for line in lines if any('(name "'+n+'")' in line for n in names)]
            if len(chosen)==len(names):
                (folder/tbl).write_text(chr(10).join(lines[:2]+chosen+[')']),encoding="utf-8")
    xml=folder/"roundtrip.xml"
    subprocess.run([a.cli,"sch","export","netlist","--format","kicadxml","-o",str(xml),str(sch)],check=True,timeout=120)
    got={}
    for net in ET.parse(xml).findall("./nets/net"):
        for node in net.findall("node"):
            k=(node.get("ref"),node.get("pin"))
            if k in got: raise ValueError("Repeated net assignment")
            if k in expect or not net.get("name").startswith("unconnected-"): got[k]=net.get("name")
    if got!=expect: raise ValueError("Netlist mismatch "+str(set(got.items())^set(expect.items())))
    print(f"Verified {len(got)} mapped pins; inspect NCs, fields, pinout, footprints and ERC separately.")
    if "board" in spec:
        if not a.footprints: ap.error("Board needs --footprints")
        from seed import build
        build(xml,folder/(name+".kicad_pcb"),a.footprints,spec["board"])
if __name__=="__main__": main()
