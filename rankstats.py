"""Ranked unit and item statistics shared by the two desktop views."""
import json
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from threading import Thread
from urllib.request import urlopen

from PySide6.QtCore import QObject, QSize, Qt, Signal, Slot, QSignalBlocker
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QAbstractItemView, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QProgressBar, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget)
from updates import save

CATALOG = json.loads(Path('stats_catalog.json').read_text('utf8'))
CACHE = Path('metatft_stats.json')
COLUMNS = ['名称', '样本量', '平均排名', '前四率', '登顶率', '三星率', '三星排名']


from metatft import explore as fetch_stats

class StatsStore(QObject):
    received = Signal(object)
    changed = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.versions={}
        try:
            data=json.loads(CACHE.read_text('utf8'))
            if data['patch']=='S19' and all(data.get(k) for k in ('units','items','builds','lastUpdated','totalEntries')):self.merge(data)
        except (ValueError,KeyError,TypeError,OSError):pass
        self.received.connect(self.finish)
        self.message = ''
        self.busy = False

    def merge(self, data):
        patch = data['patch']
        if self.versions.get(patch, {}).get('lastUpdated', 0) < data['lastUpdated']:
            self.versions[patch] = data

    def refresh(self):
        if self.busy:
            return
        self.busy = True
        self.message = '正在更新…'
        self.changed.emit()
        Thread(target=self.download, daemon=True).start()

    def download(self):
        try:
            data = fetch_stats()
        except Exception:
            data = None
        self.received.emit(data)

    @Slot(object)
    def finish(self, data):
        self.busy = False
        if data:
            self.merge(data)
            try:
                save(CACHE, data)
                self.message = '已同步'
            except OSError:
                self.message = '已更新，缓存写入失败'
        else:
            self.message = '同步失败，请稍后重试'
        self.changed.emit()


@lru_cache(None)
def icon(key):
    from skin import framed
    _,path,group,_=CATALOG[key]
    cost=int(group.split()[0]) if group.endswith(' 费') else None
    return QIcon(framed('icons/'+path+'.png',cost))


def display(column, value):
    if value is None:
        return '—'
    if column==1:return f'{value:,}'
    suffix = {3: '%', 4: '%', 5: '%'}.get(column, '')
    return f'{value:.2f}{suffix}'


