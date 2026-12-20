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
            html.extend(f'<p>•　{option}</p>' for option in options)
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
