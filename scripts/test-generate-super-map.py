import ast,copy,hashlib,importlib.util,json,pathlib,tempfile,os
HERE=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("g",str(HERE/"generate-super-map.py")); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
def base():
    return {"sector_size":512,"sparse_raw_size":512*1000,"partitions":[
      {"name":n,"size_bytes":0,"extents":[]} for n in m.WANT]}
def with_vendor(exts,size=None):
    l=base(); l["partitions"][3]={"name":"vendor_a","size_bytes":sum(e["sector_count"] for e in exts if type(e["sector_count"]) is int and e["sector_count"]>0)*512 if size is None else size,"extents":exts}; return l
def ext(tt=0,sc=2,phys=10,src=0): return {"target_type":tt,"sector_count":sc,"target_data_sector":phys,"target_source":src}
def bad(l):
    try: m.generate(l); return False
    except ValueError: return True
# multi + zero positions
r=m.generate(with_vendor([ext(1,1,0),ext(0,2,10),ext(1,1,0)])); v=r["partitions"][3]
assert [e["logical_sector"] for e in v["extents"]]==[0,1,3]
assert len(v["dmsetup"]["table"].splitlines())==3
assert m.generate(with_vendor([ext(0,2,998)]))  #贴边
assert bad(with_vendor([ext(0,2,999)]))  #越界
for mut in [lambda l:l.pop("sparse_raw_size"),lambda l:l.update(sparse_raw_size=0),
 lambda l:l.update(sparse_raw_size=-1),lambda l:l.update(sparse_raw_size=1.5),
 lambda l:l.update(sparse_raw_size=513),lambda l:l.pop("sector_size"),
 lambda l:l.update(sector_size=0),lambda l:l.update(sector_size=True),
 lambda l:l["partitions"].append(dict(l["partitions"][0]))]:
    l=base(); mut(l); assert bad(l),mut
for e in [ext(src=1),ext(src=True),ext(sc=0),ext(sc=-1),ext(sc=1.5),ext(sc=True),ext(sc="2"),
          ext(tt=2),ext(tt=-1),ext(tt=0.0),ext(tt=True),ext(tt="0"),ext(phys=-1),ext(phys=1.5),ext(phys=True)]:
    assert bad(with_vendor([e])),e
e=ext(); del e["target_source"]; assert bad(with_vendor([e]))
e=ext(); del e["target_data_sector"]; assert bad(with_vendor([e]))
assert bad(with_vendor([],size=512)); assert bad(with_vendor([ext()],size=0))
assert bad(with_vendor([ext()],size=999))
r=m.generate(base()); assert r["partitions"][0]["create_device"] is False
assert r["partitions"][0]["dmsetup"]=={"mode":"skip","table":""}
# CLI
with tempfile.TemporaryDirectory() as d:
    inp=os.path.join(d,"in.json"); out=os.path.join(d,"out.json")
    pathlib.Path(inp).write_text(json.dumps(base()))
    assert m.main([inp,"--output",out])==0
    h=hashlib.sha256(pathlib.Path(out).read_bytes()).hexdigest()
    assert m.main([inp,"--output",out])==2
    assert hashlib.sha256(pathlib.Path(out).read_bytes()).hexdigest()==h
    assert m.main([inp,"--output",out,"--force"])==0
    pathlib.Path(inp).write_text("{bad"); assert m.main([inp])!=0
src=(HERE/"generate-super-map.py").read_text(); tree=ast.parse(src)
assert "subprocess" not in src and "os.system" not in src and "ctypes" not in src
print("test-generate-super-map: PASS")
# real layout
real_path=HERE.parent/"rom-analysis"/"super-layout.json"
assert real_path.is_file(), f"missing {real_path}"
if True:
    real=m.generate(json.loads(real_path.read_text(encoding="utf-8")))
    assert real["sector_size"]==512 and real["sparse_raw_size"]==9126805504 and real["super_total_sectors"]==17825792
    exp={"product_a":(4680691712,9141976,2048,9144024),"system_a":(1277648896,2495408,9144320,11639728),
    "system_ext_a":(631115776,1232648,11892736,13125384),"vendor_a":(777711616,1518968,13125632,14644600),
    "mi_ext_a":(282624,552,14645248,14645800)}
    for p in real["partitions"]:
        s,sc,st,en=exp[p["name"]]; e=p["extents"][0]
        assert (p["size_bytes"],p["sectors"],e["physical_sector_start"],e["physical_end_sector"])==(s,sc,st,en)
        assert p["dmsetup"]["table"]==f"0 {sc} linear /dev/block/by-name/super {st}"
    print("real-layout: PASS")
# AST check
tree=ast.parse((HERE/"generate-super-map.py").read_text(encoding="utf-8"))
for node in ast.walk(tree):
    if isinstance(node,ast.Import):
        assert all(a.name.split('.')[0] not in ("subprocess","ctypes") for a in node.names)
    if isinstance(node,ast.ImportFrom):
        assert (node.module or "").split('.')[0] not in ("subprocess","ctypes")
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute):
        assert node.func.attr not in ("system","popen")
print("ast-check: PASS")
