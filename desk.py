import os,sys
from pathlib import Path
os.chdir(Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent)
if sys.platform=='win32':
 import ctypes
 ctypes.windll.kernel32.CreateMutexW.restype=ctypes.c_void_p
 running_mutex=ctypes.windll.kernel32.CreateMutexW(None,False,'TFTLabRunning010')
import json,sys,re
from collections import Counter
from PySide6.QtWidgets import *
from PySide6.QtCore import Qt,QSettings
from PySide6.QtGui import QPixmap,QFont,QDesktopServices
from html import escape
read=lambda p:json.load(open(p+'.json',encoding='utf8'))
trait_reference=read('trait-reference')
emblem_icons={v['emblem']['name'].removesuffix('纹章'): Path('icons/s19/emblems') / (Path(v['emblem']['image']).stem+'.png') for v in trait_reference.values() if v.get('emblem')}
d=read('suyangwww'); snapshot=read('comps'); units={x['id']:x for x in d['champions']}; names={x['id']:x['name'] for x in d['champions']+d['items']}; ids={v:k for k,v in names.items()};tiers={v['emblem']['name'].removesuffix('纹章'):[int(t['min']) for t in v['tiers']] for v in trait_reference.values() if v.get('emblem')}
name=lambda k:names.get(k,k)
join=lambda a:' · '.join(map(name,a)) or '—'
board=lambda c:list(dict.fromkeys(x['id'] for x in c['boardLayout']))
cost=lambda a:sum(units.get(x,{}).get('cost',0) for x in a)
traits=lambda a:Counter(t for x in a for t in units.get(x,{}).get('traits',[]))
def section(t,v):return f'<h4 style="margin-top:22px;margin-bottom:10px;color:{skin.accent}">{t}</h4>{v or "暂缺"}'
import skin
import metatft as meta
import planner
from stages import prepare_lineup
from skin import badge
def layout(c,compact=False):
 if c.get("meta"):return ""
 dpr=(mini if compact else w).devicePixelRatioF()
 cells={(x['r'],x['c']):x for x in c['boardLayout']};rows=[]
 for i in range(4):
  row=[]
  for j in range(7):
   x=cells.get((i,j),{});k=x.get('id','');role={'carry':'主C','tank':'主坦'}.get(x.get('role'),'')
   if compact:
    rows.append((k,palette.get(units.get(k,{}).get('cost'),'#353d48'),role))
    continue
   row.append(skin.board_cell(k,palette.get(units.get(k,{}).get('cost'),'#353d48'),role,compact,dpr))
  if compact:continue
  rows.append(('&nbsp;'*6 if i%2 else '')+''.join(row))
 if compact:
  views[0].boardSource=skin.overlay_board(rows)
  return '<p><img src="tft:board" width="1" height="1"></p>'
 return '<p>'+'<br>'.join(rows)+'</p>'
hero_names={name(k):k for k in units if name(k)}
hero_pattern=re.compile('|'.join(map(re.escape,sorted(hero_names,key=len,reverse=True))))
def prose(text):
 return hero_pattern.sub(lambda m:colored(hero_names[m.group()]),escape(text or ''))
emblems={item['id']:item['name'].removesuffix('纹章') for item in d['items'] if item.get('kind')=='emblem'}
source_titles={source['id']:source.get('label',source['id']) for source in snapshot.get('sources',[])}

def prepare_comps(data):
 return [prepare_lineup(original,data,names,units,emblems,thresholds) for original in data['endgameComps']]

def stage_guide(c):
 phase=c['stage']; final=board(c)
 final_title=f"01　最终成型 · {len(final)} 人口" if phase['reviewed'] else '01　来源站位 · 阶段待复核'
 final_title+= ' · 建议补位' if phase['suggested'] else ''
 mid=prose(phase['midNote'])+'<br>'+' · '.join(colored(k) for k in phase['mid'])
 if phase['mid']:mid=f"{len(phase['mid'])} 人口示例　"+mid
 if phase['stable']:
  mid+='<p>原收录核心 / 稳血名单 · '+str(len(phase['stable']))+' 人<br>'+' · '.join(colored(k) for k in phase['stable'])+'</p>'
 mid+='<p>'+prose(phase['handoff'])+'</p>'
 if phase['mid']:
  kept=[k for k in phase['mid'] if k in final]; removed=[k for k in phase['mid'] if k not in final]; added=[k for k in final if k not in phase['mid']]
  for label,team in [('保留',kept),('逐步换下',removed),('逐步补入',added)]:
   if team:mid+='<br>'+label+'　'+' · '.join(colored(k) for k in team)
 if phase.get('unlockTeam'):
  unlock=phase['unlockTeam'];mid+='<p><b>史密奇解锁回合 · 9 人口</b><br>'+prose(unlock['note'])
  if unlock['team']:mid+='<br>'+' · '.join(colored(k) for k in unlock['team'])+'<br>可激活　'+prose(' · '.join(unlock['traits']))
  mid+='</p>'
 conditions='<br>'.join(colored(k)+'　'+prose(t) for k,t in phase['conditions'])
 code=escape(c.get('finalCode',''))
 code_html=('<a style="color:#cfab68" href="tftcode:final">复制本页最终阵容码</a><p><code>'+code+'</code></p>只包含本页最终名单，不含站位、装备、星级，也不会自动完成弈子解锁。') if code else ''
 if c.get('codeNote'):code_html+='<p>'+prose(c['codeNote'])+'</p>'
 if c.get('codeRemoved') or c.get('codeAdded'):
  code_html+='来源码移除　'+join(['akali' if k=='akali_td' else k for k in c.get('codeRemoved',[])])+'<br>当前加入　'+join(['akali' if k=='akali_td' else k for k in c.get('codeAdded',[])])
 return final_title,section('02　中期过渡与换人',mid)+section('03　过渡与终盘解锁条件',conditions or '本套无额外任务解锁条件。')+section('04　最终阵容码',code_html)

