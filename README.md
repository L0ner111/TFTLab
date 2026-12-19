# TFTLab · 云顶实验室 v0.1.0

Windows x64 的云顶之弈 S19 阵容查询和手动规划工具。离线可用，不读取游戏进程，不自动操作对局。

## 初版功能

- 控制中心：按英雄、羁绊、评级查询阵容，快速查看热门组合。
- 阵容榜：综合、胜率、前四与热门排行，收藏、六边形站位、英雄费用色、装备与运营攻略。热门按收录来源数量排序，不代表登场率。
- 纹章计算器：设置人口、装备、锁定与排除棋子，比较推荐方案。转阵指南估算保留棋子和一星购买成本。
- 悬浮窗：攻略、转阵与计算器，支持收起、置顶、穿透与透明度。快捷键在客户端获得焦点时生效。
- 外观：四套主题、本地背景、自动提取图片色调。
- 数据与系统：手动或每 30 分钟更新 S19 阵容；同步失败时保留本地数据。统计更新时间取决于第三方发布，不代表实时游戏版本。

## 安装与卸载

运行 `TFTLab-Setup-v0.1.0-x64.exe`，安装后从桌面启动，无需另装 Python。卸载前请在主窗口左下角选择「退出程序」，隐藏到托盘不等于退出。Windows 设置 → 应用 → 已安装的应用 → TFTLab → 卸载。卸载会清除收藏、设置及本地阵容备份，不删除你选用的外部壁纸。

## 开发

Windows x64、Python 3.12，执行 `python -m pip install -r requirements.txt`，然后 `python desk.py`。测试：`python desk.py --test`。打包需 PyInstaller 6.22.3 以及位于 PATH 的 Inno Setup 6 编译器，运行 `build.cmd`。安装包输出至 release 目录。

数据来自 suyangwww/tft-assistant-data 和 Evenstar-tools/tft-comp-notes-public，英雄及装备图像来自 Riot Data Dragon 与 CommunityDragon。非 Riot Games 官方产品，相关游戏素材及商标归原权利人所有。
