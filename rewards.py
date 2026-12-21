from functools import lru_cache
from PySide6.QtCore import Qt, QRectF, QUrl
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QTextDocument

from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPushButton,
                               QSpinBox, QTextBrowser, QVBoxLayout, QWidget)

# S19, 2026-12-16. Each tier currently has equally likely outcomes.
# https://lolchess.gg/rewards/set19/true-damage?hl=en
# https://op.gg/zh-cn/tft/game-guide/rewards
REWARDS = {
    0: ['装备拆卸器', '装备重铸器'],
    30: ['2 金', '随机二费卡', '奇亚娜'],
    60: ['二费卡 + 三费卡', '5 金', '次级英雄复制器'],
    100: ['随机散件', '9 金', '三费卡 ×3', '3 金 + 三费卡 ×2'],
    150: ['6 金 + 三费卡 ×2', '5 金 + 次级英雄复制器', '散件 + 4 金', '奇亚娜 + 艾克 + 散件'],
    225: ['2 金 + 随机纹章', '散件 + 四费卡 + 4 金', '散件 ×2', '散件 + 12 金'],
    300: ['散件 ×2 + 10 金', '四费卡 ×2 + 1 金 + 散件', '成装 + 10 金 + 重铸器',
          '真实伤害纹章 + 2 金 + 散件'],
    400: ['散件 ×4 + 8 金', '四费卡 ×2 + 幸运装备宝箱 + 成装', '金铲铲 + 金锅锅 + 15 金',
          '真实伤害纹章 + 散件 ×2 + 五费卡 ×2', '神器锻造器 + 成装 + 4 金'],
    500: ['55 金 + 光明幸运装备宝箱', '金铲铲冠冕 + 10 金 + 光明幸运装备宝箱',
          '五费卡 ×2 + 光明幸运装备宝箱 + 光明装备 + 重铸器', '成装锻造器 ×2 + 8 金 + 光明幸运装备宝箱'],
    600: ['金铲铲冠冕 + 25 金 + 幸运装备宝箱 + 光明幸运装备宝箱 + 拆卸器',
          '同一五费卡 ×3 + 10 金 + 光明幸运装备宝箱 + 成装 ×3 + 拆卸器',
          '亚索 ×3 + 永恩 ×3 + 正义之手 + 光明斯特拉克的挑战护手 + 水银 + 20 金 + 拆卸器 ×2',
          '真伤阿卡丽 ×3 + 光明无尽之刃 + 30 金 + 成装锻造器 ×2 + 拆卸器'],
    800: ['努努和威朗普 ×3 + 连指手套 + 飞升护符 + 金铲铲冠冕 ×2 + 光明幸运装备宝箱 ×2 + 50 金',
          '光明装备 ×5 + 金制拆卸器 + 拆卸器 ×5 + 30 金 + 同一五费卡 ×3',
          '蔚 ×3 + 真伤阿卡丽 ×3 + 光明无尽之刃 + 光明正义之手 + 光明夜之锋刃 + 45 金 + 金铲铲冠冕'],
    1000: ['100 金 + 英雄复制器 ×8 + 光明装备 ×3 + 随机战略家装备',
           '同一五费卡 ×9 + 随机战略家装备 + 光明蓝霸符'],
}


PORTRAITS = dict(zip(('奇亚娜','艾克','亚索','永恩','真伤阿卡丽','努努和威朗普','蔚'),
                     ('qiyana','ekko','yasuo','yone','akali','nunu','vi')))
ART = {name: f'icons/s19/{key}.png' for name,key in PORTRAITS.items()}
ART.update({
    '真实伤害纹章':'icons/s19/emblems/emblem-true-damage.png',
    '正义之手':'icons/hand_of_justice.png', '水银':'icons/quicksilver.png',
    '斯特拉克的挑战护手':'icons/steraks.png', '无尽之刃':'icons/infinity_edge.png',
    '夜之锋刃':'icons/edge_of_night.png', '蓝霸符':'icons/blue_buff.png',
})
SYMBOLS = {
    '金':'$', '二费卡':'2', '三费卡':'3', '四费卡':'4', '五费卡':'5', '同一五费卡':'5★',
    '装备重铸器':'↻', '重铸器':'↻',
    '次级英雄复制器':'♙+', '英雄复制器':'♟+', '散件':'◆', '纹章':'✧', '成装':'⚔',
    '金铲铲':'铲', '金锅锅':'锅', '金铲铲冠冕':'♛',
    '神器锻造器':'锻', '成装锻造器':'锻', '装备':'⚔', '战略家装备':'♜',
    '连指手套':'套', '飞升护符':'符',
}