def guide(c,compact=False):
 if c.get('meta'):
  members=[skin.inline_icon(icon,units[hero]['cost'])+prose(n) for icon,n,hero in zip(c['icons'],c['unitNames'],board(c))]
  roster='<p style="margin-top:0">'+'　'.join(members)+'</p>'
  if c['memberCode']:
   roster+='<a style="color:#cfab68" href="tftcode:members">复制阵容码</a>'
  active='　'.join(f'{k} · 第{v}档' for k,v in c['active'].items())
  builds='<br>'.join(f'{prose(n)}　{skin.gear(eq)}　均排 {avg:.2f} · {num:,} 次' for n,eq,num,avg in c['builds'])
  trend='<br>'.join(f'{day}　均排 {avg:.2f}　选取率 {pick:.2%}' for day,avg,pick in reversed(c['trend']))
  return '<h2>'+prose(c['name'])+'</h2>'+skin.stats(c)+section('常见成员 · 非固定终盘',roster)+(section('常见羁绊',active) if active else '')+(section('阵容内常见三件套',builds) if builds else '')+(section('每日趋势',trend) if trend else '')+section('数据来源','MetaTFT · 排位 1100 · 阵容聚类 '+c['id'][3:])
 roles={x['id']:x.get('role') for x in c['boardLayout']}; lines=[];seen=Counter()
 for k,it in c['carryItems'].items():
  tank=roles.get(k)=='tank' or (roles.get(k)!='carry' and units.get(k,{}).get('role')=='tank');r='坦' if tank else 'C';seen[r]+=1;lines.append(('主' if seen[r]==1 else '副')+r+'　<b>'+colored(k)+'</b>　'+skin.gear(it))
 tags=dict(econ='经济',item='装备',combat='战力',reroll='刷新',emblem='纹章')
 final_title,phase_html=stage_guide(c)
 source_links=[]
 for key,entry in c.get('sourceRanks',{}).items():
  url=entry.get('url')
  if url:
   title=escape(source_titles.get(key,key))
   source_links.append(f'<a style="color:#cfab68" href="{escape(url, quote=True)}">{title} · 打开原文</a>')
 source_names='、'.join(escape(source_titles.get(key,key)) for key in c.get('sourceRanks',{}))
 source_html='<br>'.join(source_links) if source_links else '未记录可核对的原文网址：'+(source_names or escape(c.get('source','未注明')))
 return '<h2>'+prose(c['name'])+'</h2>'+skin.stats(c)+'<p><b>'+prose(c['stage']['statsNote'])+'</b></p>'+prose(c['playstyle'])+'　 /　'+'　'.join(badge(label) for label in c['labels'])+('<p>'+c['variant']+'</p>' if c['variant'] else '')+section(final_title,prose(c['stage']['finalNote'])+('　<a style="color:#cfab68" href="tftcode:final">复制最终阵容码</a>' if c['finalCode'] else '')+layout(c,compact)+' · '.join(colored(k) for k in board(c))+'<p>'+prose(c.get('positionTip','')))+phase_html+section('05　核心装备 · 主副按装备顺序与定位推断','<br>'.join(lines))+section('06　开局条件',prose(c.get('earlyTip','')))+section('强化方向',join(tags.get(x,x) for x in c['augmentTags']))+section('07　运营节奏',prose(' → '.join(c['levelTimeline']))+'<p>'+prose(c.get('unlockTip',''))+'</p>'+prose(c.get('warning','')))+section('来源网址（可点击核对）',source_html)

def routes(c,compact=False):
 a=set(board(c));eq=lambda z:{i for v in z['carryItems'].values() for i in v};out='';seen=set()
 for b in sorted(comps,key=lambda z:-len(a&set(board(z)))*3-len(eq(c)&eq(z))):
  u=set(board(b));delta=traits(u);delta.subtract(traits(a))
  if not u-a or not a-u or frozenset(u) in seen:continue
  seen.add(frozenset(u));out+=section(prose(b['name'])+'　/　新购约 '+str(cost(u-a))+' 金','保留　'+' · '.join(colored(k) for k in sorted(a&u))+'<br>换下　'+' · '.join(colored(k) for k in sorted(a-u))+'<br>加入　'+' · '.join(colored(k) for k in sorted(u-a))+'<br>可继承（需可拆）　'+join(sorted(eq(c)&eq(b)))+'<br>羁绊计数　'+' '.join(badge(f'{k} {v:+}', '#57ca97' if v>0 else '#ef7b83') for k,v in delta.items() if v)+layout(b,compact))
  if len(seen)==3:break
 return '从 '+prose(c['name'])+' 转型 · 按共用棋子与装备推算，按一星购买，不抵卖卡。'+out

thresholds=dict(tiers)
for key,title in [('edm','电子舞曲'),('gu-feng','国风'),('r-b','R&B'),('collab','合奏'),('encore','安可'),('trickshot','花式射手')]:
 thresholds[title]=[int(level['min']) for level in trait_reference[key]['tiers']]
meta_data=meta.load()
current,archive_comps=meta.classify(prepare_comps(snapshot),meta_data)
comps=[c for c in current if not c['required']]
conditional_comps=[c for c in current if c['required']]
team_buffs={'心之钢','大触打击乐','爵士乐','R&B','法师','护卫','编舞师','主唱','天才','迅击鼓手'}

