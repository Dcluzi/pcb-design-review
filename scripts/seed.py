"""Build only from draft.py's simple single-sheet output. Requires KiCad 10 pcbnew."""
import re
from xml.etree import ElementTree as ET
import pcbnew as k
from board import vec, edit

def build(xml,dest,footprints,settings):
    if dest.exists() or dest.is_symlink(): raise FileExistsError(dest)
    board=k.BOARD()
    x,y,w,h=settings["rect"]
    if min(w,h)<=0 or set(settings)-{'rect','place','routes'}: raise ValueError("Use rect, place, routes")
    corners=[[x,y],[x+w,y],[x+w,y+h],[x,y+h]]
    for a,b in zip(corners,corners[1:]+corners[:1]):
        line=k.PCB_SHAPE(board); line.SetShape(k.SHAPE_T_SEGMENT)
        line.SetLayer(k.Edge_Cuts); line.SetWidth(k.FromMM(0.05))
        line.SetStart(vec(a));line.SetEnd(vec(b));board.Add(line)
    refs={}; root=ET.parse(xml)
    for c in root.findall("./components/comp"):
        ref=c.get("ref"); fid=c.findtext("footprint"); lib,name=fid.split(':')
        if not all(re.fullmatch(r'[a-zA-Z0-9_.,()+-]+',s) for s in [lib,name]): raise ValueError(fid)
        f=k.FootprintLoad(str(footprints/(lib+'.pretty')),name)
        if not f: raise ValueError("Missing footprint "+fid)
        f.SetReference(ref);f.SetValue(c.findtext('value'));f.SetFPIDAsString(fid)
        f.SetPath(k.KIID_PATH('/'+c.findtext('tstamps')))
        f.SetSheetfile(dest.with_suffix('.kicad_sch').name)
        f.SetSheetname('Root')
        board.Add(f);refs[ref]=f
    if set(refs)!=set(settings["place"]): raise ValueError("Place every reference exactly once")
    assigned=set()
    for n in root.findall("./nets/net"):
        net=k.NETINFO_ITEM(board,n.get("name"));board.Add(net)
        for el in n.findall("node"):
            key=el.get("ref"),el.get("pin")
            pads=[p for p in refs[key[0]].Pads() if p.GetNumber()==key[1]]
            if not pads or key in assigned: raise ValueError("Pin mismatch: "+str(key))
            for pad in pads:
                pad.SetNet(net); pad.SetPinFunction(el.get("pinfunction",""));pad.SetPinType(el.get("pintype","").split('+')[0])
            assigned.add(key)
    for ref,f in refs.items():
        for pad in f.Pads():
            if pad.GetNumber() and (ref,pad.GetNumber()) not in assigned: raise ValueError("Unmapped pad: "+ref+"."+pad.GetNumber())
    edit(board,{key:settings[key] for key in ("place","routes") if key in settings})
    if not k.SaveBoard(str(dest),board,True): raise ValueError("Save failed")
