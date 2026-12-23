import themes
import metatft as meta
from rewards import install_rewards
current=themes.Theme(themes.PRESETS[0])
from PySide6.QtWidgets import *
from PySide6.QtGui import *
from PySide6.QtCore import *
from functools import lru_cache

COST_COLORS={1:'#B3B8C2',2:'#39D997',3:'#54A6FF',4:'#C58AFF',5:'#FFD05A',7:'#FF526E'}

class HeroText(QStyledItemDelegate):
    """Keep native icons and selection backgrounds, color only champion names."""
    def paint(self,p,o,i):
        opt=QStyleOptionViewItem(o)
        self.initStyleOption(opt,i)
        if isinstance(self,Scores):
            opt.font.setBold(True)
            opt.fontMetrics=QFontMetrics(opt.font)
        style=opt.widget.style() if opt.widget else QApplication.style()
        area=style.subElementRect(QStyle.SE_ItemViewItemText,opt,opt.widget)
        text=opt.fontMetrics.elidedText(opt.text,Qt.ElideRight,max(0,area.width()-6))
        opt.text=''
        style.drawControl(QStyle.CE_ItemViewItem,opt,p,opt.widget)
        layout=QTextLayout(text,opt.font)
        spans=[]
        for match in hero_pattern.finditer(text):
            cost=units[hero_names[match.group()]]['cost']
            if cost not in COST_COLORS:continue
            span=QTextLayout.FormatRange()
            span.start=match.start();span.length=len(match.group())
            fmt=QTextCharFormat();fmt.setForeground(QColor(COST_COLORS[cost]));span.format=fmt
            spans.append(span)
        layout.setFormats(spans);layout.beginLayout();line=layout.createLine();layout.endLayout()
        if line.isValid():
            p.save();p.setClipRect(area);p.setPen(opt.palette.color(QPalette.Text))
            layout.draw(p,QPointF(area.x()+3,area.y()+(area.height()-line.height())/2));p.restore()

