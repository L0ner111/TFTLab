"""Refresh S19 strategy snapshots without blocking the Qt event loop."""
import json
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

def save(path,data):
    f=QSaveFile(str(path));raw=json.dumps(data,ensure_ascii=False,indent=2).encode()
    if not f.open(QIODevice.WriteOnly) or f.write(raw)!=len(raw) or not f.commit():raise OSError(f.errorString())

class Updater(QObject):
    ready=Signal(object)
    def __init__(self,parent,units,items,apply,notify):
        super().__init__(parent)
        self.units,self.items,self.apply,self.notify=set(units),items,apply,notify
        self.busy=False
        self.ready.connect(self.finish)

    def start(self):
        if self.busy:return
        self.busy=True
        self.notify('正在同步 S19 阵容…',True)
        def run():
            try:result=fetch(self.units,self.items)
            except OSError:result='网络连接失败，请稍后重试'
            except Exception:result='数据校验失败，请稍后重试'
            try:self.ready.emit(result)
            except RuntimeError:pass  # window already closed
        Thread(target=run,daemon=True).start()

    @Slot(object)
    def finish(self,result):
        self.busy=False
        if isinstance(result,str):return self.notify(result+'，保留原数据',False)
        try:
            old=json.loads(Path('comps.json').read_text('utf-8-sig'))
            if old.get('_published',0)>result['_published']:return self.notify('远端数据较旧，保留原数据',False)
            changed=old['endgameComps']!=result['endgameComps']
            if changed:save('comps.previous.json',old)
            if changed or old.get('_published')!=result['_published']:save('comps.json',result)
        except (OSError,ValueError,KeyError):return self.notify('保存失败，请检查文件权限',False)
        self.apply(result)
        self.notify(('更新成功' if changed else '与数据源一致')+f" · {len(result['endgameComps'])} 套阵容",False)