@lru_cache(maxsize=100)
def reward_icon(part):
    name, _, amount = part.partition(' ×')
    if name.endswith(' 金'):
        amount, name = name.split()
    key = name.removeprefix('随机').removeprefix('光明')
    gold = name.startswith(('光明','金')) or '五费' in key
    color = '#ffd670' if gold else {'二费卡':'#59daa0','三费卡':'#73baff',
            '四费卡':'#cf94ff','神器锻造器':'#ff9662'}.get(key,'#abcced')
    image = QImage(120,120,QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    with QPainter(image) as painter:
        painter.scale(3,3)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        painter.setBrush(QColor('#483821' if gold else '#243145'))
        painter.setPen(QPen(QColor(color),2))
        painter.drawRoundedRect(QRectF(2,2,34,34),6,6)
        font = QFont('Microsoft YaHei UI')
        font.setBold(True)
        if key in ART:
            import skin
            cost=skin.units.get(PORTRAITS.get(key),{}).get('cost')
            painter.setCompositionMode(QPainter.CompositionMode_Source)
            painter.drawImage(QRectF(0,0,40,40),skin.framed(ART[key],cost).toImage())
            painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
        elif key == '幸运装备宝箱':
            painter.setBrush(QColor('#965116' if gold else '#37589b'))
            painter.drawRoundedRect(QRectF(7,9,24,20),3,3)
            painter.drawLine(7,17,31,17)
            painter.drawLine(12,10,12,28)
            painter.drawLine(26,10,26,28)
            painter.setBrush(QColor(color))
            painter.drawRoundedRect(QRectF(17,16,4,5),1,1)
        elif key.endswith('拆卸器'):
            painter.setPen(QPen(QColor(color),5,Qt.SolidLine,Qt.RoundCap))
            painter.drawLine(11,10,11,20)
            painter.drawLine(27,10,27,20)
            painter.drawArc(QRectF(11,12,16,16),180*16,180*16)
            painter.setPen(QPen(QColor('#ff7868'),5))
            painter.drawLine(11,8,11,14)
            painter.drawLine(27,8,27,14)
        else:
            symbol = SYMBOLS[key]
            font.setPixelSize(17 if len(symbol)>1 else 21)
            painter.setFont(font)
            if key == '金':
                painter.setBrush(QColor('#91621d'))
                painter.drawEllipse(QRectF(6,5,25,25))
            painter.drawText(QRectF(2,1,34,32),Qt.AlignCenter,symbol)
        if amount:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor('#100f15'))
            painter.drawRoundedRect(QRectF(12,24,28,16),4,4)
            painter.setPen(QColor('#fff3ce'))
            font.setPixelSize(12)
            painter.setFont(font)
            painter.drawText(QRectF(12,23,28,16),Qt.AlignCenter,amount if key=='金' else '×'+amount)
    return image


def reward_row(document, option):
    icons = []
    for part in option.split(' + '):
        url = QUrl('reward:' + part)
        document.addResource(QTextDocument.ImageResource,url,reward_icon(part))
        icons.append(f'<img src="{url.toString()}" title="{part}" width="38" height="38" valign="middle">')
    strip = ' '.join(icons)
    return f'<p style="margin:12px 0">{strip}<br><span style="font-size:13px">{option}</span></p>'


class RewardPanel(QWidget):
    def __init__(self):
        super().__init__()
        box = QVBoxLayout(self)
        row = QHBoxLayout()
        box.addLayout(row)
        row.addWidget(QLabel('珠光贵气'))
        self.score = QSpinBox()
        self.score.setRange(0, 99999)
        row.addWidget(self.score, 1)
        self.all_tiers = QPushButton('全部档位')
        self.all_tiers.setCheckable(True)
        row.addWidget(self.all_tiers)
        self.status = QLabel()
        self.status.setObjectName('gold')
        self.status.setWordWrap(True)
        box.addWidget(self.status)
        self.details = QTextBrowser()
        box.addWidget(self.details)
        self.score.valueChanged.connect(self.render)
        self.all_tiers.toggled.connect(self.render)
        self.render()

    def render(self):
        score = self.score.value()
        current = max(t for t in REWARDS if t <= score)
        following = next((t for t in REWARDS if t > score), None)
        gap = f'距 {following} 分还差 {following-score} 分' if following else '已达最高档'
        self.status.setText(f'当前 {current} 分档　{gap}')
        tiers = REWARDS if self.all_tiers.isChecked() else (current, following)
        html = []
        for tier in tiers:
            if tier is None:
                continue
            options = REWARDS[tier]
            probability = format(100 / len(options), '.3g')
            mark = ' · 当前' if tier == current else ''
            html.append(f'<h3>{tier} 分{mark}　每组 {probability}%</h3>')
            html.extend(reward_row(self.details.document(), option) for option in options)
        html.append('<hr>每 4 回合可兑换一组奖励或继续累积。<br>S19 · 2026-12-16 · LoLCHESS / OP.GG')
        self.details.setHtml(''.join(html))
        self.details.verticalScrollBar().setValue(0)


def install_rewards(window, tabs):
    dialog = QDialog(window)
    dialog.setWindowTitle('真实伤害 · 分数奖励')
    dialog.setStyleSheet('QDialog {background: #28211e;}')
    dialog.resize(520, 560)
    main = RewardPanel()
    QVBoxLayout(dialog).addWidget(main)
    floating = RewardPanel()
    tabs.addTab(floating, '真伤奖励')
    main.score.valueChanged.connect(floating.score.setValue)
    floating.score.valueChanged.connect(main.score.setValue)
    button = QPushButton('真实伤害奖励')
    button.clicked.connect(dialog.show)
    return button