class ModernComboBox(QComboBox):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setView(QListView())
        self.setMaxVisibleItems(10)
        self.setMinimumHeight(38)
        self.view().setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.view().setTextElideMode(Qt.ElideRight)

    def enableHeroColors(self):
        self.setItemDelegate(HeroText(self))
        self.currentIndexChanged.connect(self.updateHeroColor)

    def updateHeroColor(self):
        color=self.currentData(Qt.ForegroundRole)
        self.setStyleSheet('QComboBox {color:'+color.name()+';}' if color else '')

    def addHero(self,text,key):
        self.addItem(text,key)
        self.setItemData(self.count()-1,QColor(COST_COLORS[units[key]['cost']]),Qt.ForegroundRole)
        if self.count()==1:self.updateHeroColor()

    def showPopup(self):
        # Qt hosts the list in a separate rectangular popup window.
        popup=self.view().window()
        if popup.windowType()==Qt.Popup:
            popup.setAttribute(Qt.WA_TranslucentBackground)
            popup.setWindowFlag(Qt.NoDropShadowWindowHint,True)
            popup.setFrameShape(QFrame.NoFrame)
            popup.installEventFilter(self)
        super().showPopup()

    def eventFilter(self,obj,event):
        # Suppress the native menu panel behind the rounded list.
        if event.type()==QEvent.Paint and obj is self.view().window() and obj.windowType()==Qt.Popup:
            painter=QPainter(obj)
            painter.setCompositionMode(QPainter.CompositionMode_Clear)
            painter.fillRect(event.rect(),Qt.transparent)
            painter.end()
            return True
        return super().eventFilter(obj,event)

    def paintEvent(self,event):
        super().paintEvent(event)
        painter=QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(self.palette().color(QPalette.Text),1.6,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        x=self.width()-18
        y=self.height()/2
        path=QPainterPath()
        path.moveTo(x-4,y-2)
        path.lineTo(x,y+2)
        path.lineTo(x+4,y-2)
        painter.drawPath(path)

@lru_cache(900)
def badge(text,color=None):
    from html import escape
    return f'<span style="color:{color or accent};font-weight:600">{escape(text)}</span>'

@lru_cache(900)
def board_cell(key,color,role,compact,dpr,raw=False):
    # Filter the artwork to physical pixels before QTextBrowser displays it.
    w,h=(44,36) if compact else (56,44)
    pw,ph=round(w*dpr),round(h*dpr)
    im=QImage(pw*4,ph*4,QImage.Format_ARGB32_Premultiplied)
    im.fill(Qt.transparent)
    p=QPainter(im)
    p.scale(im.width()/w,im.height()/h)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    cx,cy=w/2,h/2
    left,right=cx-cy,cx+cy
    path=QPainterPath()
    path.addPolygon(QPolygonF([QPointF(x,y) for x,y in [
        (cx,1),(right,cy/2),(right,cy*1.5),(cx,h-1),(left,cy*1.5),(left,cy/2)]]))
    path.closeSubpath()
    p.fillPath(path,QColor(current.tone('#352e28')))
    if key:
        pic=portrait(key)
        p.save()
        p.setClipPath(path)
        if not pic.isNull():
            side=min(pic.width(),pic.height())
            src=QRectF((pic.width()-side)/2,(pic.height()-side)/2,side,side)
            p.drawPixmap(QRectF(left,0,h,h),pic,src)
        p.restore()
    p.setPen(QPen(QColor(color if key else current.tone('#574a40')),1.6 if key else 1.2,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    p.drawPath(path)
    p.end()
    im=im.scaled(pw,ph,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
    # Paint labels last at native resolution, clear of the sloping edges.
    if key and (role or pic.isNull()):
        p=QPainter(im)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        f=QFont('Microsoft YaHei UI')
        f.setPixelSize(round((11 if compact else 13)*dpr))
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor('white'))
        if pic.isNull():
            p.drawText(QRect(0,0,pw,ph//2 if role else ph),Qt.AlignCenter,name(key)[:3])
        if role:
            bw=p.fontMetrics().horizontalAdvance(role)+round(5*dpr)
            box=QRect((pw-bw)//2,ph//2,bw,round((14 if compact else 16)*dpr))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor('#ed171412'))
            p.drawRoundedRect(box,3*dpr,3*dpr)
            p.setPen(QColor('white'))
            p.drawText(box,Qt.AlignCenter,role)
        p.end()
    if raw: return im
    data=QByteArray();buf=QBuffer(data);buf.open(QIODevice.WriteOnly);im.save(buf,'PNG')
    return f'<img valign="middle" width="{w}" height="{h}" src="data:image/png;base64,{bytes(data.toBase64()).decode()}"/>'
def overlay_board(cells):
    # One image prevents line wrapping and keeps the half-column offset exact.
    image=QImage(1320,672,QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter=QPainter(image)
    try:
        for index,args in enumerate(cells):
            row,col=divmod(index,7)
            painter.drawImage(176*col+88*(row%2),168*row+12,board_cell(*args,True,4,True))
    finally:
        painter.end()
    return image


def fit_board(view):
    if not hasattr(view,'boardSource'): return
    doc=view.document()
    width=max(1,int(view.viewport().width()-2*doc.documentMargin()-2))
    cursor=doc.find('\ufffc')
    while not cursor.isNull():
        fmt=cursor.charFormat().toImageFormat()
        if fmt.name()=='tft:board':
            if fmt.width()!=width:
                image=view.boardSource.scaledToWidth(round(width*view.devicePixelRatioF()),Qt.SmoothTransformation)
                doc.addResource(QTextDocument.ImageResource,QUrl('tft:board'),image)
                fmt.setWidth(width)
                fmt.setHeight(width*672/1320)
                cursor.setCharFormat(fmt)
            break
        cursor=doc.find('\ufffc',cursor)


def fm_font():
    f=QFont('Microsoft YaHei UI');f.setPixelSize(13);return f
class Scores(HeroText):
    def paint(self,p,o,i):
        if i.column()==5:return
        if i.column()==1:return super().paint(p,o,i)
        p.save();r=o.rect;p.setRenderHint(QPainter.Antialiasing);s=str(i.data());accent=QColor(globals()['accent']);selected=o.state & QStyle.State_Selected
        if selected:p.fillRect(r,QColor(current.tone('#493c30')))
        if not i.column():
            p.setPen(Qt.NoPen);p.setBrush(QColor(current.tone('#503f2c' if s=='S' else '#39302a')));p.drawRoundedRect(r.adjusted(8,16,-8,-16),6,6);p.setPen(accent if s=='S' else QColor('#b9ada0'));p.drawText(r,Qt.AlignCenter,s)
        else:
            f=QFont('Consolas');f.setPixelSize(13);p.setFont(f);p.setPen(QColor('#f5f1eb'));p.drawText(r.adjusted(0,0,-9,-4),Qt.AlignRight|Qt.AlignVCenter,s)
            if i.column()==3 and s!='—':
                try:v=float(s)
                except ValueError:v=0
                p.fillRect(r.left()+9,r.bottom()-8,r.width()-18,2,QColor(current.tone('#55493d')));p.fillRect(r.left()+9,r.bottom()-8,int((r.width()-18)*v/100),2,accent)
        p.restore()
class Drag(QLabel):
    def mousePressEvent(self,e):self.window().windowHandle().startSystemMove()


accent='#DDB878'
def sync():pass

def show_report(html):
    report.setProperty('sourceHtml',html)
    report.setProperty('sourceAccent',accent)
    report.setHtml(html)

@lru_cache(None)
def portrait(k):
    seasonal='icons/s19/'+k+'.png'
    return QPixmap(seasonal if k in units else 'icons/'+k+'.png')
@lru_cache(512)
def framed(path,cost=None):
    src=QPixmap(path)
    if src.isNull():return src
    # Render at 3x so small icons retain smooth corners at fractional DPI.
    pic=QPixmap(108,108);pic.fill(Qt.transparent)
    with QPainter(pic) as painter:
        painter.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        stroke=5 if cost else 4
        rect=QRectF(stroke/2,stroke/2,108-stroke,108-stroke)
        clip=QPainterPath();clip.addRoundedRect(rect,19,19)
        painter.save();painter.setClipPath(clip)
        size=min(src.width(),src.height())
        painter.drawPixmap(rect,src,QRectF((src.width()-size)/2,(src.height()-size)/2,size,size))
        painter.restore();painter.setPen(QPen(QColor(COST_COLORS.get(cost,'#FFFFFF')),stroke))
        painter.drawPath(clip)
    return pic

def heroPic(key):
    return framed('icons/s19/'+key+'.png',units[key]['cost'])

@lru_cache(512)
def inline_icon(key,cost=None):
    pic=framed('icons/'+key+'.png',cost)
    if pic.isNull():return ''
    size=32 if cost else 22
    data=QByteArray();buf=QBuffer(data);buf.open(QIODevice.WriteOnly)
    pic.scaled(size*3,size*3,Qt.KeepAspectRatio,Qt.SmoothTransformation).save(buf,'PNG')
    return f'<img width="{size}" height="{size}" valign="middle" src="data:image/png;base64,{bytes(data.toBase64()).decode()}">&nbsp;'

def gear(items):
    return '  '.join(inline_icon(k)+name(k) for k in items)


def equipment_guide(c):
    groups = {}
    demand = Counter()
    for hero, equipment, count, avg in c['builds']:
        options = groups.setdefault(hero, {})
        key = tuple(sorted(equipment))
        if key in options or len(options) >= 3:
            continue
        options[key] = ('阵容内', equipment, count, avg)
        for item in equipment:
            for part in recipes.get(item, []):
                demand[part] += count
    for unit, ids, count, avg, *_ in stats_store.versions.get('S19', {}).get('builds', []):
        hero = meta.catalog.get(unit, [''])[0]
        options = groups.get(hero)
        if not options or len(options) >= 3 or len(ids) != 3 or not all(i in meta.items for i in ids):
            continue
        equipment = [meta.items[i] for i in ids]
        options.setdefault(tuple(sorted(equipment)), ('全局', equipment, count, avg))
    result = ''
    if demand:
        priority = '  ›  '.join(gear([part]) for part, _ in demand.most_common(5))
        result = section('选秀抢装优先级 · 按阵容内合成需求估算', priority)
    blocks = []
    for hero, options in groups.items():
        lines = [f'<b>{prose(hero)}</b>']
        for source, equipment, count, avg in options.values():
            lines.append(f'{gear(equipment)}<br>{source} · 均排 {avg:.2f} · {count:,} 次')
        blocks.append('<p>' + '<br>'.join(lines) + '</p>')
    if blocks:
        result += section('英雄推荐装备 · 热门三件套', ''.join(blocks))
    return result


def lineup_picker(on_choose):
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(4, 8, 4, 2)
    pace = combo([tier.itemText(i) for i in range(tier.count())])
    synergy = combo([trait.itemText(i) for i in range(trait.count())])
    line(layout, pace, synergy)
    shop = combo(['全部英雄'])
    shop.enableHeroColors()
    for hero in sorted(units, key=lambda k: (units[k]['cost'], name(k))):
        shop.addHero(f"{units[hero]['cost']}费  {name(hero)}", hero)
    line(layout, '商店来牌', shop).setStretch(1, 1)
    count = QLabel()
    results = QListWidget()
    results.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    results.setTextElideMode(Qt.ElideRight)
    filters = (pace, synergy, shop)
    for control in filters:
        control.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        control.setMinimumContentsLength(4)
        control.view().setMinimumWidth(170)

    def update_results():
        results.clear()
        for c in sorted(comps, key=meta.order):
            if pace.currentIndex() and grade(c) != pace.currentText():
                continue
            if synergy.currentIndex() and synergy.currentText() not in c['active']:
                continue
            if shop.currentData() and shop.currentData() not in board(c):
                continue
            row = QListWidgetItem(f"{c['name']}\n{grade(c)}   均排 {c['avgPlace']:.2f}   样本 {c['meta']['count']:,}")
            row.setData(Qt.UserRole, c['id'])
            row.setToolTip(c['name'] + '\n' + join(board(c)))
            row.setSizeHint(QSize(0, 58))
            if c['carryItems']:
                row.setIcon(QIcon(heroPic(next(iter(c['carryItems'])))))
            results.addItem(row)
        count.setText(f'匹配 {results.count()} 套' if results.count() else '暂无匹配阵容')
        if not comps:
            results.addItem(meta.unavailable(state['meta_data']) or '请更新阵容数据')

    def reset():
        for control in filters:
            with QSignalBlocker(control):
                control.setCurrentIndex(0)
        update_results()

    def choose(row):
        target = next((c for c in comps if c['id'] == row.data(Qt.UserRole)), None)
        if target:
            on_choose(target)
            tabs.setCurrentWidget(views[0])

    for control in filters:
        control.currentIndexChanged.connect(update_results)
    line(layout, count, 1, button('清空筛选', reset))
    layout.addWidget(results)
    results.setIconSize(QSize(36, 36))
    results.itemClicked.connect(choose)
    tabs.insertTab(0, widget, '选择阵容')
    update_results()
    return update_results


def grade(c):return c.get('pace','旧版')
def pick(c):
    v=c.get('meta',{}).get('pick')
    return '—' if v is None else f'{v*100:.2f}'
def stats(c):return f"{grade(c)}　均排 {c['avgPlace']}　样本 {c['meta']['count']:,}　最新日选取率 {pick(c)}%" if c.get('meta') else '本地旧攻略 · 不参与排行'
def ranked(data,q,team,fmt):
    if scope.currentIndex()==1:data=archive_comps
    hero=rank_card.currentData()
    if hero:
        data=[c for c in data if hero in team(c)]
    rows=[c for c in data if q.strip().lower() in (c['name']+fmt(team(c))+fmt(c.get('active',c['counts']))).lower() and (not tier.currentIndex() or grade(c)==tier.currentText()) and (not trait.currentIndex() or (trait.currentText() in c['active'] if 'active' in c else c['counts'][trait.currentText()]>=min(thresholds.get(trait.currentText(),[1]))))]
    sorter.setEnabled(scope.currentIndex()!=1)
    tier.setEnabled(scope.currentIndex()!=1)
    rows.sort(key=(lambda c:c['name']) if scope.currentIndex()==1 else (lambda c:meta.order(c,sorter.currentIndex())))
    if fav.isChecked():rows=[c for c in rows if settings.value('fav/'+c['id'],False,type=bool)]
    match_count.setText(f'匹配 {len(rows)} 套')
    pages=max(1,(len(rows)+9)//10);page.setMaximum(pages);page.setSuffix(f' / {pages}')
    return rows[10*(page.value()-1):10*page.value()]
def refresh(*_,reset=True):
    with QSignalBlocker(page):
        if reset:page.setValue(1)
        fill(search.text())
    for i,c in enumerate(state['shown']):
        key='fav/'+c['id'];star=button('★' if settings.value(key,False,type=bool) else '☆',None,'star');table.setCellWidget(i,5,star)
        def save(_,k=key,b=star):
            on=b.text()=='☆';settings.setValue(k,on);b.setText('★' if on else '☆')
            if fav.isChecked():refresh(reset=False)
        star.clicked.connect(save)
        ks=list(c['carryItems']);cell=table.item(i,1)
        if ks:cell.setIcon(QIcon(heroPic(ks[0])))

def label(t,kind=''):
    l=QLabel(t);l.setObjectName(kind);return l
def button(t,fn=None,kind=''):
    b=QPushButton(t);b.setObjectName(kind);b.setCursor(Qt.PointingHandCursor)
    if fn:b.clicked.connect(fn)
    return b
def combo(values):
    b=ModernComboBox();b.addItems(values);return b
def line(parent,*items):
    h=QHBoxLayout();parent.addLayout(h);h.setSpacing(10)
    for x in items:
        if isinstance(x,int):h.addStretch(x)
        elif isinstance(x,str):h.addWidget(label(x,'sub'))
        else:h.addWidget(x)
    return h
def card(parent,title='',stretch=0):
    f=QFrame();f.setObjectName('card');parent.addWidget(f,stretch);v=QVBoxLayout(f);v.setContentsMargins(17,14,17,14);v.setSpacing(11)
    if title:v.addWidget(label(title,'h2'))
    return v
def surface(index=None):
    area=QScrollArea();area.setFrameShape(QFrame.NoFrame);area.setWidgetResizable(True);inside=QWidget();area.setWidget(inside);v=QVBoxLayout(inside);v.setContentsMargins(0,0,6,0);v.setSpacing(13)
    if index is None:stack.addWidget(area)
    else:stack.removeWidget(config);stack.insertWidget(index,area)
    return v
class Canvas(QWidget):
    art=QPixmap() if QApplication.instance() else None
    def paintEvent(self,event):
        p=QPainter(self);p.fillRect(self.rect(),QColor(current.tone('#171412')))
        if self.art and not self.art.isNull():
            p.setOpacity(light.value()/100);p.setRenderHint(QPainter.SmoothPixmapTransform);s=max(self.width()/self.art.width(),self.height()/self.art.height());p.scale(s,s);p.drawPixmap(0,0,self.art)
        p.end()

def glyph(i,size=20):
    paths=['M12 1L22 7V17L12 23L2 17V7Z M9 6H15 M10 6V11L6 17H18L14 11V6 M9 14H15','M4 20V12H8V20Z M10 20V4H14V20Z M16 20V9H20V20Z','M12 2L21 7V17L12 22L3 17V7Z M12 7L16 12L12 17L8 12Z','M3 6H8L16 18H21M17 14L21 18L17 22M3 18H8L10 15M14 9L16 6H21L17 2M21 6L17 10','M3 4H21V18H3Z M8 21H16 M12 18V21 M13 9H18V14H13Z','M3 3H21V10H3Z M3 14H21V21H3Z M6 6H8 M6 17H8','M12 2L22 12L12 22L2 12Z M12 2V22','M3 3H10V10H3Z M14 3H21V10H14Z M3 14H10V21H3Z M14 14H21V21H14Z','M4 4H20L18 13L12 17L6 13Z M12 17V21M8 21H16 M4 7H1L5 12M20 7H23L19 12','M12 2L18 6L16 13L12 15L8 13L6 6Z M3 22V19L8 16 M21 22V19L16 16']
    from PySide6.QtSvg import QSvgRenderer
    svg=QSvgRenderer(f'<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="{paths[i]}" stroke="{accent}" fill="none" stroke-width="1.65" stroke-linejoin="round"/></svg>'.encode());pic=QPixmap(size*2,size*2);pic.fill(Qt.transparent);p=QPainter(pic);svg.render(p);p.end();pic.setDevicePixelRatio(2);return pic

def install(g):
    global stats_store,recipes,augment,rank_card,match_count,state,tier,trait,sorter,page,fav,light,sync,scope
    state=g;globals().update({k:v for k,v in g.items() if not k.startswith('_') and k not in ('line','button','label','card','combo','surface','grade','gear','stats','panel_')})
    root.removeItem(bar);root.removeWidget(stack);root.setContentsMargins(0,0,0,0);root.setSpacing(0);w.setObjectName('main');w.setWindowTitle('TFTLab · 云顶实验室     v0.2.3');w.resize(app.primaryScreen().availableGeometry().size().boundedTo(QSize(1600,1000))-QSize(36,70))
    w.setWindowFlag(Qt.FramelessWindowHint)
    def maximize():
        if w.isMaximized():w.showNormal()
        else:w.showMaximized()
    caption=Drag('     TFTLab    /    云顶实验室     v0.2.3');caption.setObjectName('caption');caption.mouseDoubleClickEvent=lambda e:maximize()
    chrome=QFrame();chrome.setObjectName('chrome');chrome.setFixedHeight(34);root.addWidget(chrome)
    strip=QHBoxLayout(chrome);strip.setContentsMargins(0,0,0,0);strip.setSpacing(0);mark=QIcon('app.ico');emblem=QLabel();emblem.setPixmap(mark.pixmap(23,23));strip.setContentsMargins(12,0,0,0);strip.addWidget(emblem);strip.addWidget(caption,1)
    for text,fn in [('─',w.showMinimized),('□',maximize),('×',None)]:
        control=button(text,fn,'closeWin' if text=='×' else 'win');control.setFixedSize(46,34);strip.addWidget(control)
        if text=='×':close_button=control
    shell=line(root);shell.setSpacing(0);side=QFrame();side.setObjectName('rail');side.setFixedWidth(214);shell.addWidget(side);nav=QVBoxLayout(side);nav.setContentsMargins(13,26,13,18);nav.setSpacing(6)
    for browser in w.findChildren(QTextBrowser)+mini.findChildren(QTextBrowser):
        browser.document().setDefaultFont(app.font())
        browser.document().setDefaultStyleSheet('body {font-family: "Microsoft YaHei UI";font-size:15px;} p {line-height:145%;} h2 {font-size:21px;} h4 {font-size:15px;}')
    logo=label('');title.setText('TFTLab');title.setObjectName('brand');title.setStyleSheet('');brand=line(nav,logo);brandText=QVBoxLayout();brand.addLayout(brandText);brandText.addWidget(title);brandText.addWidget(label('云顶实验室','sub'));brand.addStretch();nav.addSpacing(12)
    body=Canvas();shell.addWidget(body,1);bodybox=QVBoxLayout(body);bodybox.setContentsMargins(24,18,18,16);bodybox.setSpacing(16);heading=label('控制中心','h1');pin.setObjectName('action');line(bodybox,heading,1,install_rewards(w,tabs),pin);bodybox.addWidget(stack,1)
    labels=['阵容榜','纹章计算器','转阵指南','悬浮设置','数据与系统','主题设置','控制中心','弈子大数据','装备大数据']
    for i in [6,0,7,8,1,2,3,4,5]:
        b=group.button(i)
        if b is None:
            b=button('',lambda _,i=i:stack.setCurrentIndex(i));b.setCheckable(True);group.addButton(b,i)
        if i==3:nav.addSpacing(8)
        b.setText('   '+labels[i]);b.setIconSize(QSize(19,19));nav.addWidget(b)
    nav.addStretch()
    tray=QSystemTrayIcon(w)
    menu=QMenu(w)
    tray.setContextMenu(menu)
    def restore(page=None):
        if page is not None:
            stack.setCurrentIndex(page)
        w.setWindowState(w.windowState() & ~Qt.WindowMinimized)
        w.show();w.raise_();w.activateWindow()
    def activate(reason):
        if reason in (QSystemTrayIcon.Trigger,QSystemTrayIcon.DoubleClick):
            restore()
    tray.activated.connect(activate)
    menu.addAction('显示主窗口',lambda:restore())
    menu.addAction('打开悬浮窗',openMini)
    menu.addSeparator()
    for i in (3,4,5):
        menu.addAction(labels[i],lambda checked=False,i=i:restore(i))
    menu.addSeparator()
    menu.addAction('退出程序',app.quit)
    def confirm_close():
        dialog=QMessageBox(w)
        dialog.setOption(QMessageBox.DontUseNativeDialog)
        dialog.setWindowTitle('TFTLab')
        dialog.setText('关闭主窗口后，是否继续在后台运行？')
        hide_button=dialog.addButton('最小化到托盘',QMessageBox.ActionRole)
        hide_button.setEnabled(tray.isSystemTrayAvailable() and tray.isVisible())
        quit_button=dialog.addButton('退出程序',QMessageBox.DestructiveRole)
        cancel=dialog.addButton('取消',QMessageBox.RejectRole)
        dialog.setEscapeButton(cancel)
        dialog.setDefaultButton(hide_button if hide_button.isEnabled() else cancel)
        dialog.exec()
        if dialog.clickedButton()==hide_button:
            w.hide()
        elif dialog.clickedButton()==quit_button:
            app.quit()
    close_button.clicked.connect(confirm_close)
    hide=button('隐藏到托盘',w.hide)
    hide.setEnabled(tray.isSystemTrayAvailable())
    nav.addWidget(hide);nav.addWidget(button('退出程序',app.quit));nav.addWidget(label('    TFTLab    /    v0.2.3','sub'))
    def navigate(i):
        if i>=0:heading.setText(labels[i]);group.button(i).setChecked(True)
    stack.currentChanged.connect(navigate)
    stampLabel=label('','sub');status=QFrame();status.setObjectName('status');root.addWidget(status);sb=QHBoxLayout(status);sb.setContentsMargins(18,6,18,6);ready_status=label('','sub');indicator=label('','sub');line(sb,label('●  运行正常','good'),'     ●  本地数据已加载',ready_status,indicator,1,stampLabel);sb.addWidget(QSizeGrip(w))
    col.setContentsMargins(0,0,0,0);col.setSpacing(14);sp.setHandleWidth(18);sp.setChildrenCollapsible(False);sp.setSizes([620,650]);search.setClearButtonEnabled(True);table.setColumnCount(6);table.setHorizontalHeaderLabels(['节奏','阵容','样本','日选取 %','均排','收藏']);table.setItemDelegate(Scores(table));table.setIconSize(QSize(36,36));table.verticalHeader().setDefaultSectionSize(62);table.setFocusPolicy(Qt.NoFocus);table.setAlternatingRowColors(True)
    for j,z in [(0,53),(2,76),(3,79),(4,57),(5,48)]:table.setColumnWidth(j,z)
    sorter=QTabBar();[sorter.addTab(t) for t in ['均排榜','样本榜','热门榜']];col.insertWidget(0,sorter);filters=QHBoxLayout();col.insertLayout(1,filters);filters.addWidget(search,1);tier=combo(['全部节奏','速九','速八','常规','7级','6级','5级']);trait=combo(['全部羁绊']+sorted(set(traits(units)) | {v['name'] for v in meta.traits.values()}));filters.addWidget(tier);filters.addWidget(trait);page=QSpinBox();page.setMinimum(1);fav=button('☆  只看收藏');fav.setCheckable(True);line(col,fav,1,button('‹',page.stepDown),page,button('›',page.stepUp));page.valueChanged.connect(lambda:refresh(reset=False));fav.clicked.connect(refresh);sorter.currentChanged.connect(refresh);tier.currentIndexChanged.connect(refresh);trait.currentIndexChanged.connect(refresh)
    scope=combo(['MetaTFT','本地旧攻略'])
    scope.setToolTip('均排越低越好，热门榜按最新日选取率排序。')
    # Keep room for the search box even at 125–150% Windows scaling.
    col.removeWidget(sorter)
    rankHeader=QHBoxLayout();col.insertLayout(0,rankHeader)
    rankHeader.addWidget(scope);rankHeader.addWidget(sorter,1)
    def changeScope(index):
        with QSignalBlocker(augment),QSignalBlocker(tier):
            if augment.currentText() in hero_augments:augment.setCurrentIndex(0)
            if index==1:tier.setCurrentIndex(0)
        tier.setEnabled(index!=1)
        refresh()
    scope.currentIndexChanged.connect(changeScope)
    rank_card=combo(['全部英雄']);rank_card.enableHeroColors()
    for hero in sorted(units,key=lambda k:(-units[k]['cost'],name(k))):
        if units[hero]['cost'] in (4,5):
            rank_card.addHero(f"{units[hero]['cost']}费  {name(hero)}",hero)
    match_count=QLabel()
    shop_filter=QHBoxLayout()
    col.insertLayout(2,shop_filter)
    shop_filter.addWidget(QLabel('商店来牌'))
    shop_filter.addWidget(rank_card,1)
    augment=combo(['特殊强化'])
    augment.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    augment.setMinimumContentsLength(6)
    for augment_name,(focus,effect) in special_augments.items():
        augment.addItem(augment_name,focus)
        augment.setItemData(augment.count()-1,focus+' · '+effect,Qt.ToolTipRole)
    augment.view().setMinimumWidth(320)
    def changeAugment(index):
        if augment.currentText() in hero_augments:
            with QSignalBlocker(scope):scope.setCurrentIndex(1)
            tier.setEnabled(True)
        refresh()
    augment.currentIndexChanged.connect(changeAugment)
    augment.hide()
    shop_filter.addWidget(match_count)
    def clear_picks():
        with QSignalBlocker(rank_card),QSignalBlocker(augment):
            rank_card.setCurrentIndex(0)
            augment.setCurrentIndex(0)
        refresh()
    shop_filter.addWidget(button('清除选择',clear_picks))
    rank_card.currentIndexChanged.connect(refresh)
    opts.removeWidget(opacity);overlay=surface(3);system=surface();theme=surface();home=surface()
    from rankstats import StatsPage, StatsStore
    recipes = {item['id']: item.get('recipe', []) for item in meta.local['items']}
    stats_store=StatsStore(w)
    def update_equipment():
        if not stats_store.busy and table.currentRow() >= 0:
            select(table.currentRow())
    stats_store.changed.connect(update_equipment)
    for heroes in (True, False):
        stack.addWidget(StatsPage(stats_store,heroes,sys.modules[__name__]))
    def setting(parent,t,desc,control):
        v=card(parent);v.parentWidget().setMaximumWidth(890);parent.setAlignment(v.parentWidget(),Qt.AlignHCenter);v.parentWidget().setMinimumWidth(680);h=line(v);words=QVBoxLayout();h.addLayout(words,1);words.addWidget(label(t,'h2'));words.addWidget(label(desc,'sub'));h.addWidget(control)
    def choice(k,values):
        c=combo(values);c.setCurrentIndex(int(settings.value(k,0)));c.currentIndexChanged.connect(lambda n:settings.setValue(k,n));return c
    def slider(k,a,b,n):
        s=QSlider(Qt.Horizontal);s.setRange(a,b);s.setValue(int(settings.value(k,n)));s.valueChanged.connect(lambda v:settings.setValue(k,v));s.setFixedWidth(185);return s
    size=choice('floatSize',['紧凑   390 × 490','标准   450 × 580','宽松   520 × 660','自定义']);position=choice('anchor',['记住位置','右上角','左上角']);top=choice('topMode',['始终置顶','普通窗口']);through=QCheckBox('启用穿透');opacity.setSuffix(' %');preview=button('打开预览',openMini,'action');setting(overlay,'实时预览','拖动标题移动，关闭后计算器回到主窗口',preview);setting(overlay,'悬浮窗不透明度','实时调整窗口整体透明度',opacity);setting(overlay,'窗口尺寸','拖动悬浮窗右下角自由调整宽高，自动记忆',size);setting(overlay,'窗口位置','选择停靠位置或自由拖动',position);setting(overlay,'窗口层级','控制是否覆盖其他窗口',top);setting(overlay,'鼠标穿透','穿透时请回到此处关闭穿透',through)
    hot=choice('hotKey',['F8','F9','F10']);setting(overlay,'悬浮窗快捷键','客户端获得焦点时切换显示',hot);overlay.addStretch()
    import ready
    ready.install(w,settings,tray,system,setting,ready_status)
    import updates
    updateBtn=button('立即更新',None,'action');rankBtn=button('更新数据');filters.addWidget(rankBtn)
    message=label('','sub');setting(system,'阵容数据更新','同步排行榜、站位、装备推荐及运营攻略',updateBtn)
    setting(system,'同步状态','热补丁统计以第三方数据源发布时间为准',message)
    autoUpdate=QCheckBox('开启');autoUpdate.setChecked(settings.value('autoUpdate',True,type=bool))
    setting(system,'自动更新','启动后及运行期间每 30 分钟同步一次',autoUpdate)
    setting(system,'旧攻略与英雄','suyangwww / tft-assistant-data',label('S19  ·  本地快照'));setting(system,'羁绊门槛','Evenstar-tools / tft-comp-notes-public',label(str(len(tiers))+' 种纹章'));setting(system,'统计口径','MetaTFT 排位 1100，热门榜按最新日选取率',label('按平均排名排序'));system.addStretch()
    colors=choice('colors',['海克斯香槟金','深空炭黑','奥术紫','冰川青蓝']);art=choice('art',['阿狸 · 原画','纯色背景','自定义图片']);light=slider('brightness',0,35,16);alpha=slider('cardAlpha',130,255,210);blur=slider('blur',0,12,0)
    for t,desc,x in [('界面主题','同步主窗口与悬浮窗',colors),('背景原画','主内容区域背景',art),('背景亮度','调节原画可见程度',light),('背景模糊','柔化场景细节',blur),('卡片透明度','调节卡片底色浓度',alpha)]:setting(theme,t,desc,x)
    adaptive=QCheckBox('根据背景配色')
    adaptive.setChecked(settings.value('adaptive',False,type=bool))
    setting(theme,'自适应主题','导入前后均可切换，关闭后恢复手动主题',adaptive)
    custom=button('选择图片…',None,'action')
    setting(theme,'本地背景','支持 PNG、JPG、WebP，保留原文件路径',custom)
    theme.addStretch()
    mini.setAttribute(Qt.WA_TranslucentBackground);ml.removeWidget(fold);ml.removeWidget(tabs);ml.setContentsMargins(0,0,0,0);frame=QFrame();frame.setObjectName('float');ml.addWidget(frame);mv=QVBoxLayout(frame);drag=Drag('  TFTLab   /   随身攻略');drag.setObjectName('gold');header=line(mv,drag,fold,button('×',mini.close));mv.addWidget(tabs);tabs.tabBar().setExpanding(True);tabs.setTabText(0,'阵容攻略');tabs.setTabText(1,'转阵指南');run.setObjectName('action');run.setStyleSheet('')
    ml.setSizeConstraint(QLayout.SetNoConstraint)
    view=views[0]
    old_resize=view.resizeEvent
    def fit_view(event):
        old_resize(event)
        fit_board(view)
    view.resizeEvent=fit_view
    view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
    view.setWordWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
    refresh_picker = lineup_picker(lambda target: browse(target=target))
    tabs.setUsesScrollButtons(True)
    tabs.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
    drag.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    closeMiniButton=header.itemAt(2).widget()
    def compact_header():
        drag.setSizePolicy(QSizePolicy.Preferred if tabs.isHidden() else QSizePolicy.Ignored,QSizePolicy.Preferred)
        narrow=not tabs.isHidden() and mini.width()<350
        drag.setText(('' if mini.width()<210 else ' TFTLab') if narrow else '  TFTLab   /   随身攻略')
        fold.setText(('−' if narrow else '收起') if not tabs.isHidden() else '展开攻略')
        for btn in (fold,closeMiniButton): btn.setMaximumWidth(34 if narrow else 16777215)
        header.setSpacing(3 if narrow else 10)
        titles = ['选择阵容','阵容攻略','转阵指南','纹章计算器','真伤奖励']
        if mini.width() < 440:
            titles = ['选择阵容','阵容攻略','转阵','纹章','奖励']
        if narrow:
            titles = ['选阵','攻略','转阵','纹章','奖励']
        for i,text in enumerate(titles):
            if tabs.tabText(i)!=text: tabs.setTabText(i,text)
    presets=[QSize(390,490),QSize(450,580),QSize(520,660)]
    grip=QSizeGrip(mini)
    grip.setFixedSize(20,20)
    grip.setToolTip('拖动调整宽高')
    grip.setStyleSheet('QSizeGrip {background: transparent;}')
    grip.raise_()
    def remember(event):
        QWidget.resizeEvent(mini,event)
        compact_header()
        grip.move(max(0,mini.width()-21),max(0,mini.height()-21))
        if tabs.isHidden() or not mini.isVisible(): return
        index=size.currentIndex()
        if 0<=index<3 and mini.size()==presets[index]: return
        settings.setValue('floatCustomSize',mini.size())
        settings.setValue('floatSize',3)
        with QSignalBlocker(size): size.setCurrentIndex(3)
        size.setItemText(3,f'自定义   {mini.width()} × {mini.height()}')
    mini.resizeEvent=remember
    def resizeMini(*_):
        compact_header()
        grip.setVisible(not tabs.isHidden())
        if tabs.isHidden():
            frame.ensurePolished()
            header.invalidate()
            margins=mv.contentsMargins()+frame.contentsMargins()
            hint=header.sizeHint()
            mini.setFixedSize(hint.width()+margins.left()+margins.right(), hint.height()+margins.top()+margins.bottom())
            mini.setMask(QRegion(mini.rect()))
        else:
            mini.clearMask()
            mini.setMaximumSize(16777215,16777215)
            mini.setMinimumSize(grip.size())
            custom=settings.value('floatCustomSize',QSize(450,580),type=QSize)
            mini.resize((presets+[custom])[size.currentIndex()].boundedTo(mini.screen().availableGeometry().size()))
            grip.raise_()
        rect=app.primaryScreen().availableGeometry()
        if position.currentIndex():mini.move(rect.right()-mini.width()-20 if position.currentIndex()==1 else 20,20)
    def flags(*_):
        visible=mini.isVisible();f=Qt.Tool|Qt.FramelessWindowHint
        if not top.currentIndex():f|=Qt.WindowStaysOnTopHint
        if through.isChecked():f|=Qt.WindowTransparentForInput
        mini.setWindowFlags(f)
        if visible:mini.show()
    flags();top.currentIndexChanged.connect(flags);through.toggled.connect(flags);size.currentIndexChanged.connect(resizeMini);position.currentIndexChanged.connect(resizeMini);g['resizeMini']=resizeMini;resizeMini()
    shortcut=QShortcut(QKeySequence(hot.currentText()),w);shortcut.setContext(Qt.ApplicationShortcut);shortcut.activated.connect(lambda:mini.close() if mini.isVisible() else openMini());hot.currentTextChanged.connect(lambda t:shortcut.setKey(QKeySequence(t)))
    overview=line(home)
    for i,t,n in [(8,'当前赛季','S19'),(7,'普通推荐',len(comps)),(9,'英雄数量',len(units)),(2,'纹章数量',len(tiers))]:
        v=card(overview,stretch=1);icon=label('','medal');icon.setProperty('glyph',i);icon.setFixedSize(46,46);icon.setAlignment(Qt.AlignCenter);r=line(v,icon);txt=QVBoxLayout();r.addLayout(txt,1);txt.setSpacing(1);txt.addWidget(label(t,'sub'));metric=label(str(n),'h1');txt.addWidget(metric)
        if i==7:compCount=metric
    query=card(home,'阵容快速查询');q=QLineEdit();q.setPlaceholderText('搜索阵容、英雄或羁绊');q.setClearButtonEnabled(True);qtier=combo([tier.itemText(i) for i in range(tier.count())]);qtrait=combo([trait.itemText(i) for i in range(trait.count())])
    def browse(*_,target=None):
        with QSignalBlocker(scope),QSignalBlocker(search),QSignalBlocker(tier),QSignalBlocker(trait),QSignalBlocker(rank_card),QSignalBlocker(augment):
            scope.setCurrentIndex(0);tier.setEnabled(True)
            augment.setCurrentIndex(0)
            rank_card.setCurrentIndex(0)
            search.setText(target['name'] if target else q.text());tier.setCurrentIndex(0 if target else qtier.currentIndex());trait.setCurrentIndex(0 if target else qtrait.currentIndex());fav.setChecked(False)
        if target:
            settings.setValue('comp', target['id'])
        refresh();stack.setCurrentIndex(0)
    line(query,q,qtier,qtrait,button('查询阵容',browse,'action'));q.returnPressed.connect(browse)
    sections=line(home);tools=QVBoxLayout();tools.setSpacing(13);sections.addLayout(tools,62);popular=card(sections,stretch=38);line(popular,label('热门阵容推荐','h2'),1,button('全部  ›',lambda:stack.setCurrentIndex(0),'star'))
    def rebuildPopular():
        while popular.count()>1:
            item=popular.takeAt(1)
            if item.widget():item.widget().hide();item.widget().deleteLater()
        for c in sorted(comps,key=lambda c:meta.order(c,2))[:8]:
            row=QFrame();row.setObjectName('row');popular.addWidget(row);h=QHBoxLayout(row);h.setContentsMargins(4,6,4,6);h.addWidget(label(grade(c),'gold'));info=QVBoxLayout();h.addLayout(info,1);nm=label(prose(c['name']),'compName');nm.setToolTip(c['name']);nm.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred);info.addWidget(nm);pics=line(info)
            for k in list(c['carryItems'])[:3]:
                l=label('');l.setToolTip(prose(name(k)));l.setPixmap(heroPic(k).scaled(84,84,Qt.KeepAspectRatio,Qt.SmoothTransformation) if not portrait(k).isNull() else glyph(9));l.setFixedSize(28,28);l.setScaledContents(True);pics.addWidget(l)
            pics.addStretch();rates=QVBoxLayout();h.addLayout(rates);rates.addWidget(label(f"均排 {c['avgPlace']} · 日选取 {pick(c)}%",'rate'));row.setCursor(Qt.PointingHandCursor);row.mousePressEvent=lambda e,c=c:browse(target=c)
        if not comps:popular.addWidget(label('◇   暂无当前版本推荐，请更新数据','sub'))
        popular.addStretch()
    rebuildPopular()
    em=card(tools);line(em,label('纹章计算器','h2'),1,button('全部纹章  ›',lambda:stack.setCurrentIndex(1),'star'));chips=line(em);quick=[]
    for t in list(tiers)[:5]:
        b=button(t,lambda _,t=t:adjust(t,-1 if selected[t] else 1));b.setIcon(QIcon(str(emblem_icons[t])));b.setCheckable(True);quick.append((t,b));chips.addWidget(b)
    summaryHome=label('','sub');summaryHome.setWordWrap(True)
    def compute():
        if mini.isVisible():mini.close()
        stack.setCurrentIndex(1);panel.setCurrentIndex(0)
        if any(selected.values()):calculate()
    line(em,summaryHome,1,button('计算推荐阵容',compute,'action'))
    def sync():
        summaryHome.setText(summary.text() if any(selected.values()) else '点击纹章添加，再次点击移除')
        for t,b in quick:b.setChecked(bool(selected[t]))
    sync();transition=card(tools,'转阵推荐');inputs=[]
    for placeholder,data in [('已有英雄',list(hero_names)),('持有装备',[x['name'] for x in d['items']]),('目标羁绊',list(traits(units)))]:
        e=QLineEdit();e.setPlaceholderText(placeholder);e.setCompleter(QCompleter(data,e));inputs.append(e)
    line(transition,*inputs);suggestion=button('选择英雄、装备或羁绊后查看建议',None,'star');transition.addWidget(suggestion);best=None
    def recommend():
        nonlocal best
        fields=[set(re.split('[,，、 ]+',e.text().strip()))-{''} for e in inputs];total=sum(map(len,fields));best=None
        if not total:suggestion.setText('选择英雄、装备或羁绊后查看建议');return
        def score(c):return sum(len(a.intersection(b)) for a,b in zip(fields,[map(name,board(c)),[name(i) for v in c['carryItems'].values() for i in v],traits(board(c))]))
        if not comps:
            suggestion.setText('暂无有效的当前版本推荐，请更新数据')
            return
        best=max(comps,key=score);missing=[k for k in board(best) if name(k) not in fields[0]];suggestion.setText(f"{best['name']}   ·   新购 {cost(missing)} 金   ·   适配 {score(best)/total:.0%}   ›" if score(best) else '未找到匹配条件，请输入完整名称')
    for e in inputs:e.textChanged.connect(recommend)
    suggestion.clicked.connect(lambda:browse(target=best) if best and '适配' in suggestion.text() else None)
    keys=card(tools,'桌面快捷键');show=QCheckBox('显示悬浮窗');show.clicked.connect(lambda on:openMini() if on else mini.close());line(keys,show,1,button('自动确认设置',lambda:stack.setCurrentIndex(4)),button('预览悬浮窗',openMini));line(keys,'悬浮窗快捷键',1,button('修改绑定  ›',lambda:stack.setCurrentIndex(3),'star'))
    notes=card(tools,'数据说明');dataNote=label('','sub');notes.addWidget(dataNote);notes.addWidget(label('热度为最新日选取率。转阵成本按一星购入，不抵卖卡。','sub'));tools.addStretch();home.addStretch()
    active_data=[snapshot]
    dataNote.setWordWrap(True);rankInfo.setWordWrap(True)
    def describe(data):
        stats=state['meta_data']
        when=stats.get('updated',0)/1000
        stamp=QDateTime.fromSecsSinceEpoch(int(when)).toString('yyyy-MM-dd HH:mm') if when else '暂无有效统计'
        patch='MetaTFT · S19'
        note=meta.unavailable(stats) or '已缓存统计，点击更新可联网核对'
        dataNote.setText(f"S19 · {meta.SCOPE}\n统计时间 {stamp}\n{note}\n普通推荐 {len(comps)} 套")
        stampLabel.setText(f'{patch} · 统计于 {stamp}' if not meta.unavailable(stats) else f'{patch} · 暂停推荐')
        rankInfo.setText(f'{patch} · '+(meta.unavailable(stats) or f'统计 {stamp} · 推荐 {len(comps)}'))
        rankInfo.setToolTip(meta.SCOPE+'\n'+note+'\n均排升序，热门榜按最新日选取率降序。')
    describe(snapshot);message.setText(stampLabel.text())
    def applyData(data,new_meta=None):
        data=data or active_data[0]
        active_data[0]=data
        if new_meta is not None:state['meta_data']=new_meta
        expired[0]=bool(meta.unavailable(state['meta_data']))
        prepared,archived=meta.classify(prepare_comps(data),state['meta_data'])
        comps[:]=[c for c in prepared if not c['required']]
        conditional_comps[:]=[c for c in prepared if c['required']]
        archive_comps[:]=archived
        refresh_picker()
        describe(data)
        compCount.setText(str(len(comps)));rebuildPopular();recommend();refresh(reset=False)
        if not state['shown']:
            for view in [transfer,*views]:view.setPlainText('当前筛选无匹配阵容，请更新数据或查看本地旧攻略资料。')
        if panel.currentIndex()==1:
            panel.setCurrentIndex(0);calculate()
    freshness=QTimer(w);freshness.setInterval(60000)
    expired=[bool(meta.unavailable(state['meta_data']))]
    def checkFreshness():
        value=bool(meta.unavailable(state['meta_data']))
        if value!=expired[0]:
            expired[0]=value
            applyData(active_data[0])
    freshness.timeout.connect(checkFreshness);freshness.start()
    w.applyLineupData=applyData
    def notify(text,busy):
        for b in (rankBtn,updateBtn):b.setEnabled(not busy)
        rankBtn.setText('同步中…' if busy else '更新数据')
        message.setText(text);message.setWordWrap(True)
        if busy:rankInfo.setText(text)
        else:describe(active_data[0])
        rankInfo.setToolTip(text+'\n'+rankInfo.toolTip())
        stampLabel.setToolTip(text)
    updater=updates.Updater(w,units,{x['id'] for x in d['items']},applyData,notify)
    w.updater=updater
    rankBtn.clicked.connect(updater.start);updateBtn.clicked.connect(updater.start);updateBtn.clicked.connect(stats_store.refresh)
    periodic=QTimer(w);periodic.setInterval(1800000);periodic.timeout.connect(updater.start);periodic.timeout.connect(stats_store.refresh)
    def schedule(on):
        settings.setValue('autoUpdate',on)
        if on:periodic.start();updater.start();stats_store.refresh()
        else:periodic.stop()
    autoUpdate.toggled.connect(schedule)
    if autoUpdate.isChecked() and not {'--preview','--test','--test-lineups'}.intersection(sys.argv):QTimer.singleShot(900,lambda:schedule(True) if autoUpdate.isChecked() else None)
    def statusUpdate():
        on=mini.isVisible();show.setChecked(on);indicator.setText('     ●  悬浮窗运行中' if on else '     ○  悬浮窗待机');pin.setText('查看悬浮窗  ↗' if on else '打开悬浮窗  ↗')
    timer=QTimer(w);timer.timeout.connect(statusUpdate);timer.start(350);statusUpdate()
    source=QImage()
    derived=None
    def render_art(*_):
        pic=QPixmap.fromImage(source)
        if blur.value() and not pic.isNull():pic=pic.scaledToWidth(1250//(1+blur.value()*2),Qt.SmoothTransformation)
        body.art=pic;body.update()

    def background(*_):
        nonlocal source,derived
        index=art.currentIndex()
        path=settings.value('customPath','') if index==2 else 'scene.jpg'
        source=themes.load_image(path) if index!=1 and path else QImage()
        if index==2 and source.isNull():
            art.setCurrentIndex(0)
            return
        derived=themes.sample(source) if not source.isNull() else None
        custom.setToolTip(settings.value('customPath',''))
        render_art();style()

    def import_image():
        path,_=QFileDialog.getOpenFileName(w,'选择背景图片','','图片 (*.png *.jpg *.jpeg *.webp)')
        if not path:return
        if themes.load_image(path).isNull():
            QMessageBox.warning(w,'无法导入','图片损坏或格式不支持，请重新选择。');return
        settings.setValue('customPath',path)
        if art.currentIndex()==2:background()
        else:art.setCurrentIndex(2)

    def style(*_):
        global accent,current
        settings.setValue('adaptive',adaptive.isChecked())
        auto=adaptive.isChecked() and derived is not None
        colors.setEnabled(not auto)
        accent=derived if auto else themes.PRESETS[colors.currentIndex()]
        current=themes.Theme(accent)
        badge.cache_clear();board_cell.cache_clear();logo.setPixmap(mark.pixmap(48,48));w.setWindowIcon(mark);tray.setIcon(w.windowIcon());tray.show()
        for i in range(9):group.button(i).setIcon(QIcon(glyph(i+1)))
        for l in w.findChildren(QLabel,'medal'):l.setPixmap(glyph(l.property('glyph'),25))
        css=QFile('client.qss');css.open(QIODevice.ReadOnly);app.setStyleSheet(current.render(bytes(css.readAll()).decode(),alpha.value()))
        if table.currentRow()>=0:select(table.currentRow())
        if report.property('sourceHtml'):
            report.setHtml(report.property('sourceHtml').replace(report.property('sourceAccent'),accent))
        body.update()
    custom.clicked.connect(import_image);adaptive.toggled.connect(style)
    colors.currentIndexChanged.connect(style);alpha.valueChanged.connect(style);art.currentIndexChanged.connect(background);light.valueChanged.connect(lambda:body.update());blur.valueChanged.connect(render_art);background();stack.setCurrentIndex(6);w._refs=(tray,bar,timer,shortcut,config)