hero_augments={
 '救生员值班中':('雷克顿','转为物理战士，友军遇险时跳入战场'),
 '他是电 他是光':('凯南','转为魔法刺客，击杀永久提升技能伤害'),
 '我又蹦又唱':('莉莉娅','转为魔法战士，造成叠加持续伤害'),
 '爆梗重拳':('瑟提','转为物理战士，获得处决能力'),
 '狂斧渐强音':('奥拉夫','转为远程射手，技能随施放次数成长'),
 '齿痕':('伊莉丝','转为魔法刺客，击杀后可再次啃咬'),
 '举高点，提伯斯！我看不到舞台':('安妮','骑上提伯斯，转为魔法术师'),
}
trait_augments={
 '一枝独秀':('心之钢','提高本命弈子的羁绊收益'),
 '叫嚣着狂乱的极致':('K/DA','为成员提供临时装备和生命值'),
 '各绽异彩，光芒万丈':('离子火花','收集粉丝礼物，永久提高攻击力和法强'),
 '声浪高涨，心跳合拍':('离子火花','成员消耗法力后获得护盾'),
 '夜空正被点亮':('离子火花','周期性造成百分比生命值伤害'),
 '风暴聚集':('五杀乐队','处决敌人后永久增加生命值'),
 '化痛苦为激情':('真实伤害','A 面叠加属性，B 面提供经济'),
 '在剧院中永生':('古典乐','阵亡弈子变成雕像'),
 '刷新.exe':('高能流行','根据热度获得免费刷新'),
 '寄灭绝于偶像':('摇滚恶魔','强化地狱偶像的成长能力'),
 '赶海':('海之歌','通过乐器强化获取战利品'),
 '丶掷骰犭王人灬':('非主流','击杀有机会掉落战利品'),
 '洗耳恭听':('爵士乐','提升羁绊属性收益'),
 '千刀万剐':('迅击鼓手','累计攻击次数获得奖励'),
 '股东大会':('经纪人','增加经纪人格及收益'),
 '生涯规划':('经纪人','获得额外经济和蒙多'),
 '生涯规划+':('经纪人','后期获得额外经济和蒙多'),
}
tours={
 '心之钢':(7,'激活 7 心之钢，完成伤害、承伤和治疗任务'),
 '离子火花':(10,'收集 10 个不同签名，登场 10 离子火花'),
 'K/DA':(None,'登场的 K/DA 弈子合计达到 21 星'),
 '五杀乐队':(7,'激活 7 五杀乐队，完成五杀及 55 次击杀任务，升至 10 级'),
 '真实伤害':(5,'激活 5 真实伤害，按指定胜负顺序完成对局'),
}
special_augments={**hero_augments,**trait_augments,
 **{'棱彩巡演：'+t:(t,task) for t,(_,task) in tours.items()}}

def augment_tip(c):
 title=skin.augment.currentText()
 if title not in special_augments:return ''
 focus,effect=special_augments[title]
 if title in hero_augments:
  stage='' if title=='救生员值班中' else '2-1　'
  return section(title,f'{stage}{colored(hero_names[focus])}　{effect}')
 members=[k for k in board(c) if focus in units.get(k,{}).get('traits',[])]
 level=stages(c['counts'])[focus]
 tip=f'{effect}<br>{level} {focus}　'+join(members)
 if title.startswith('棱彩巡演：'):
  goal=tours[focus][0]
  tip+=f'<br>参考阵容有 {len(members)} 名原生成员'
  if goal:tip+=f'，距离目标还差 {max(0,goal-c['counts'][focus])} 个羁绊计数'
  else:tip+='，请按场上实际星级核对进度'
 if title=='寄灭绝于偶像':
  tip+='<br>开局用强化赠送的韦鲁斯、奥拉夫和卡蜜尔开 3 摇滚恶魔，尽早让地狱偶像和摇滚恶魔参与击杀，永久提升偶像的生命值、物理和法术加成。'
  if level>=7:tip+='<br>中期补斯维因开 4，再补薇恩或洛克开 5，后期集齐七名成员开 7。'
 return section(title,tip)

def stages(counts):
 return {t:max((v for v in levels if counts[t]>=v),default=0) for t,levels in thresholds.items()}

def synergy_score(counts,cores):
 # 全队收益按首次激活计分，核心成员额外收益按实际跨档计分。
 total=0
 for trait in team_buffs | cores:
  depth=sum(counts[trait]>=v for v in thresholds[trait])
  if not depth:continue
  if trait in team_buffs:total+=5
  if trait in cores and trait!='爵士乐':total+=6*(depth-1)
 return total

def active(k,c):return [t for t in units[k]['traits'] if t in thresholds and c[t]>=min(thresholds[t])]
def deputies(pool,c,t):
 high=[k for k in pool-{c,t} if units[k]['cost'] in (4,5)]
 return [(x,y) for x in high if units[x]['role'] in ('back','fighter') for y in high if units[y]['role']=='tank']

def secondary(team,c,t):
 counts=traits(team)
 return max(deputies(team,c,t),key=lambda pair:(sum(len(active(k,counts))*3+units[k]['cost'] for k in pair),pair))

