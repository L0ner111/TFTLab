"""Optional desktop bridge for the TFTLab Pengu module."""
import json
import time
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtNetwork import QHostAddress, QTcpServer
from PySide6.QtWidgets import QCheckBox, QFileDialog, QLabel, QMessageBox, QSpinBox

STATES = {'waiting':'等待匹配', 'pending':'等待确认', 'accepted':'已接受对局',
          'skipped':'非云顶或模式未知，已跳过', 'failed':'确认失败或客户端未就绪'}


def install(window, settings, tray, page, setting, button, indicator):
    enabled = QCheckBox('开启')
    delay = QSpinBox()
    delay.setRange(0, 10)
    delay.setSuffix(' 秒')
    delay.setValue(settings.value('readyDelay', 2, type=int))
    delay.valueChanged.connect(lambda n: settings.setValue('readyDelay', n))
    only = QCheckBox('仅云顶之弈')
    notify = QCheckBox('托盘通知')
    for box, key in [(only,'readyTFT'), (notify,'readyNotify')]:
        box.setChecked(settings.value(key, True, type=bool))
        box.toggled.connect(lambda on, k=key: settings.setValue(k,on))
    state = QLabel()
    def deploy():
        folder = QFileDialog.getExistingDirectory(window,'选择 Pengu Loader 的 plugins 文件夹',settings.value('readyPath',''))
        if not folder:
            return
        root = Path(folder)
        if root.name.lower() != 'plugins':
            QMessageBox.warning(window,'安装插件','请选择 Pengu Loader 下的 plugins 文件夹。')
            return
        target = root / 'tftlab-ready' / 'index.js'
        try:
            if target.exists() and b'Optional Pengu Loader module' not in target.read_bytes()[:100]:
                raise FileExistsError('目标文件不是 TFTLab 插件，请检查目录。')
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(Path('ready-plugin.js').read_bytes())
        except OSError as error:
            QMessageBox.warning(window,'安装失败',str(error)); return
        settings.setValue('readyPath',folder)
        QMessageBox.information(window,'插件已安装','请启用该插件并重启英雄联盟客户端。请关闭 Sona 等其他插件的自动接受功能，避免冲突。')
    setting(page,'客户端插件','需使用 Pengu Loader，安装后重启客户端',button('安装 / 更新插件',deploy))
    setting(page,'自动接受对局','默认关闭；请先确认所在服务器允许此功能',enabled)
    setting(page,'确认延迟','从检测到匹配成功开始计时',delay)
    setting(page,'匹配模式','取消勾选后适用于所有匹配模式',only)
    setting(page,'确认成功通知','通过系统托盘提醒',notify)
    setting(page,'自动确认状态','需保持 TFTLab 运行',state)
    server = QTcpServer(window)
    last_seen = 0
    previous = ''
    def display():
        if not server.isListening():
            text = '未启用'
        elif time.monotonic()-last_seen > 6:
            text = '等待客户端插件连接'
        else:
            text = STATES[previous]
        state.setText(text)
        indicator.setText('自动确认：'+text)
    def receive(sock):
        nonlocal last_seen, previous
        if not sock.canReadLine(): return
        parts = bytes(sock.readLine()).split()
        sock.readyRead.disconnect()
        prefix = b'/tftlab/v1/'
        if len(parts)==3 and parts[0]==b'OPTIONS' and parts[1].startswith(prefix):
            sock.write(b'HTTP/1.1 204 No Content\r\nAccess-Control-Allow-Origin: *\r\n'
                       b'Access-Control-Allow-Methods: GET\r\nAccess-Control-Allow-Private-Network: true\r\n'
                       b'Access-Control-Max-Age: 600\r\nConnection: close\r\n\r\n')
            sock.disconnectFromHost()
            return
        if len(parts)!=3 or parts[0]!=b'GET' or not parts[1].startswith(prefix) or not server.isListening():
            sock.abort(); return
        code = parts[1][len(prefix):].decode('ascii','replace')
        if code not in STATES:
            sock.abort(); return
        payload = json.dumps(dict(app='TFTLab',delay=delay.value(),tftOnly=only.isChecked())).encode()
        sock.write(b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nCache-Control: no-store\r\n'
                   b'Access-Control-Allow-Origin: *\r\nConnection: close\r\n\r\n'+payload)
        sock.disconnectFromHost()
        if code=='accepted' and previous!=code and notify.isChecked():
            tray.showMessage('TFTLab','已自动接受对局')
        previous, last_seen = code, time.monotonic()
        display()
    def connect():
        while server.hasPendingConnections():
            sock = server.nextPendingConnection()
            sock.setReadBufferSize(2048)
            sock.disconnected.connect(sock.deleteLater)
            sock.readyRead.connect(lambda s=sock:receive(s))
            QTimer.singleShot(2000,sock,sock.abort)
            if sock.canReadLine(): receive(sock)
    server.newConnection.connect(connect)
    def toggle(on):
        nonlocal previous,last_seen
        if on and not server.listen(QHostAddress.LocalHost,59483):
            enabled.setChecked(False)
            QMessageBox.warning(window,'自动确认无法启动','本地端口 59483 不可用，请检查是否重复启动。')
            return
        if not on:
            server.close()
        previous,last_seen = '',0
        settings.setValue('readyEnabled',on)
        display()
    enabled.toggled.connect(toggle)
    enabled.setChecked(settings.value('readyEnabled',False,type=bool))
    timer = QTimer(server)
    timer.timeout.connect(display)
    timer.start(1000)
    display()
    return enabled
