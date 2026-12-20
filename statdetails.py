"""Unit and item drill-down statistics and the shared detail dialog."""
import json
import math
import re
from pathlib import Path
from threading import Thread
from urllib.request import urlopen
from zipfile import ZipFile, BadZipFile

from PySide6.QtCore import QObject, Qt, Signal, Slot
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QDialog, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QTableWidget,
    QFrame, QSizeGrip, QTableWidgetItem, QTabBar, QVBoxLayout, QWidget)

from rankstats import CATALOG, icon
from updates import save

CACHE = Path('rank_details_cache.json')
TRAITS = json.loads(Path('stats_traits.json').read_text('utf8'))


def payload(html, key, hero, star, patch):
    page = json.loads(html.split('id="__NEXT_DATA__" type="application/json">')[1].split('</script>')[0])['props']['pageProps']
    aperture = page['aperture']
    actual_patch = re.search(r'Patch (19\.\d+[a-z]?)</title>', html)[1]
    if actual_patch != patch or aperture['rankGroup'] != 1 or aperture['queue'] != 1100:
        raise ValueError('统计版本或范围不一致')
    if page['unitId' if hero else 'itemId'] != key or (hero and page['starLevel'] != star):
        raise ValueError('详情对象不一致')
    data = page['unitData' if hero else 'itemData']
    data = {k: data[k] for k in ('base', 'placeDistribution', 'units', 'items', 'traits', 'itemTrios') if k in data}
    if not hero:
        data['itemTrios'] = []
    record = dict(key=key, hero=hero, star=star, patch=patch, data=data)
    return validate(record)


def validate(record):
    key = record['key']
    if key not in CATALOG or type(record['hero']) is not bool or record['star'] not in range(4):
        raise ValueError('详情目录不兼容')
    if not re.fullmatch(r'19\.\d+[a-z]?', record['patch']):
        raise ValueError('详情版本异常')
    data = record['data']
    distribution = data['placeDistribution']
    if len(distribution) != 8 or any(type(n) is not int or n < 0 for n in distribution):
        raise ValueError('名次分布异常')
    if not 0 <= data['base']['rate'] < 100 or data['base']['count'] != sum(distribution):
        raise ValueError('名次样本不一致')
    for group in ('units', 'items', 'itemTrios', 'traits'):
        for row in data[group]:
            ids = row.get('items', row.get('id'))
            if group == 'traits':
                if not isinstance(ids, list) or len(ids) != 2 or not isinstance(ids[0], str) or type(ids[1]) is not int:
                    raise ValueError('羁绊数据不兼容')
            elif group == 'itemTrios':
                if not isinstance(ids, list) or len(ids) != 3 or not all(isinstance(k, str) for k in ids):
                    raise ValueError('三件套数据不兼容')
            elif not isinstance(ids, str):
                raise ValueError('搭配数据不兼容')
    for row in [data['base'], *data['units'], *data['items'], *data['traits'], *data['itemTrios']]:
        if row['count'] <= 0 or not 1 <= row['place'] <= 8 or not 0 <= row['won'] <= row['top4'] <= 100:
            raise ValueError('搭配统计异常')
        for metric in ('delta', 'delta2'):
            if row.get(metric) is not None and not math.isfinite(row[metric]):
                raise ValueError('名次差异常')
    return record


class DetailStore(QObject):
    ready = Signal(object, object)

    def __init__(self, parent):
        super().__init__(parent)
        self.records = {}
        try:
            for record in json.loads(CACHE.read_text('utf8')):
                self.put(validate(record))
        except (ValueError, KeyError, TypeError, OSError, AttributeError):
            pass
        self.pending = set()
        self.ready.connect(self.finish)

    def put(self, record):
        identity = (record['patch'], record['key'], record['hero'], record['star'])
        self.records[identity] = record

    def lookup(self, identity):
        if identity in self.records:
            return self.records[identity]
        patch, key, hero, star = identity
        try:
            with ZipFile('rank_details.zip') as archive:
                record = validate(json.loads(archive.read(f'{patch}/{key}-{star}.json')))
            if record['hero'] == hero and record['key'] == key and record['patch'] == patch and record['star'] == star:
                return record
        except (ValueError, KeyError, TypeError, OSError, BadZipFile, AttributeError):
            return None

    def request(self, identity):
        if identity in self.pending:
            return
        self.pending.add(identity)
        Thread(target=self.download, args=(identity,), daemon=True).start()

    def download(self, identity):
        patch, key, hero, star = identity
        url = 'https://tactics.tools/zh/' + ('units/' + key.lower() if hero else 'items/' + key)
        if hero and star:
            url += '/' + str(star)
        try:
            with urlopen(url, timeout=15) as response:
                record = payload(response.read(6_000_000).decode('utf8'), key, hero, star, patch)
        except Exception:
            record = None
        self.ready.emit(identity, record)

    @Slot(object, object)
    def finish(self, identity, record):
        self.pending.discard(identity)
        if record:
            self.put(record)
            try:
                save(CACHE, list(self.records.values()))
            except OSError:
                pass