def solve(text,n,locks,bans,equip,five,shop=None,previous=frozenset()):
 split=lambda t:[x for x in re.split('[，、, ]+',t.strip()) if x];em=Counter()
 for x in split(text):
  k,qty=re.fullmatch(r'([^×*\d]+)(?:[×*]?(\d+))?',x).groups();k=k.removesuffix('纹章');q=int(qty or 1)
  if k not in tiers or not 1<=q<=30:raise ValueError('检查纹章名或数量：'+x)
  em[k]+=q
 if not em:raise ValueError('请选择纹章')
 pool={k for k,v in units.items() if 1<=v['cost']<= (3 if n==6 else 5 if five and n not in (7,8) else 4)}
 def parse(t,valid):
  if any(ids.get(x) not in valid for x in split(t)):raise ValueError('名称不在资料库：'+t)
  return {ids[x] for x in split(t)}
 keep=parse(locks,units);pool-=parse(bans,units);gear=parse(equip,{i['id'] for i in d['items']})
 if shop:
  if shop not in units or units[shop]['cost'] not in (4,5):raise ValueError('请选择四费或五费英雄')
  if shop in parse(bans,units):raise ValueError('商店英雄已禁用，请先修改禁用条件')
  pool.add(shop)
  keep.add(shop)
 ones={k for k in pool if units[k]['cost']==1}
 twos={k for k in pool if units[k]['cost']==2}
 cheap=ones|twos
 if n>=8:
  limit=3 if n==8 else 2
  if len(keep&ones)>1 or len(keep&twos)>2 or len(keep&cheap)>limit:
   raise ValueError(f'{n} 人口保留超限，一费最多 1 张，二费最多 2 张，合计最多 {limit} 张')
  if len(pool-cheap)+min(limit,min(1,len(ones))+min(2,len(twos)))<n:
   raise ValueError('低费名额受限，请减少三费及以上英雄的禁用')
 if n==6 and any(units[k]["cost"]>=4 for k in keep-{shop}):raise ValueError("6 人口不能锁定四费或五费卡")
 if n in (7,8) and any(units[k]['cost']==5 for k in keep-{shop}):raise ValueError('7、8 人口不能锁定五费卡，请移除或升至 9 人口')
 if len(pool)<n:raise ValueError('可用英雄不足，请减少禁用')
 if n==10 and not five:raise ValueError('10 人口需要五费主C和主坦，请勾选允许五费卡')
 if not keep<=pool or len(keep)>n:raise ValueError('锁定与费用、禁用或人口冲突')
 pref=Counter(k for c in comps for k,v in c['carryItems'].items() if gear.intersection(v));res=[]
 low,high={6:(2,3),7:(2,3),8:(3,4),9:(4,5),10:(5,5)}.get(n,(1,5))
 eligible=[k for k in pool if low<=units[k]['cost']<=high]
 carries=[k for k in eligible if units[k]['role'] in ('back','fighter')]
 tanks=[k for k in eligible if units[k]['role']=='tank']
 pairs=[(c,t) for c in carries for t in tanks if len(keep|{c,t})<=n]
 if n==8 and pairs:
  best_cost=max(map(cost,pairs))
  pairs=[pair for pair in pairs if cost(pair)==best_cost]
 if n==10:
  viable={(c,t):[(x,y) for x,y in deputies(pool,c,t) if len(keep|{c,t,x,y})<=10] for c,t in pairs}
  pairs=[pair for pair in pairs if viable[pair]]
  if not pairs:raise ValueError('无法同时安排五费主C、主坦及四至五费副C、副坦，请放宽保留或禁用')
 if not pairs:raise ValueError(f'无法安排 {low}–{high} 费主C与主坦，请放宽保留或禁用条件')
 fives={k for k in pool if units[k]['cost']==5}
 usage=Counter(k for z in comps for k in z['carryItems'])
 for base,forced in [(b,None) for b in [None]+comps]+[(None,k) for k in sorted(carries) if any(t in em for t in units[k]['traits']) and any(c==k for c,t in pairs)]:
  template=set(board(base)) if base else set();a=set(keep)
  def fit(k):
   return (4*(k in previous)+3*(k in template)+min(pref[k],3)+min(usage[k],5)*.4+units[k]['cost']*.5
           +2*sum(t in em for t in units[k]['traits'])+2*(k in keep))
  weights={k:fit(k) for k in eligible}
  def pair_score(pair):
   c,t=pair
   return (weights[c]+weights[t]+(units[c]['role']=='back')+4*(n==9 and bool(fives.intersection(pair))),c,t)
  carry,tank=max((pair for pair in pairs if not forced or pair[0]==forced),key=pair_score);a.update((carry,tank))
  if n==10:
   a.update(max(viable[carry,tank],key=lambda pair:(sum(fit(k) for k in pair),pair)))
  if n==9 and fives and not a&fives and len(a)<n:a.add(max(fives,key=lambda k:(fit(k),k)))
  core_traits=set(units[carry]['traits']).intersection(thresholds)
  cores=core_traits.union(set(units[tank]['traits']).intersection(thresholds))
  while len(a)<n:
   counts=traits(a)+em
   def gain(k):return (6*(k in template)+sum(1+(t in em)*2+(counts[t]+1 in tiers.get(t,[]))*3 for t in units[k]['traits'])+min(pref[k],3)-units[k]['cost']*.25,k)
   def priority(k):
    bonus=sum(7 if t in units[carry]['traits'] else 3 for t in units[k]['traits'] if t in thresholds and counts[t]+1==min(thresholds[t]) and (t in units[carry]['traits'] or t in units[tank]['traits']))
    if n==8:
     for trait in core_traits.intersection(units[k]['traits']):
      levels=thresholds[trait]
      if counts[trait]<min(levels):bonus+=14
      elif len(core_traits)<3 and counts[trait]<max(levels):
       bonus+=6+5*(counts[trait]+1 in levels)
    for trait in units[k]['traits']:
     levels=thresholds.get(trait,[])
     if not levels:continue
     if trait in team_buffs and counts[trait]+1==min(levels):bonus+=5
     if trait in cores and trait!='爵士乐' and min(levels)<=counts[trait]<max(levels):
      bonus+=2+5*(counts[trait]+1 in levels)
    return gain(k)[0]+bonus+6*(k in previous),k
   candidates=pool-a
   if n>=8:
    if a&ones:candidates-=ones
    if len(a&twos)>=2:candidates-=twos
    if len(a&cheap)>=limit:candidates-=cheap
   a.add(max(candidates,key=priority))
  counts=traits(a);slots=Counter();notes=[]
  for t,q in em.items():
   choices=sorted((k for k in a if t not in units[k]['traits'] and slots[k]<3),key=lambda k:(k in (carry,tank),pref[k],slots[k],k));old=counts[t];goal=max([old]+[v for v in tiers[t] if old<v<=old+min(q,len(choices))]);take=choices[:goal-old];slots.update(take);counts[t]=goal;notes.append((take,f'{t} {old} → {goal}　'+join(take)+(f'　留存 {q-len(take)}（无法再跨档）' if q>len(take) else '')))
  power=sum(sum(v<=counts[t] for v in vs) for t,vs in tiers.items());score=power*3+0.18*len(a&template)+4*sum(min(q,max(0,max([0]+[v for v in tiers[t] if v<=counts[t]])-traits(a)[t])) for t,q in em.items())+sum(min(pref[k],3) for k in a)-cost(a)*.16
  score+=9*min(2,len(active(carry,counts)))+4*min(2,len(active(tank,counts)))+2*sum(t in em for t in active(carry,counts))
  if n==8:
   covered=active(carry,counts)
   score-=18*len(core_traits.difference(covered))
   if len(core_traits)<3:
    score+=8*sum(counts[t]>=level for t in covered for level in thresholds[t] if level>min(thresholds[t]))
  score+=synergy_score(counts,cores)+7*len(previous&a)
  res.append((score,power,-cost(a),a,notes,base,carry,tank))
 out=''
 for label,i in [('综合候选',0),('羁绊优先',1),('低费优先',2)]:
  _,_,_,a,notes,b,carry,tank=max(res,key=lambda x:(x[i],x[0]));out+=section(label+'　'+str(cost(a))+' 金 · '+(b['name'] if b else '自由构筑'),join(sorted(a))+'<p>'+'<br>'.join(note for _,note in notes)+'</p>')
 return out,res
