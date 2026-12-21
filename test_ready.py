from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage,QPainter,QFont,QColor
from concurrent.futures import ThreadPoolExecutor
from ready import scan,read_lines,classify,Gate

app=QApplication([])
with ThreadPoolExecutor(1) as pool:
    for width in (2048,1600,1280):
        image=QImage(width,width*9//16,QImage.Format_RGB32)
        image.fill('#142037')
        p=QPainter(image)
        p.setPen('#f0e6cf')
        for text,x,y in [('棱彩音乐盛典 匹配',.44,.48),('对局已找到',.45,.53),('接受！',.48,.63)]:
            font=QFont('Microsoft YaHei UI');font.setPixelSize(max(13,width//(130 if text.startswith("棱") else 85)));p.setFont(font)
            p.drawText(int(width*x),int(image.height()*y),text)
        p.end()
        lines=pool.submit(read_lines,image).result()
        print(width,lines)
        f=pool.submit(scan,None,None,image).result()
        assert f.button and f.prompt
        g=Gate()
        assert g.update(classify([]),0)[1] is None
        assert g.update(f,5)[1]=='click'
        g.sent=5
        assert g.update(f,8)[1] is None
        done=classify([('已接受',.5,.5)])
        assert g.update(done,9)[1]=='notify'
        assert g.update(done,10)[1] is None
        for mode in ['排位','匹配','极地大乱斗','']:
            assert classify([(mode,.5,.47),('接受！',.5,.62)]).button
        assert not classify([('接受',.9,.6)]).button
        assert not classify([('已接受',.5,.62)]).button
        assert not classify([('对局已找到',.5,.52)]).button
        p=QPainter(image)
        p.fillRect(0,0,width,image.height(),QColor('#142037'))
        p.setPen('#ffffff');p.setFont(font)
        p.drawText(int(width*.47),int(image.height()*.53),'对局已找到')
        for x in (.455,.545):p.fillRect(int(width*x),int(image.height()*.606),4,25,QColor('#00afca'))
        p.end()
        assert pool.submit(scan,None,None,image).result().button
print('OK')

# Screenshot proportions, with no queue label or readable button caption.
image=QImage(2048,1080,QImage.Format_RGB32)
image.fill('#190c30')
p=QPainter(image)
font=QFont('Microsoft YaHei UI');font.setPixelSize(24);font.setBold(True)
p.setFont(font);p.setPen('#dfd2bd');p.drawText(964,565,'对局已找到')
p.end()
with ThreadPoolExecutor(1) as worker: assert not worker.submit(scan,None,None,image).result().button
p=QPainter(image)
for x in (927,1117):
    p.fillRect(x,652,4,29,QColor('#00afca'))
p.end()
with ThreadPoolExecutor(1) as worker: f=worker.submit(scan,None,None,image).result()
assert f.button and abs(f.button[0]-.5)<.01 and abs(f.button[1]-.62)<.02, f
print('2048x1080 title fallback OK')


# Simulate the real TFT client bounds without touching the desktop or game.
from unittest.mock import Mock, patch
import ready
bounds=(0,34,2560,1346)
point=(1273/2560,836/1346)
with patch.object(ready,'user',Mock()) as win, patch.object(ready,'geometry',return_value=bounds), patch.object(ready,'is_tft',return_value=True):
    win.GetForegroundWindow.return_value=42
    win.WindowFromPoint.return_value=42
    win.GetAncestor.return_value=42
    win.GetAsyncKeyState.return_value=0
    def position(ptr):
        ptr._obj.x,ptr._obj.y=1273,870
        return True
    win.GetCursorPos.side_effect=position
    win.SendInput.return_value=2
    assert ready.click(42,bounds,point)
    win.SetCursorPos.assert_called_once_with(1273,870)
    n,events,size=win.SendInput.call_args.args
    assert n==2 and size==40 and [e.mouse.flags for e in events]==[2,4]
    win.GetForegroundWindow.return_value=99
    assert not ready.click(42,bounds,point)
    win.GetForegroundWindow.return_value=42
    win.GetAncestor.return_value=99
    assert not ready.click(42,bounds,point)
    win.GetAncestor.return_value=42
    win.GetAsyncKeyState.return_value=0x8000
    assert not ready.click(42,bounds,point)
    assert win.SendInput.call_count==win.SetCursorPos.call_count==1
    win.GetAsyncKeyState.return_value=0
    win.SendInput.return_value=0
    try:
        ready.click(42,bounds,point)
    except PermissionError:
        pass
    else:
        raise AssertionError('failed input reported as success')
print('TFT foreground input mocks OK')

# A minimized, elevated TFT must trigger the warning before the first capture.
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QWidget,QLabel
from PySide6.QtTest import QTest
import tempfile
with tempfile.TemporaryDirectory() as tmp, patch.object(ready,'client',return_value=111), patch.object(ready,'is_tft',return_value=True), patch.object(ready,'geometry',return_value=None), patch.object(ready,'process_elevated',return_value=False), patch.object(ready,'tft_elevated',return_value=True), patch.object(ready,'grab') as grab, patch.object(ready.sys,'frozen',True,create=True):
    window=QWidget(); controls=[]; indicator=QLabel(); tray=Mock()
    settings=QSettings(tmp+'/test.ini',QSettings.IniFormat)
    ready.install(window,settings,tray,None,lambda *args:controls.append(args[-1]),indicator)
    controls[0].click(); QTest.qWait(350)
    tray.showMessage.assert_called_once()
    grab.assert_not_called()
    assert controls[4].isEnabled()
    controls[0].click()
    assert not controls[4].isEnabled()
    settings.sync()
print('Permission preflight OK')