class StatsPage(QWidget):
    def __init__(self, store, heroes, ui):
        super().__init__()
        self.ui = ui
        self.store = store
        self.heroes = heroes
        self.column = 1
        self.descending = True
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(12)
        self.summary = ui.label('', 'sub')
        self.status = ui.label('', 'gold')
        ui.line(box, self.summary, 1, self.status)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText('搜索名称、外号、拼音或羁绊，多个关键词用逗号分隔' if heroes else '搜索装备名称、外号或拼音，多个关键词用逗号分隔')
        self.patch = ui.combo([])
        groups = sorted({v[2] for v in CATALOG.values() if v[2].endswith(' 费')}) if heroes else ['普通装备','转职纹章','奥恩神器','光明装备','其他装备']
        self.category = ui.combo(['全部费用' if heroes else '装备类型', *groups])
        self.update_button = ui.button('更新数据', store.refresh)
        ui.line(box, self.search, self.patch, '排位 1100', self.category, ui.button("羁绊与段位",lambda:self.show_stats("overview")), self.update_button).setStretch(0, 1)
        self.toggle = ui.button('展开数据可视化  ▾', self.expand)
        self.toggle.setCheckable(True)
        self.metric_box = ui.combo(COLUMNS[1:7 if heroes else 5])
        self.metric_box.hide()
        self.empty = ui.label('', 'sub')
        ui.line(box, self.toggle, self.metric_box, 1, self.empty)
        self.chart = QWidget()
        grid = QGridLayout(self.chart)
        grid.setContentsMargins(0, 0, 0, 0)
        self.bars = []
        for index in range(5):
            title, bar, value = QLabel(), QProgressBar(), QLabel()
            bar.setTextVisible(False)
            bar.setRange(0, 1000)
            bar.setFixedHeight(7)
            grid.addWidget(title, index, 0)
            grid.addWidget(bar, index, 1)
            grid.addWidget(value, index, 2)
            self.bars.append((title, bar, value))
        grid.setColumnStretch(1, 1)
        self.chart.hide()
        box.addWidget(self.chart)
        headers = ['弈子' if heroes else '装备', *COLUMNS[1:7 if heroes else 5], '热门三件套' if heroes else '组合常客']
        table = self.table = QTableWidget(0, len(headers))
        if heroes:table.setItemDelegateForColumn(0,ui.HeroText(table))
        box.addWidget(table, 1)
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeaderItem(1).setToolTip('按接口返回的分组样本累加')
        table.horizontalHeaderItem(len(headers)-1).setToolTip('按三件套样本数排序，点击查看组合')
        table.setIconSize(QSize(34, 34))
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.setSelectionMode(QAbstractItemView.SingleSelection)
        table.setShowGrid(False)
        table.setAlternatingRowColors(True)
        table.verticalHeader().hide()
        table.verticalHeader().setDefaultSectionSize(54)
        header = table.horizontalHeader()
        header.setMinimumSectionSize(82)
        header.setSectionResizeMode(QHeaderView.Stretch)
        for col, width in [(0, 210 if heroes else 252), (len(headers)-1, 206)]:
            header.setSectionResizeMode(col, QHeaderView.Fixed)
            table.setColumnWidth(col, width)
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.sectionClicked.connect(self.sort)
        table.setCursor(Qt.PointingHandCursor)
        table.cellClicked.connect(self.open_detail)
        table.cellActivated.connect(self.open_detail)
        table.horizontalHeaderItem(1).setToolTip('每 8 名玩家平均出现次数')
        if heroes:
            table.horizontalHeaderItem(5).setToolTip('三星样本数 ÷ 该弈子出场样本数')
        self.category.currentIndexChanged.connect(self.populate)
        self.patch.currentIndexChanged.connect(self.populate)
        self.search.textChanged.connect(self.populate)
        self.metric_box.currentIndexChanged.connect(self.draw_chart)
        store.changed.connect(self.sync)
        self.sync()

    def open_detail(self, row, column=0):
        if 0<=row<len(self.rows):return self.show_stats(self.rows[row][-1])

    def show_stats(self,key):
        from PySide6.QtWidgets import QDialog,QTextBrowser
        from html import escape
        if not self.store.versions:return
        data=self.store.versions['S19']
        dialog=QDialog(self);dialog.resize(740,540);dialog.setWindowTitle('MetaTFT · 排位 1100')
        text=QTextBrowser();QVBoxLayout(dialog).addWidget(text)
        if key=='overview':
            lines=['段位样本数','　'.join(f'{escape(k)} {n:,}' for k,n in data['rank']),'羁绊 · 激活档位 / 样本 / 均排 / 前四率']
            lines.extend(f'{k} · 第{s}档　{n:,}　{avg:.2f}　{four:.2f}%' for k,s,n,avg,four in sorted(data['traits'],key=lambda x:-x[2]))
        else:
            lines=[self.ui.prose(CATALOG[key][0]) if self.heroes else escape(CATALOG[key][0])]
            lines[0]+=' · 热门三件套 / 样本 / 均排 / 前四率 / 登顶率'
            for unit,ids,n,avg,four,win in data['builds']:
                if key==unit or key in ids:
                    lines.append(self.ui.prose(CATALOG[unit][0])+' · '+' · '.join(escape(CATALOG[i][0]) for i in ids)+f'　{n:,}　{avg:.2f}　{four:.2f}%　{win:.2f}%')
            if len(lines)==1:lines.append('当前热门组合中没有相关记录')
        text.setHtml('<br><br>'.join(lines));dialog.setAttribute(Qt.WA_DeleteOnClose);dialog.open();return dialog

    def sync(self):
        self.update_button.setEnabled(not self.store.busy)
        self.status.setText(self.store.message)
        versions = sorted(self.store.versions, key=lambda k: self.store.versions[k]['lastUpdated'], reverse=True)
        if self.patch.count() != len(versions):
            with QSignalBlocker(self.patch):
                self.patch.clear()
                for key in versions:
                    self.patch.addItem('版本 '+key, key)
        self.populate()

    def sort(self, column):
        if column < self.table.columnCount()-1:
            self.descending = not self.descending if self.column == column else column not in (0, 2, 6)
            self.column = column
        self.populate()

    def expand(self, checked):
        self.toggle.setText('收起数据可视化  ▴' if checked else '展开数据可视化  ▾')
        self.metric_box.setVisible(checked)
        self.chart.setVisible(checked)
        self.draw_chart()

    def draw_chart(self):
        if not self.toggle.isChecked():
            return
        column = self.metric_box.currentIndex()+1
        best = sorted((r for r in self.rows if r[column] is not None), key=lambda r:r[column], reverse=column not in (2,6))[:5]
        maximum = max((r[column] for r in best), default=0) or 1
        for i, widgets in enumerate(self.bars):
            for widget in widgets:
                widget.setVisible(i < len(best))
            if i < len(best):
                title, bar, value = widgets
                title.setText(self.ui.prose(best[i][0]) if self.heroes else best[i][0])
                bar.setValue(round(1000*best[i][column]/maximum))
                value.setText(display(column, best[i][column]))

    def populate(self):
        if not self.store.versions:
            self.rows=[];self.summary.setText('请点击更新数据加载 MetaTFT 统计');return
        data = self.store.versions[self.patch.currentData()]
        entries = data['units'] if self.heroes else {r['itemId']:r for r in data['items']}
        terms = [q.strip().casefold() for q in re.split('[,，]', self.search.text()) if q.strip()]
        rows = []
        for key, r in entries.items():
            if key not in CATALOG:
                continue
            name, _, group, aliases = CATALOG[key]
            if self.category.currentIndex() and group != self.category.currentText():
                continue
            if terms and not any(q in (name+' '+aliases).casefold() for q in terms):
                continue
            values = [name, r['count'], r['place'], r['top4'], r['won']]
            if self.heroes:
                values.extend([100*r['starCount']/r['count'], r['starPlace'] if r['starCount'] else None])
            rows.append((*values, key))
        rows.sort(key=lambda row:row[self.column] or 0, reverse=self.descending)
        rows.sort(key=lambda row:row[self.column] is None)
        self.rows = rows
        self.empty.setText('' if rows else '没有匹配结果，请调整搜索或筛选条件')
        updated = datetime.fromtimestamp(data['lastUpdated']).strftime('%m-%d %H:%M')
        self.summary.setText(f"MetaTFT  ·  {data['totalEntries']:,} 条排位记录  ·  同步于 {updated}  ·  显示 {len(rows)} / {len(entries)}")
        table = self.table
        table.horizontalHeader().setSortIndicator(self.column, Qt.DescendingOrder if self.descending else Qt.AscendingOrder)
        table.setUpdatesEnabled(False)
        table.setRowCount(0)
        table.setRowCount(len(rows))
        for index, row in enumerate(rows):
            key = row[-1]
            raw = entries[key]
            name, _, group, aliases = CATALOG[key]
            first = QTableWidgetItem(icon(key), name)
            first.setToolTip(f"{name} · {group} · {raw['count']:,} 次")
            table.setItem(index, 0, first)
            for col, number in enumerate(row[1:-1], 1):
                cell = QTableWidgetItem(display(col, number))
                cell.setTextAlignment(Qt.AlignCenter)
                if col in (5,6):
                    cell.setToolTip(f"三星样本 {raw['starCount']:,} 次")
                table.setItem(index, col, cell)
            picks = raw['topItems'] if self.heroes else [pair[0] for pair in raw['topUsers']]
            strip = QWidget()
            layout = QHBoxLayout(strip)
            layout.setContentsMargins(0,0,0,0)
            layout.setSpacing(5)
            for pick in picks[:5]:
                if pick not in CATALOG:
                    continue
                image = QLabel()
                image.setPixmap(icon(pick).pixmap(32,32))
                image.setToolTip(CATALOG[pick][0] if self.heroes else self.ui.prose(CATALOG[pick][0]))
                layout.addWidget(image)
            if not layout.count():
                layout.addWidget(QLabel('—'))
            layout.setAlignment(Qt.AlignCenter)
            table.setCellWidget(index, len(row)-1, strip)
        table.setUpdatesEnabled(True)
        self.draw_chart()