app=QApplication([])
app.setStyle('Fusion')
ui_font=QFont('Microsoft YaHei UI')
ui_font.setPixelSize(15)
ui_font.setStyleStrategy(QFont.PreferAntialias | QFont.NoSubpixelAntialias)
ui_font.setHintingPreference(QFont.PreferNoHinting)
app.setFont(ui_font)
settings=QSettings(str(Path('build/test-settings.ini').resolve()),QSettings.IniFormat) if {'--test','--preview','--test-lineups'}.intersection(sys.argv) else QSettings('TFTLab','Desk');w=QWidget();w.setWindowTitle('TFTLab   /   S19');w.resize(1160,780);root=QVBoxLayout(w);root.setContentsMargins(20,16,20,18);bar=QHBoxLayout();root.addLayout(bar);title=QLabel('TFTLab   /   S19');title.setStyleSheet('font:bold 21px Microsoft YaHei;color:#86e2cd');bar.addWidget(title);bar.addStretch()
app.setStyleSheet('QWidget{background:#101722;color:#e3ecfa;font:14px Microsoft YaHei} QPushButton,QLineEdit,QComboBox,QSpinBox{background:#223248;padding:8px;border:1px solid #32455b;border-radius:7px} QPushButton:hover,QPushButton:checked{background:#205451;color:#91f6dd} QTextBrowser,QTableWidget{background:#151f2e;border:1px solid #263749;border-radius:10px;padding:8px;selection-background-color:#255453} QHeaderView::section{background:#192738;color:#99aec7;border:none;padding:7px} QSplitter::handle{width:12px} QScrollBar:vertical{width:9px;background:#151f2e} QScrollBar::handle:vertical{background:#405570;border-radius:4px}')
stack=QStackedWidget();group=QButtonGroup(w)
for i,t in enumerate(['阵容榜','纹章计算器','转阵指南','设置']):
 b=QPushButton(t);b.setCheckable(True);bar.addWidget(b);group.addButton(b,i);b.clicked.connect(lambda _,i=i:stack.setCurrentIndex(i))
group.button(0).setChecked(True);root.addWidget(stack);sp=QSplitter();stack.addWidget(sp);left=QWidget();col=QVBoxLayout(left);sp.addWidget(left);search=QLineEdit();search.setPlaceholderText('搜索阵容、英雄或羁绊');col.addWidget(search);table=QTableWidget(0,5);col.addWidget(table);table.setHorizontalHeaderLabels(['节奏','阵容','样本','选取%','均排']);table.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch);table.verticalHeader().hide();table.setShowGrid(False);table.setSelectionBehavior(QAbstractItemView.SelectRows);table.setEditTriggers(QAbstractItemView.NoEditTriggers)
for i in [0,2,3,4]:table.setColumnWidth(i,67)
detail=QTextBrowser();sp.addWidget(detail);sp.setSizes([560,540]);rankInfo=QLabel();col.addWidget(rankInfo)
calc=QWidget();stack.addWidget(calc);host=QVBoxLayout(calc)
panel=QStackedWidget();host.addWidget(panel);picker=QWidget();panel.addWidget(picker);box=QVBoxLayout(picker)
head=QHBoxLayout();box.addLayout(head);head.addWidget(QLabel('目标人口'));pop=QSpinBox();pop.setRange(5,10);pop.setValue(8);head.addWidget(pop);head.addStretch();adv=QPushButton('更多条件');adv.setCheckable(True);head.addWidget(adv);reset=QPushButton('清空');head.addWidget(reset)
extra=QWidget();form=QFormLayout(extra);box.addWidget(extra);extra.hide();adv.toggled.connect(extra.setVisible);edits=[]
for label in ['已有装备','保留英雄','禁用英雄']:
 e=QLineEdit();e.setPlaceholderText('完整名称，逗号分隔');form.addRow(label,e);edits.append(e)
five=QCheckBox('允许五费卡');five.setChecked(True);form.addRow(five)
def five_state(n):
 five.setEnabled(n not in (6,7,8));five.setText('7、8 人口禁用五费卡' if not five.isEnabled() else '允许五费卡')
 five.setVisible(five.isEnabled())
pop.valueChanged.connect(five_state);five_state(pop.value())
scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.NoFrame);cards=QWidget();grid=QGridLayout(cards);grid.setContentsMargins(0,0,0,0);scroll.setWidget(cards);box.addWidget(scroll,1)
selected=Counter();tiles={};summary=QLabel();summary.setWordWrap(True);box.addWidget(summary);run=QPushButton('确定 · 查看推荐方案');box.addWidget(run);run.setStyleSheet('QPushButton{background:#823f2a;font-weight:bold} QPushButton:disabled{background:#243044;color:#8896aa}')
def adjust(t=None,delta=0):
 if t:selected[t]=max(0,min(30,selected[t]+delta))
 else:selected.clear()
 for k,(tile,label,minus,plus) in tiles.items():
  n=selected[k];label.setText(str(n));minus.setEnabled(n>0);plus.setEnabled(n<30);tile.setProperty('chosen',bool(n));tile.style().unpolish(tile);tile.style().polish(tile);tile.update()
 summary.setText('已选 '+str(sum(selected.values()))+' 枚\u3000'+ '  '.join(f'{k}×{v}' for k,v in selected.items() if v));run.setEnabled(any(selected.values()));skin.sync()
