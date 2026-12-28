import sys,json,types,math,collections
from pathlib import Path
sys.path.insert(0,'.')
from skyfleet.engine import SimulationEngine
bot,path=sys.argv[1:3]
mod=types.ModuleType('b'); exec(compile(Path(bot).read_text(encoding='utf-8'),bot,'exec'),mod.__dict__)
for a in sys.argv[3:]:
    k,v=a.split('=');mod.P[k]=json.loads(v)
sc=json.loads(Path(path).read_text(encoding='utf-8-sig'))
cfg=SimulationEngine(sc,record_replay=False).get_init_config()
eng=SimulationEngine(sc,record_replay=False,fleet_draft=mod.SkyFleetController(cfg).select_fleet(cfg))
c=mod.SkyFleetController(eng.get_init_config())
H={h['id']:h for h in sc['hubs']}
miss=collections.defaultdict(list)
idle_n=collections.Counter(); 
for t in range(240):
    obs=eng.get_observation(); acts=c.decide(obs); by={a['drone_id']:a for a in acts}
    at=collections.defaultdict(list)
    for d in obs['drones']:
        for h in obs['hubs']:
            if math.dist((d['x'],d['y']),(h['x'],h['y']))<=25 and not d['cargo']: at[h['id']].append((d['id'],round(d['battery']/d['max_battery'],2),by[d['id']]['debug_label'],d['max_payload']))
    for o in obs['orders']:
        if o['status']=='AVAILABLE':
            miss[o['id']].append((t,[x[:3] for x in at[o['hub_id']] if x[3]>=o['weight'] and x[2] in('ready','charge')]))
    for hid,l in at.items():
        for x in l:
            if x[2] in('ready','charge'):
                n=sum(1 for o in obs['orders'] if o['status']=='AVAILABLE' and o['hub_id']==hid and o['weight']<=x[3])
                idle_n['idle_with_fit_order' if n else 'idle_no_fit_order']+=1
    eng.step(acts)
print(idle_n)
n=0
for o in eng._all_orders:
    if o['status']!='DELIVERED' and o['weight']<=7.5 and o['priority']!='STANDARD':
        m=[(t,x) for t,x in miss.get(o['id'],[]) if x]
        h=H[o['origin_hub_id']]
        print(o['id'],o['status'],o['priority'][:4],'w',o['weight'],'per',o['perishable'],'dist',round(math.dist((o['x'],o['y']),(h['x'],h['y']))),'spawn',o['spawn_tick'],'dl',o['deadline_tick'],'exp',o['expire_tick'],'| idle drones seen',len(m),m[:2])
        n+=1
        if n>13: break
