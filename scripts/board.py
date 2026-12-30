"""KiCad pcbnew Python helper. Inventory or apply explicit same-side placements and single-layer polylines to a fresh copy."""
import argparse, json, math, re, sys
from pathlib import Path
try:
    import pcbnew as k
except ImportError:
    sys.exit("Use KiCad's Python with pcbnew (tested 10.0). No files changed.")

def mm(v): return round(k.ToMM(v),6)
def xy(obj): return [mm(obj.x),mm(obj.y)]
def vec(pt):
    x,y=pt
    if not all(math.isfinite(v) and abs(v)<2000 for v in (x,y)): raise ValueError("Invalid coordinate")
    return k.VECTOR2I(k.FromMM(x),k.FromMM(y))
def info(b):
    parts=[]; tracks=[]; hints=[]; caps={}
    for f in b.GetFootprints():
        ref=f.GetReference()
        pads=[dict(pin=p.GetNumber(),fn=p.GetPinFunction(),net=p.GetNetname(),xy=xy(p.GetPosition()),
                   size_mm=xy(p.GetSize()),shape=int(p.GetShape()),deg=p.GetOrientationDegrees(),
                   drill_mm=xy(p.GetDrillSize()),drill_shape=int(p.GetDrillShape()),kind=int(p.GetAttribute()),
                   layers=sorted(p.GetLayerSet().Seq())) for p in f.Pads()]
        part=dict(ref=ref,value=f.GetValue(),id=str(f.GetFPIDAsString()),side=f.GetLayerName(),
                  xy=xy(f.GetPosition()),deg=f.GetOrientationDegrees(),locked=f.IsLocked(),dnp=f.IsDNP(),pads=pads,
                  exclude_bom=f.IsExcludedFromBOM(),exclude_pos=f.IsExcludedFromPosFiles())
        parts.append(part)
        if re.fullmatch(r'C\d+',ref) and len(pads)==2 and not f.IsDNP():
            for src,ret in [pads,pads[::-1]]:
                if ret['net'].split('/')[-1].upper() in ('GND','VSS','AGND','DGND','PGND') and src['net']:
                    caps.setdefault(src['net'],[]).append((ref,src,ret,part['side']))
    for part in parts:
        if not re.fullmatch(r'U\d+',part['ref']) or part['dnp']: continue
        for pad in part['pads']:
            if not re.match(r'^(?:VDD|VCC|AVDD|DVDD|VIN|VDDA|VIO|VBAT|PVDD)',pad['fn'].upper()): continue
            choices=caps.get(pad["net"],[])
            hint=dict(ic=part["ref"],pin=pad["pin"],net=pad["net"],candidates=len(choices))
            if choices:
                ref,src,ret,side=min(choices,key=lambda x:math.dist(pad["xy"],x[1]["xy"]))
                hint.update(cap=ref,cap_pin=src['pin'],return_net=ret["net"],same_side=side==part["side"],
                            planar_mm=round(math.dist(pad["xy"],src["xy"]),4))
            hints.append(hint)
    for t in b.GetTracks():
        row=dict(net=t.GetNetname(),start=xy(t.GetStart()),width_mm=mm(t.GetWidth(t.TopLayer()) if isinstance(t,k.PCB_VIA) else t.GetWidth()))
        if isinstance(t,k.PCB_VIA):
            row.update(kind="via",via_type=int(t.GetViaType()),drill_mm=mm(t.GetDrillValue()),layers=[b.GetLayerName(t.TopLayer()),b.GetLayerName(t.BottomLayer())])
        else:
            row.update(kind="arc" if isinstance(t,k.PCB_ARC) else "segment",layer=t.GetLayerName(),end=xy(t.GetEnd()),length_mm=mm(t.GetLength()))
            if isinstance(t,k.PCB_ARC): row["mid"]=xy(t.GetMid())
        tracks.append(row)
    return dict(version=k.GetBuildVersion(),variant=b.GetCurrentVariant() if hasattr(b,"GetCurrentVariant") else None,copper_layers=b.GetCopperLayerCount(),footprints=parts,tracks=tracks,
                bypass_candidates=hints,limits="mm, absolute board axes. Track primitives only. XY pad-centre distances are hints, not electrical paths. Verify returns, planes, variants, keepouts, DRC.")
def edit(b,plan):
    if not plan or set(plan)-{'place','routes'}: raise ValueError("Expected place/routes")
    if plan.get("place") and len(b.GetTracks()): raise ValueError("Only move on an unrouted board")
    for ref,(x,y,deg) in plan.get("place",{}).items():
        hits=[f for f in b.GetFootprints() if f.GetReference()==ref]
        if len(hits)!=1 or hits[0].IsLocked() or hits[0].GetParentGroup(): raise ValueError("Missing, ambiguous, grouped or locked: "+ref)
        f=hits[0]
        f.SetOrientationDegrees(float(deg)); f.SetPosition(vec([x,y]))
    for route in plan.get("routes",[]):
        name,layer,width,points=route
        if not name or layer not in ("F.Cu","B.Cu") or not 0<width<100 or len(points)<2: raise ValueError("Invalid route")
        net=b.FindNet(name)
        if not net or net.GetNetCode()<=0: raise ValueError("Unknown net: "+name)
        for a,z in zip(points,points[1:]):
            if a==z: raise ValueError("Zero length")
            t=k.PCB_TRACK(b);t.SetLayer(b.GetLayerID(layer));t.SetNet(net);t.SetWidth(k.FromMM(width))
            t.SetStart(vec(a));t.SetEnd(vec(z));b.Add(t)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('board',type=Path);p.add_argument('new_output',type=Path);p.add_argument('--plan',type=Path)
    a=p.parse_args(); dest=a.new_output
    if not a.board.is_file() or a.board.suffix!='.kicad_pcb': p.error('Need board')
    if dest.exists() or dest.is_symlink(): p.error('Output must not exist')
    b=k.LoadBoard(str(a.board.resolve()))
    if a.plan:
        if dest.suffix!='.kicad_pcb': p.error("Use a new .kicad_pcb in a copied project")
        edit(b,json.loads(a.plan.read_text(encoding='utf-8-sig')))
        if not k.SaveBoard(str(dest.resolve()),b,True): raise ValueError("Save failed")
        loaded=k.LoadBoard(str(dest.resolve()))
        if (len(loaded.GetTracks()),len(loaded.GetFootprints()))!=(len(b.GetTracks()),len(b.GetFootprints())): raise ValueError("Roundtrip count mismatch")
        print('Draft saved. Refill zones and run parity/DRC before use.')
    else:
        if dest.suffix!='.json': p.error("Expected .json")
        with dest.open("x",encoding="utf-8") as f: json.dump(info(b),f,ensure_ascii=False,indent=2)
if __name__=="__main__": main()
