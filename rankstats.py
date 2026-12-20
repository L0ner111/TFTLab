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
CACHE = Path('rank_stats_cache.json')
COLUMNS = ['名称', '出场率', '平均排名', '前四率', '登顶率', '三星率', '三星排名']


def validate(data):
    if not re.fullmatch(r'19\.\d+[a-z]?', data['patch']) or data['totalEntries'] <= 0:
        raise ValueError('版本或样本异常')
    datetime.fromtimestamp(data['lastUpdated'])
    if len(data['units']) < 70 or len(data['items']) < 70:
        raise ValueError('数据不完整')
    items = {row['itemId'] for row in data['items']}
    if len(items) != len(data['items']) or not items.issubset(CATALOG):
        raise ValueError('装备目录不兼容')
    for key, row in data['units'].items():
        if key not in CATALOG or not 0 <= row['starCount'] <= row['count'] or not 0 <= row['starPlace'] <= 8:
            raise ValueError('弈子数据不兼容')
        if not isinstance(row['topItems'], list) or not all(isinstance(item, str) and item in CATALOG for item in row['topItems']):
            raise ValueError('装备数据异常')
    for row in data['items']:
        if not isinstance(row['topUsers'], list) or not all(
            isinstance(pair, list) and len(pair) == 2 and isinstance(pair[0], str) and pair[0] in CATALOG
            for pair in row['topUsers']
        ):
            raise ValueError('推荐数据异常')
    for row in [*data['units'].values(), *data['items']]:
        if row['count'] <= 0 or not 1 <= row['place'] <= 8 or not 0 <= row['won'] <= row['top4'] <= 100:
            raise ValueError('统计异常')
    return data


def fetch_stats():
    with urlopen('https://tactics.tools/zh/units', timeout=18) as response:
        html = response.read(6_000_000).decode('utf8')
    page = json.loads(html.split('id="__NEXT_DATA__" type="application/json">')[1].split('</script>')[0])['props']['pageProps']
    if page['aperture']['rankGroup'] != 1 or page['aperture']['queue'] != 1100:
        raise ValueError('段位或模式改变')
    raw = page['statsData']
    data = {key: raw[key] for key in ('units', 'items', 'totalEntries', 'lastUpdated')}
    data['patch'] = re.search(r'Patch (19\.\d+[a-z]?)</title>', html)[1]
    return validate(data)


class StatsStore(QObject):
    received = Signal(object)
    changed = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        initial = validate(json.loads(Path('rank_stats.json').read_text('utf8')))
        self.versions = {initial['patch']: initial}
        if CACHE.exists():
            try:
                for data in json.loads(CACHE.read_text('utf8')):
                    self.merge(validate(data))
            except (ValueError, KeyError, TypeError, OSError, OverflowError):
                pass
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
                save(CACHE, list(self.versions.values()))
                self.message = '已同步'
            except OSError:
                self.message = '已更新，缓存写入失败'
        else:
            self.message = '更新失败，使用本地数据'
        self.changed.emit()


@lru_cache(None)
def icon(key):
    return QIcon('icons/' + CATALOG[key][1] + '.png')


def display(column, value):
    if value is None:
        return '—'
    suffix = {1: '/8', 3: '%', 4: '%', 5: '%'}.get(column, '')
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
        ui.line(box, self.search, self.patch, '钻石及以上', self.category, self.update_button).setStretch(0, 1)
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
        headers = ['弈子' if heroes else '装备', *COLUMNS[1:7 if heroes else 5], '推荐装备' if heroes else '推荐弈子']
        table = self.table = QTableWidget(0, len(headers))
        box.addWidget(table, 1)
        table.setHorizontalHeaderLabels(headers)
        table.horizontalHeaderItem(1).setToolTip('每 8 名玩家中的平均出场次数')
        table.horizontalHeaderItem(len(headers)-1).setToolTip('展示来源提供的最多 5 项推荐，— 表示暂无推荐')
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
        from statdetails import DetailDialog, DetailStore
        if not hasattr(self.store, 'details'):
            self.store.details = DetailStore(self.store)
        if not 0 <= row < len(self.rows):
            return
        dialog = DetailDialog(self, self.rows[row][-1])
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.open()
        return dialog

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
                title.setText(best[i][0])
                bar.setValue(round(1000*best[i][column]/maximum))
                value.setText(display(column, best[i][column]))

    def populate(self):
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
            values = [name, 8*r['count']/data['totalEntries'], r['place'], r['top4'], r['won']]
            if self.heroes:
                values.extend([100*r['starCount']/r['count'], r['starPlace'] if r['starCount'] else None])
            rows.append((*values, key))
        rows.sort(key=lambda row:row[self.column] or 0, reverse=self.descending)
        rows.sort(key=lambda row:row[self.column] is None)
        self.rows = rows
        self.empty.setText('' if rows else '没有匹配结果，请调整搜索或筛选条件')
        updated = datetime.fromtimestamp(data['lastUpdated']).strftime('%m-%d %H:%M')
        self.summary.setText(f"Tactics.tools  ·  {data['totalEntries']:,} 条排位记录  ·  更新于 {updated}  ·  显示 {len(rows)} / {len(entries)}")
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
                image.setToolTip(CATALOG[pick][0])
                layout.addWidget(image)
            if not layout.count():
                layout.addWidget(QLabel('—'))
            layout.setAlignment(Qt.AlignCenter)
            table.setCellWidget(index, len(row)-1, strip)
        table.setUpdatesEnabled(True)
        self.draw_chart()