class Distribution(QWidget):
    def __init__(self):
        super().__init__()
        self.values = [0] * 8
        self.setMinimumHeight(122)
        self.setMinimumWidth(320)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        if not any(self.values):
            painter.drawText(self.rect(), Qt.AlignCenter, '暂无名次分布')
            return
        total = sum(self.values)
        maximum = max(self.values) or 1
        width = self.width() / 8
        height = self.height() - 47
        for i, count in enumerate(self.values):
            left = round(i * width + 4)
            bar_height = round(height * count / maximum)
            painter.fillRect(left, self.height() - 24 - bar_height, round(width - 8), bar_height,
                             QColor('#dbb66e' if i == 0 else '#97794f' if i < 4 else '#777875'))
            painter.setPen(QColor('#f5f1eb'))
            painter.drawText(left - 3, self.height() - 46 - bar_height, round(width), 20,
                             Qt.AlignCenter, f'{100 * count / total:.1f}%')
            painter.drawText(left - 3, self.height() - 21, round(width), 20, Qt.AlignCenter, f'{i + 1}名')


class DetailDialog(QDialog):
    def __init__(self, page, key):
        super().__init__(page.window())
        self.ui = page.ui
        self.store = page.store.details
        self.patch = page.patch.currentData()
        self.key, self.hero, self.star = key, page.heroes, 0
        self.record = None
        self.setWindowTitle(CATALOG[key][0] + ' · 数据详情')
        self.setObjectName('statsDetail')
        self.setWindowFlag(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        size = self.screen().availableGeometry().size()
        self.resize(min(1200, size.width() - 70), min(860, size.height() - 70))
        self.setMinimumSize(850, 600)
        shell = QVBoxLayout(self)
        shell.setContentsMargins(0, 0, 0, 0)
        panel = QFrame()
        panel.setObjectName('statsPanel')
        shell.addWidget(panel)
        box = QVBoxLayout(panel)
        box.setContentsMargins(22, 16, 22, 12)
        box.setSpacing(14)
        title = self.ui.Drag(CATALOG[key][0])
        title.setObjectName('h2')
        image = QLabel()
        image.setPixmap(icon(key).pixmap(40, 40))
        self.refresh_button = self.ui.button('更新详情', lambda: self.load(True))
        self.refresh_button.setAutoDefault(False)
        back = self.ui.button('‹ 返回', self.accept)
        back.setAutoDefault(False)
        heading = self.ui.line(box, back, image, title)
        heading.setStretch(2, 1)
        self.status = self.ui.label('', 'sub')
        box.addWidget(self.status)
        if self.hero:
            stars = heading
            group = QButtonGroup(self)
            for number, text in enumerate(('全部星级', '1星', '2星', '3星')):
                button = self.ui.button(text)
                button.setAutoDefault(False)
                button.setCheckable(True)
                button.setChecked(number == 0)
                group.addButton(button, number)
                stars.addWidget(button)
            group.idClicked.connect(self.change_star)
        heading.addWidget(self.refresh_button)
        close = self.ui.button('×', self.reject, 'detailClose')
        close.setAutoDefault(False)
        close.setAccessibleName('关闭详情')
        close.setToolTip('关闭详情 (Esc)')
        close.setFixedSize(36, 36)
        heading.addWidget(close)
        summary = QHBoxLayout()
        box.addLayout(summary)
        stats = QVBoxLayout()
        summary.addLayout(stats, 1)
        stats.addWidget(self.ui.label('数据概览', 'h2'))
        self.metrics = []
        grid = QGridLayout()
        stats.addLayout(grid, 1)
        for i, caption in enumerate(('样本数', '出场率', '前四率', '登顶率', '平均排名')):
            value = self.ui.label('—', 'gold')
            self.metrics.append(value)
            grid.addWidget(value, 0, i, Qt.AlignHCenter | Qt.AlignBottom)
            grid.addWidget(self.ui.label(caption, 'sub'), 1, i, Qt.AlignHCenter | Qt.AlignTop)
        self.metrics[1].setToolTip('每 8 名玩家的平均出现次数换算为百分比')
        dist = QVBoxLayout()
        summary.addLayout(dist, 1)
        dist.addWidget(self.ui.label('排名分布', 'h2'))
        self.distribution = Distribution()
        dist.addWidget(self.distribution)
        self.tabs = QTabBar()
        self.tabs.setDrawBase(False)
        self.groups = ['itemTrios', 'items', 'units', 'traits'] if self.hero else ['units', 'items', 'traits']
        for text in (['三神装', '装备', '弈子', '羁绊'] if self.hero else ['弈子', '装备', '羁绊']):
            self.tabs.addTab(text)
        box.addWidget(self.tabs)
        self.search = QLineEdit()
        self.search.setPlaceholderText('搜索名称、拼音或外号，多个关键词用逗号分隔')
        self.search.setClearButtonEnabled(True)
        self.category = self.ui.combo([])
        self.minimum = self.ui.combo(['自动门槛', '最小样本 300', '最小样本 100', '最小样本 30', '全部样本'])
        self.minimum.setToolTip('自动模式从 300、100、30、全部中选择有结果的最高门槛')
        self.ui.line(box, self.search, self.category, self.minimum).setStretch(0, 1)
        self.table = QTableWidget()
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(52)
        self.table.horizontalHeader().setSectionsClickable(True)
        self.table.horizontalHeader().sectionClicked.connect(self.sort)
        box.addWidget(self.table, 1)
        self.empty = self.ui.label('', 'sub')
        self.ui.line(box, self.empty, 1, QSizeGrip(self))
        self.sort_column, self.descending = 1, True
        self.tabs.currentChanged.connect(self.change_tab)
        self.search.textChanged.connect(self.populate)
        self.category.currentIndexChanged.connect(self.populate)
        self.minimum.currentIndexChanged.connect(self.populate)
        self.store.ready.connect(self.received)
        self.search.returnPressed.connect(self.populate)
        self.change_tab()
        self.load()
        self.search.setFocus()

    def identity(self):
        return self.patch, self.key, self.hero, self.star

    def change_star(self, number):
        self.star = number
        self.load()

    def load(self, refresh=False):
        self.record = self.store.lookup(self.identity())
        self.render()
        if refresh or not self.record:
            self.status.setText(f'{self.patch} · 钻石及以上 · 正在加载详情…')
            self.refresh_button.setEnabled(False)
            self.store.request(self.identity())

    def received(self, identity, record):
        if identity != self.identity():
            return
        self.refresh_button.setEnabled(True)
        if record:
            self.record = record
            self.render()
        else:
            self.status.setText(f'{self.patch} · 详情获取失败，请点击更新详情重试' + (' · 当前显示缓存数据' if self.record else ''))

    def render(self):
        self.refresh_button.setEnabled(self.identity() not in self.store.pending)
        if self.record:
            base = self.record['data']['base']
            values = [f"{base['count']:,}", f"{base['rate'] * 12.5:.1f}%", f"{base['top4']:.1f}%",
                      f"{base['won']:.1f}%", f"{base['place']:.2f}"]
            for label, value in zip(self.metrics, values):
                label.setText(value)
            self.distribution.values = self.record['data']['placeDistribution']
            self.status.setText(f'{self.patch} · 钻石及以上排位 · Tactics.tools · 详情与榜单的采样时间可能不同')
        else:
            self.minimum.setItemText(0, '自动门槛')
            for label in self.metrics:
                label.setText('—')
            self.distribution.values = [0] * 8
        self.distribution.update()
        self.populate()

    def change_tab(self):
        group = self.groups[self.tabs.currentIndex()]
        self.category.blockSignals(True)
        self.category.clear()
        if group == 'units':
            fees = sorted({v[2] for v in CATALOG.values() if v[2].endswith(' 费')})
            self.category.addItems(['全部费用', *fees])
        elif group == 'traits':
            self.category.addItem('全部羁绊')
        else:
            self.category.addItems(['全部类型', '普通装备', '转职纹章', '奥恩神器', '光明装备', '其他装备'])
        self.category.setEnabled(group != 'traits')
        self.category.blockSignals(False)
        self.sort_column, self.descending = 1, True
        self.populate()

    def sort(self, column):
        self.descending = not self.descending if self.sort_column == column else column in (1, 2, 6, 7)
        self.sort_column = column
        self.populate()

    def populate(self):
        group = self.groups[self.tabs.currentIndex()]
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([{'itemTrios':'三神装', 'items':'装备', 'units':'弈子', 'traits':'羁绊'}[group],
                                             '样本数', '出场率', '平均排名', '名次差', '相对名次差', '前四率', '登顶率'])
        rate_label = '搭配样本数 ÷ 当前弈子样本数' if self.hero else '每 8 个该装备样本中的搭配次数'
        self.table.horizontalHeaderItem(2).setToolTip(rate_label)
        self.table.horizontalHeaderItem(4).setToolTip('相对当前对象平均排名的变化，负值表示排名更靠前')
        self.table.setColumnHidden(5, self.hero)
        self.table.horizontalHeaderItem(5).setToolTip('相对搭配对象单独统计的名次差，由来源提供')
        rows = []
        terms = [t.strip().casefold() for t in re.split('[,，]', self.search.text()) if t.strip()]
        if self.record:
            base = self.record['data']['base']
            entries = self.record['data'][group]
            thresholds = (300, 100, 30, 0)
            largest = max((entry['count'] for entry in entries), default=0)
            automatic = next(limit for limit in thresholds if largest >= limit)
            self.minimum.setItemText(0, f'自动门槛 · {automatic or "全部"}')
            minimum = (automatic, *thresholds)[self.minimum.currentIndex()]
            for raw in entries:
                keys = raw.get('items', raw.get('id'))
                if group == 'traits':
                    trait, tier = keys
                    info = TRAITS.get(trait)
                    name = (info['name'] + ' ' + str(info['levels'].get(str(tier), f'档位{tier}'))) if info else trait + f' 档位{tier}'
                    picks = []
                    search = name + ' ' + (info.get('aliases', '') if info else '')
                else:
                    picks = keys if isinstance(keys, list) else [keys]
                    name = ' + '.join(CATALOG.get(k, [k])[0] for k in picks)
                    search = name + ' ' + ' '.join(CATALOG[k][3] for k in picks if k in CATALOG)
                if raw['count'] < minimum:
                    continue
                if self.category.currentIndex() and not any(k in CATALOG and CATALOG[k][2] == self.category.currentText() for k in picks):
                    continue
                if terms and not any(t in search.casefold() for t in terms):
                    continue
                delta = raw['place'] - base['place']
                rate = (100 if self.hero else 8) * raw['count'] / base['count']
                values = [name, raw['count'], rate, raw['place'], delta, raw.get('delta'), raw['top4'], raw['won']]
                rows.append((values, picks))
        col = self.sort_column
        rows.sort(key=lambda r: r[0][col] if r[0][col] is not None else 0, reverse=self.descending)
        rows.sort(key=lambda r: r[0][col] is None)
        self.table.setUpdatesEnabled(False)
        self.table.setRowCount(0)
        self.table.setRowCount(len(rows))
        for index, (values, picks) in enumerate(rows):
            self.table.setItem(index, 0, QTableWidgetItem('' if picks else values[0]))
            if picks:
                strip = QWidget()
                layout = QHBoxLayout(strip)
                layout.setContentsMargins(6, 0, 6, 0)
                layout.setSpacing(5)
                for key in picks:
                    image = QLabel()
                    if key in CATALOG:
                        image.setPixmap(icon(key).pixmap(32, 32))
                        image.setToolTip(CATALOG[key][0])
                    else:
                        image.setText('?')
                        image.setToolTip(key)
                    layout.addWidget(image)
                if len(picks) == 1:
                    layout.addWidget(QLabel(values[0]), 1)
                else:
                    layout.addStretch()
                strip.setToolTip(values[0])
                self.table.setCellWidget(index, 0, strip)
            for column, value in enumerate(values[1:], 1):
                if value is None:
                    text = '—'
                elif column == 1:
                    text = f'{value:,}'
                elif column in (4, 5):
                    text = f'{value:+.2f}'
                elif column == 2 and not self.hero:
                    text = f'{value:.2f}/8'
                else:
                    text = f'{value:.2f}' + ('%' if column in (2, 6, 7) else '')
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(index, column, item)
        header = self.table.horizontalHeader()
        header.setMinimumSectionSize(70)
        header.setSectionResizeMode(QHeaderView.Stretch)
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        self.table.setColumnWidth(0, 225)
        header.setSortIndicatorShown(True)
        header.setSortIndicator(col, Qt.DescendingOrder if self.descending else Qt.AscendingOrder)
        self.table.setUpdatesEnabled(True)
        self.table.scrollToTop()
        self.empty.setText(f'共 {len(rows)} 项 · 出场率按{rate_label}计算' if rows else '暂无匹配数据，可调整最小样本数或搜索条件')
