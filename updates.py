"""Refresh S19 strategy snapshots without blocking the Qt event loop."""
import json
import metatft as meta
from datetime import datetime
from pathlib import Path
from threading import Thread
from urllib.request import urlopen
from PySide6.QtCore import QObject,Signal,Slot,QSaveFile,QIODevice

BASE='https://raw.githubusercontent.com/suyangwww/tft-assistant-data/main/data/'

def download(file):
    with urlopen(BASE+file,timeout=12) as response:
        data=response.read(12_000_001)
    if len(data)>12_000_000:raise ValueError('文件过大')
    return json.loads(data)

def validate(rows,units,items):
    def strings(seq):return isinstance(seq,list) and all(isinstance(x,str) and '<' not in x for x in seq)
    if not isinstance(rows,list) or not 1<=len(rows)<=500:raise ValueError('阵容数量异常')
    seen=set()
    for c in rows:
        if not strings([c[k] for k in 'id name source playstyle earlyTip positionTip unlockTip warning'.split()]):raise ValueError('攻略格式异常')
        if not c['id'] or c['id'] in seen or not c['name'] or c['tier'] not in ('S','A','B'):raise ValueError('阵容编号或评级异常')
        seen.add(c['id'])
        for k,limit in [('winRate',100),('top4Rate',100),('avgPlace',8)]:
            if type(c[k]) not in (float,int) or not 0<=c[k]<=limit:raise ValueError('统计异常')
        if not isinstance(c['sourceRanks'],dict) or not all(strings(c[k]) for k in ['keyTraits','levelTimeline','augmentTags']):raise ValueError('攻略字段异常')
        if not isinstance(c['boardLayout'],list) or not c['boardLayout']:raise ValueError('缺少棋盘')
        for x in c['boardLayout']:
            if x['id'] not in units or x['r'] not in range(4) or x['c'] not in range(7) or not isinstance(x.get('role',''),str):raise ValueError('棋盘数据不兼容')
        for k,gear in c['carryItems'].items():
            if k not in units or not strings(gear) or not set(gear)<=items:raise ValueError('装备数据不兼容')

def fetch(units,items):
    manifest=download('catalog_manifest.json')
    if manifest['metaUrl']!='data/s19_meta_comps.json' or manifest['schemaVersion']!=1:raise ValueError('赛季不兼容')
    updated=datetime.fromisoformat(manifest['updatedAt'].replace('Z','+00:00'))
    data=download('s19_meta_comps.json')
    rows=data['endgameComps']
    validate(rows,units,items)
    if len(rows)!=manifest['counts']['endgameComps']:raise ValueError('数据源正在发布')
    data['_published']=updated.timestamp()
    return data

def retain_retired(old, new):
    # Keep removed guides searchable, but never let them re-enter recommendations.
    if not old:return new
    present={c['id'] for c in new['endgameComps']}
    retired=[dict(c,_retired=True) for c in old['endgameComps'] if c['id'] not in present]
    return dict(new,endgameComps=new['endgameComps']+retired[:max(0,500-len(present))])


def save(path,data):
    f=QSaveFile(str(path));raw=json.dumps(data,ensure_ascii=False,indent=2).encode()
    if not f.open(QIODevice.WriteOnly) or f.write(raw)!=len(raw) or not f.commit():raise OSError(f.errorString())

class Updater(QObject):
    ready=Signal(object)
    def __init__(self,parent,units,items,apply,notify):
        super().__init__(parent)
        self.units,self.items,self.apply,self.notify=set(units),items,apply,notify
        self.stats=meta.load()
        self.busy=False
        self.ready.connect(self.finish)

    def start(self):
        if self.busy:return
        self.busy=True
        self.notify('正在同步 S19 阵容…',True)
        def run():
            result={}
            try:result['meta']=meta.fetch()
            except Exception:result['metaError']='MetaTFT 同步失败'
            try:self.ready.emit(result)
            except RuntimeError:pass
        Thread(target=run,daemon=True).start()

    @Slot(object)
    def finish(self,result):
        self.busy=False
        candidate=result.get('meta')
        note='同步失败，保留原统计时间'
        if candidate and candidate['updated']>=self.stats.get('updated',0):
            self.stats=candidate
            try:save(meta.CACHE,candidate)
            except OSError:note='统计已更新，本地缓存写入失败'
            else:note='MetaTFT 阵容已更新'
        self.apply(None,self.stats)
        self.notify(note,False)
