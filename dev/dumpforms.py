import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcclib import Session, ENV
s = Session(ENV["ADMIN_USER"], ENV["ADMIN_PASS"])
for p in sys.argv[1:]:
    print("=====", p)
    for f in s.forms(p):
        fl = ", ".join(f"{x['name']}" + (f"={x['value']!r}" if x['type'] in ('hidden',) else "") + (f"[{'/'.join(str(o) for o in x.get('options',[])[:6])}]" if x['type']=='select' else "") for x in f["fields"])
        print(f"  {f['method'].upper()} {f['action']} :: {fl}")