for i,t in enumerate(sorted(tiers)):
 tile=QFrame();tile.setObjectName('tile');v=QVBoxLayout(tile);v.setContentsMargins(6,6,6,6)
 icon=QLabel(alignment=Qt.AlignCenter)
 icon.setPixmap(skin.framed(str(emblem_icons[t])).scaled(40,40,Qt.KeepAspectRatio,Qt.SmoothTransformation))
 v.addWidget(icon)
 v.addWidget(QLabel(t,alignment=Qt.AlignCenter));line=QHBoxLayout();v.addLayout(line);minus=QPushButton('−');plus=QPushButton('+');number=QLabel('0',alignment=Qt.AlignCenter)
 for button,direction in [(minus,-1),(plus,1)]:
  button.setFixedSize(30,28);button.clicked.connect(lambda _,t=t,d=direction:adjust(t,d))
 line.addWidget(minus);line.addWidget(number);line.addWidget(plus);tiles[t]=(tile,number,minus,plus);grid.addWidget(tile,i//6,i%6)
adjust();reset.clicked.connect(lambda:adjust());result=QWidget();panel.addWidget(result);rv=QVBoxLayout(result);report=QTextBrowser();rv.addWidget(report);back=QPushButton('← 修改纹章');rv.addWidget(back);back.clicked.connect(lambda:panel.setCurrentIndex(0))
def copy_recommended_code(url):
 if url.scheme()!='tftcode':return
 code=url.path()
 if planner.decode(code):
  app.clipboard().setText(code)
  QToolTip.showText(report.mapToGlobal(report.rect().center()),'已复制阵容码',report)

report.setOpenLinks(False)
report.anchorClicked.connect(copy_recommended_code)
palette=skin.COST_COLORS
def colored(k):
 if k not in units or units[k]["cost"] not in palette:return escape(name(k))
 return badge(name(k),palette[units[k]["cost"]])
def recommended_items(hero,base,team):
 options=[c for c in comps if c['carryItems'].get(hero)]
 if options:
  match=max(options,key=lambda c:(c is base,len(team.intersection(board(c))),len(c['carryItems'][hero])))
  return match['carryItems'][hero]
 unit=units[hero]
 if unit['role']=='tank':return ['gargoyle','warmog','spirit_visage']
 desc=unit.get('ability',{}).get('desc','')
 if desc.count('scaleAP')>desc.count('scaleAD'):
  return ['shojin','jeweled_gauntlet','rabadon'] if unit['range']>1 else ['hand_of_justice','jeweled_gauntlet','titans_resolve']
 if unit['role']=='fighter':return ['bloodthirster','steraks','titans_resolve']
 return ['infinity_edge','last_whisper','giant_slayer']

shop_row=QHBoxLayout()
rv.insertLayout(1,shop_row)
shop_card=skin.ModernComboBox()
shop_card.enableHeroColors()
shop_card.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
shop_card.setMinimumContentsLength(6)
shop_row.addWidget(shop_card,1)
preview=QPushButton('试换')
restore=QPushButton('原阵容')
shop_row.addWidget(preview)
shop_row.addWidget(restore)
original_team=set()
original_stages={}

def calculate(shop=None):
 g,k,b=[e.text() for e in edits];n=pop.value();text=','.join(f'{t}×{q}' for t,q in selected.items() if q)
 try:
  _,options=solve(text,n,k,b,g,five.isChecked(),shop,original_team if shop else set());pages=[];seen=set();teams=[]
  for _,_,_,a,notes,base,carry,tank in sorted(options,key=lambda x:-x[0]):
   if carry in seen or a in teams:continue
   seen.add(carry);teams.append(a);final=traits(a)
   for _,note in notes:
    t,_,_,num,*rest=note.split();final[t]=int(num)
   def why(k):
    on=active(k,final);missing=[t for t in units[k]['traits'] if t in thresholds and t not in on]
    return colored(k)+'：'+join(f'{final[t]} {t}' for t in on)+''.join(f'　{t} 差 {min(thresholds[t])-final[t]} 名' for t in missing)
   pretty=[]
   for _,note in notes:
    emblem=emblem_icons[note.split()[0]].relative_to('icons').with_suffix('').as_posix()
    for k in sorted(a,key=lambda k:-len(name(k))):note=note.replace(name(k),colored(k))
    pretty.append(skin.inline_icon(emblem)+note)
   roles=[('主C',carry),('主坦',tank)]
   others=a-{carry,tank}
   if n==10:
    x,y=secondary(a,carry,tank)
    roles.extend([('副C',x),('副坦',y)])
   else:
    for title,is_tank in [('副C',False),('副坦',True)]:
     candidates=[k for k in others if (units[k]['role']=='tank')==is_tank]
     if candidates:
      hero=max(candidates,key=lambda k:(units[k]['cost'],len(active(k,final)),k))
      roles.append((title,hero))
   other=a-{hero for _,hero in roles}
   equipped=Counter(hero for holders,_ in notes for hero in holders)
   rows=[]
   for title,hero in roles:
    free=3-equipped[hero]
    kit=recommended_items(hero,base,a)[:free]
    if equipped[hero]:kit=[item for item in kit if item!='thiefs_gloves']
    equipment=skin.gear(kit) if kit else '装备位已由纹章占用' if not free else '保留剩余装备位'
    rows.append(f"<b>{title}　{colored(hero)} · {units[hero]['cost']}费</b><br>{equipment}")
   current=stages(final)
   buffs=join(sorted(t for t in team_buffs if current[t]))
   changes=''
   if shop:
    delta=' · '.join(f'{t} {original_stages[t]}→{v}' for t,v in current.items() if v!=original_stages[t])
    changes=section('对比原首选','换上 '+' · '.join(map(colored,sorted(a-original_team)))+'<br>换下 '+' · '.join(map(colored,sorted(original_team-a)))+'<br>羁绊档位 '+(delta or '无变化'))
   elif not pages:
    original_team.clear()
    original_team.update(a)
    original_stages.update(current)
    shop_card.clear()
    for hero in sorted(units,key=lambda h:(-units[h]['cost'],name(h))):
     if units[hero]['cost'] in (4,5) and hero not in a:
      shop_card.addHero(f"{units[hero]['cost']}费 {name(hero)}",hero)
   lineup_code=planner.encode(sorted(a))
   copy_link=f'　<a style="color:{skin.accent}" href="tftcode:{lineup_code}">复制阵容码</a>' if lineup_code else ''
   pages.append(changes+f'<h2>{n} 人口 · 自适应推荐</h2>'+('自由构筑' if not base else '参考 '+prose(base['name']))+f' / 一星总价 {cost(a)} 金'+copy_link+section('核心定位与推荐装备','<br>'.join(rows))+section('全队增益',buffs)+section('核心原生羁绊 · 按分配后计数',why(carry)+'<br>'+why(tank))+section('其余英雄',' · '.join(colored(x) for x in sorted(other,key=lambda x:(units[x]['cost'],x))))+section('纹章分配 · 原生 → 分配后','<br>'.join(pretty))+section('原生羁绊计数',' '.join(badge(f'{t} {q}') for t,q in traits(a).most_common()))+'<p>模拟参考 · 未校验特殊解锁及已穿装备槽。</p>')
   if len(pages)==3:break
  skin.show_report('<hr>'.join('<h3>'+('首选' if not i else f'备选 {i}')+'</h3>'+v for i,v in enumerate(pages)));report.verticalScrollBar().setValue(0);panel.setCurrentIndex(1)
  restore.setEnabled(bool(shop))
 except (ValueError,AttributeError) as e:
  if shop:QMessageBox.information(result,'无法试换',str(e))
  else:summary.setText(str(e))
run.clicked.connect(lambda:calculate())
preview.clicked.connect(lambda:calculate(shop_card.currentData()))
restore.clicked.connect(lambda:calculate())
transfer=QTextBrowser();stack.addWidget(transfer);config=QWidget();stack.addWidget(config);opts=QFormLayout(config);opacity=QSpinBox();opacity.setRange(55,100);opacity.setValue(int(settings.value('opacity',96)));opts.addRow('悬浮窗不透明度 %',opacity);opts.addRow(QLabel('手动进入置顶资料窗，拖动标题栏移动。手动模拟，不读取游戏。'))
mini=QWidget(None,Qt.Window|Qt.WindowStaysOnTopHint);mini.setWindowTitle('TFTLab · 随身攻略');ml=QVBoxLayout(mini);fold=QPushButton('收起');ml.addWidget(fold);tabs=QTabWidget();ml.addWidget(tabs);views=[QTextBrowser(),QTextBrowser()];tabs.addTab(views[0],'阵容');tabs.addTab(views[1],'转阵');mini.resize(480,610)
def toggle():
 visible=mini.isVisible()
 if visible:mini.hide()
 collapse=not tabs.isHidden()
 tabs.setVisible(not collapse)
 fold.setText('展开攻略' if collapse else '收起')
 resizeMini()
 ml.activate()
 if visible:mini.show()
fold.clicked.connect(toggle);pin=QPushButton('置顶攻略 ↗');bar.addWidget(pin);opacity.valueChanged.connect(lambda v:(settings.setValue('opacity',v),mini.setWindowOpacity(v/100)));mini.setWindowOpacity(opacity.value()/100)
floating=QWidget();small=QVBoxLayout(floating);small.setContentsMargins(0,0,0,0);tabs.addTab(floating,'纹章计算器');pin.setText('打开悬浮窗 ↗')
notice=QPushButton('计算器在悬浮窗中 · 点击移回');host.addWidget(notice);notice.hide()
def dock(toMini):
 (small if toMini else host).addWidget(panel);notice.setVisible(toMini);panel.show();cols=2 if toMini else 6
 for i,(tile,*_) in enumerate(tiles.values()):grid.addWidget(tile,i//cols,i%cols)
def openMini():
 dock(True);tabs.setCurrentIndex(2 if stack.currentIndex()==1 else 1 if stack.currentIndex()==2 else 0);mini.show();mini.raise_()
 if tabs.isHidden():toggle()
def closeMini(event):
 dock(False);event.accept()
mini.closeEvent=closeMini;notice.clicked.connect(mini.close);pin.clicked.connect(openMini)
def select(i,*_):
 if i<0:return
 c=shown[i];settings.setValue('comp',c['id'])
 tip=augment_tip(c)
 detail.setHtml(tip+guide(c));transfer.setHtml(routes(c))
 views[0].setHtml(tip+guide(c,True));skin.fit_board(views[0]);views[1].setHtml(routes(c,True));mini.setWindowTitle('TFTLab · '+c['name'])
def fill(q=''):
 global shown
 shown=skin.ranked(comps,q,board,join);table.setRowCount(0);table.setRowCount(len(shown));idx=0
 for i,c in enumerate(shown):
  if not skin.augment.currentIndex() and not skin.rank_card.currentIndex() and c['id']==settings.value('comp'):idx=i
  for j,v in enumerate([skin.grade(c),c['name'],c.get('meta',{}).get('count','—'),skin.pick(c),c.get('avgPlace','—')]):
   cell=QTableWidgetItem(str(v));cell.setToolTip(c['name']+'\n'+skin.stats(c));table.setItem(i,j,cell)
   if not j:cell.setForeground(Qt.GlobalColor.cyan if v=='S' else Qt.GlobalColor.lightGray)
 if shown:table.setCurrentCell(idx,1)
 else:
  detail.setPlainText((meta.unavailable(meta_data) or '没有符合当前版本和筛选条件的阵容')+'。可切换到「本地旧攻略」查阅旧攻略。')
  for browser in (transfer,*views):browser.clear()
def copy_final_code(url):
 members=url.toString()=='tftcode:members'
 if members or url.toString()=='tftcode:final':
  if 0<=table.currentRow()<len(shown):
   code=shown[table.currentRow()].get('memberCode' if members else 'finalCode','')
   if code:
    app.clipboard().setText(code)
    QToolTip.showText(w.mapToGlobal(w.rect().center()),'已复制常见成员阵容码' if members else '已复制本页最终阵容码',w)
  return
 if url.scheme() in ('http','https'):QDesktopServices.openUrl(url)

for browser in (detail,views[0]):
 browser.setOpenLinks(False);browser.anchorClicked.connect(copy_final_code)
table.currentCellChanged.connect(select);skin.install(globals());search.textChanged.connect(lambda:skin.refresh());skin.refresh();w.show()
if '--test-lineups' in sys.argv:
 app.processEvents()
 assert comps and len(archive_comps)==57
 for c in comps:
  assert set(c['carryItems'])<=set(board(c))<=units.keys()
  for compact in (False,True):
   html=guide(c,compact)
   assert ('tftcode:members' in html)==bool(c['memberCode'])
   assert 'MetaTFT' in html and not any(k in html for k in ('前四率','胜率','精确站位','中期过渡'))
 for mode in range(3):
  skin.sorter.setCurrentIndex(mode)
  assert shown==sorted(comps,key=lambda c:meta.order(c,mode))[:10]
  assert 'MetaTFT' in detail.toPlainText() and 'MetaTFT' in views[0].toPlainText()
 skin.scope.setCurrentIndex(1);assert all(not c.get('meta') for c in shown)
 skin.scope.setCurrentIndex(0);old=meta_data
 w.applyLineupData(snapshot,{});assert not comps and not shown
 w.applyLineupData(snapshot,old);assert comps and shown
 print('MetaTFT UI OK',len(comps),len(archive_comps))
 w.hide();mini.hide();app.quit();sys.exit(0)
if '--preview' in sys.argv:
 w.resize(1600,1000);app.processEvents();w.grab().save('dashboard.png');stack.setCurrentIndex(0);app.processEvents();w.grab().save('ranking.png');openMini();app.processEvents();mini.grab().save('overlay.png');sys.exit()
if '--test' in sys.argv:
 for idx,term in [(7,'kst'),(8,'石像鬼')]:
  stack.setCurrentIndex(idx)
  stats_page=stack.currentWidget()
  assert stats_page.table.rowCount()>=70
  stats_page.search.setText(term)
  assert stats_page.rows and ('奎桑提' if idx==7 else term) in stats_page.rows[0][0]
  dialog=stats_page.open_detail(0)
  assert '热门三件套' in dialog.findChild(QTextBrowser).toPlainText()
  stats_page.show_stats('overview').accept()
  dialog.accept()
  assert stats_page.search.text()==term
  stats_page.search.clear()
  stats_page.toggle.click()
  for category in range(stats_page.category.count()):
   stats_page.category.setCurrentIndex(category)
   stats_page.sort(2)
   assert stats_page.rows and stats_page.bars[0][0].text()
  stats_page.category.setCurrentIndex(0)
  stats_page.toggle.click()
 stack.setCurrentIndex(0)
 for c in comps:
  assert 'MetaTFT' in guide(c)
  routes(c)
 for c in archive_comps:
  page=guide(c);routes(c)
  for compact in (False,True):
   rendered=guide(c,compact)
   assert '中期过渡与换人' in rendered
   if c['stage']['reviewed']:
    assert f"最终成型 · {len(board(c))} 人口" in rendered
    assert c['finalCode'] and rendered.count('<code>'+escape(c['finalCode'])+'</code>')==1
    assert all(colored(k) in rendered for k in c['stage']['mid'])
  for k in board(c)+list(c['carryItems']):
   if k in units:assert colored(k) in page,k
 for level,lo,hi,allow in [(6,2,3,True),(7,2,3,True),(8,4,4,True),(9,4,5,True),(9,4,4,False),(10,5,5,True)]:
  for emblem in tiers:
   for _,_,_,team,_,_,carry,tank in solve(emblem,level,'','','',allow)[1]:
    if level>=8:
     costs=Counter(units[k]['cost'] for k in team)
     assert costs[1]<=1 and costs[2]<=2 and costs[1]+costs[2]<=(3 if level==8 else 2)
    if level==10:
     x,y=secondary(team,carry,tank)
     assert len({x,y,carry,tank})==4 and sum(units[k]['cost']<=2 for k in team)<=2
    assert level!=6 or max(units[k]["cost"] for k in team)<=3
    assert len(team)==level and {carry,tank}<=team and units[tank]['role']=='tank' and units[carry]['role']!='tank'
    assert all(lo<=units[k]['cost']<=hi for k in (carry,tank))
    assert any(units[k]['cost']==5 for k in team)==(level>=9 and allow)
 print('population checks passed');pop.setValue(7);adjust('主宰',1);adjust('摇滚恶魔',1);adjust('海之歌',1);calculate();pop.setValue(10);calculate();assert '副坦' in report.toPlainText();print(report.toPlainText()[:190]);adjust();back.click()
 stack.setCurrentIndex(1);openMini();app.processEvents();adjust(next(iter(tiers)),2);run.click();assert panel.currentIndex()==1;toggle();assert mini.height()<120 and mini.mask().boundingRect()==mini.rect();toggle();mini.close();assert panel.parent()==calc;print(len(tiers),len(comps));solve(next(iter(tiers)),8,'','','',True);print('OK')
else:sys.exit(app.exec())





