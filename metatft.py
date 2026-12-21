"""MetaTFT queue 1100. Static dictionaries are local; never mix explorer and cluster denominators."""
import json, time, re
import planner
from collections import Counter, defaultdict
from pathlib import Path
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor

CACHE = Path('metatft_comps.json')
SCOPE = 'MetaTFT · 排位 1100'
BASE = 'https://api-hc.metatft.com/'

def read(path):
    return json.loads(Path(path).read_text('utf8'))

catalog = read('stats_catalog.json')
traits = read('stats_traits.json')
local = read('suyangwww.json')
heroes = {h['name']:h for h in local['champions']}
items = {i['api']:i['id'] for i in local['items'] if i.get('api')}

def canon(key):
    return 'DA_KaiSa19' if key == 'DA_Kaisa19' else key

def get(endpoint):
    with urlopen(BASE+endpoint+'?queue=1100', timeout=18) as response:
        raw = response.read(6000001)
    if len(raw)>6000000:
        raise ValueError('响应过大')
    return json.loads(raw)

def fetch():
    data = get('tft-comps-api/comps_data')
    parse(data)
    return data

def parse(data):
    content = data['results']['data']
    if str(data['queue_id'])!='1100' or data['tft_set']!='TFTSet19' or content['tft_set']!='TFTSet19':
        raise ValueError('赛季或队列不匹配')
    result=[]
    for cid,row in content['cluster_details'].items():
        avg, count = row['overall']['avg'], row['overall']['count']
        if not (1<=avg<=8 and count>0 and cid.isdigit()):
            continue
        keys = [k.strip() for k in row['units_string'].split(',')]
        names = {k:catalog.get(canon(k),[''])[0] for k in keys}
        team = {k:heroes.get(n.split(' · ')[0]) for k,n in names.items()}
        if not team or not all(team.values()):
            continue  # Never show incomplete rosters.
        titles = [names.get(k) or traits.get(k,{}).get('name') for k in map(str.strip,row['name_string'].split(','))]
        augments=[names[k.removesuffix('_HeroAugment')]+'专属强化' for k in row['name_string'].split(', ') if k.endswith('_HeroAugment') and k.removesuffix('_HeroAugment') in names]
        titles=augments+titles
        active={}
        for raw in row.get('traits_string','').split(', '):
            key,_,stage=raw.rpartition('_')
            if key in traits and stage.isdigit():active[traits[key]['name']]=int(stage)
        title = ' · '.join(filter(None,titles)) or ' / '.join(list(names.values())[:2])
        builds=[]
        gear={}
        for b in sorted(row['builds'],key=lambda x:-x['count']):
            unit=b['unit']; ids=b['buildName']
            if unit in team and len(ids)==3 and all(i in items for i in ids):
                equipment=[items[i] for i in ids]
                gear.setdefault(team[unit]['id'],equipment)
                builds.append((names[unit],equipment,int(b['count']),float(b['avg'])))
        level=row['levelling']
        pace={'Fast 8':'速八','Fast 9':'速九','Standard':'常规','lvl 5':'5级','lvl 6':'6级','lvl 7':'7级'}.get(level,'—')
        trend=[(t['day'][:10],float(t['avg']),float(t['pick'])) for t in row['trends'] if t.get('avg') and t.get('pick') is not None and re.fullmatch(r'\d{4}-\d\d-\d\d',t['day'][:10])]
        pick=trend[-1][2] if trend else None
        code = planner.encode(['akali_td' if k == 'DA_Akali_TrueDamage19' else h['id'] for k,h in team.items()])
        result.append(dict(memberCode=code,id='mt_'+cid,name=title,required='',boardLayout=[{'id':h['id']} for h in team.values()],
            counts=Counter(t for h in team.values() for t in h['traits']),carryItems=gear,builds=builds,pace=pace,
            avgPlace=round(avg,3),meta=dict(count=count,avg=avg,pick=pick),trend=trend,unitNames=list(names.values()),active=active,icons=[catalog[canon(k)][1] for k in keys]))
    if not result or not 0<data['updated']/1000<=time.time()+3600:
        raise ValueError('无有效阵容')
    return result

def load():
    try:
        data=read(CACHE)
        parse(data)
        return data
    except (OSError,ValueError,TypeError,KeyError,AttributeError,IndexError):
        return {}

def unavailable(data):
    if not data:return '请点击更新数据加载 MetaTFT'
    if time.time()-data['updated']/1000>86400:return '统计超过 24 小时，请更新数据'

def classify(prepared,data):
    for c in prepared:
        c['stage']['statsNote']='本地旧攻略，不参与当前统计'
        for k in ('meta','winRate','top4Rate','avgPlace'):c.pop(k,None)
    return ([] if unavailable(data) else sorted(parse(data),key=order)),prepared

def order(c,mode=0):
    r=c['meta']
    return ((r['avg'],-r['count'],-(r['pick'] or 0))[mode],r['avg'],c['id'])

def explore():
    endpoints=['units_unique','items_unique','unit_builds','total','traits','rank']
    with ThreadPoolExecutor(3) as pool:
        data=dict(zip(endpoints,pool.map(lambda k:get('tft-explorer-api/'+k),endpoints)))
    return aggregate(data)

def aggregate(data):
    out={'patch':'S19','lastUpdated':time.time(),'totalEntries':data['total'][0]['total_games'], 'units':{},'items':[],'builds':[],'traits':[],'rank':[]}
    for field in ('units_unique','items_unique'):
        groups=defaultdict(Counter)
        for r in data[field]:
            key,_,suffix=(r[field] or '').rpartition('-')
            key=canon(key)
            if key not in catalog or not suffix.isdigit():continue
            p=r['placement_count']; n=sum(p)
            if len(p)!=8 or n!=r['total_games'] or not n:continue
            score=sum(i*v for i,v in enumerate(p,1))
            groups[key].update(count=n,score=score,first=p[0],four=sum(p[:4]),starCount=n if suffix=='3' else 0,starScore=score if suffix=='3' else 0)
        for key,g in groups.items():
            n=g['count']; row=dict(count=n,place=g['score']/n,won=100*g['first']/n,top4=100*g['four']/n)
            if field=='units_unique':
                out['units'][key]=dict(row,starCount=g['starCount'],starPlace=g['starScore']/max(1,g['starCount']),topItems=[])
            else:out['items'].append(dict(row,itemId=key,topUsers=[]))
    by_item={r['itemId']:r for r in out['items']}
    for b in sorted(data['unit_builds'],key=lambda r:-r['total_games']):
        unit,_,gear=(b['unit_builds'] or '').partition('&');unit=canon(unit);ids=gear.split('|')
        if unit not in out['units'] or len(ids)!=3 or not all(k in catalog for k in ids):continue
        out['builds'].append([unit,ids,b['total_games'],b['avg_placement'],b['top4_percentage'],b['win_percentage']])
        if not out['units'][unit]['topItems']:out['units'][unit]['topItems']=ids
        for k in set(ids):
            if k in by_item and unit not in [p[0] for p in by_item[k]['topUsers']]:by_item[k]['topUsers'].append([unit,b['total_games']])
    for r in data['traits']:
        key,_,stage=(r['traits'] or '').rpartition('_')
        if key in traits and stage.isdigit():out['traits'].append([traits[key]['name'],stage,r['total_games'],r['avg_placement'],r['top4_percentage']])
    out['rank']=[[r['rank'],r['total_games']] for r in data['rank'] if r['rank']]
    if min(len(out['units']),len(out['items']))<50 or not out['builds'] or not out['totalEntries']:raise ValueError('统计不完整')
    return out
