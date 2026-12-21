"""Local, opt-in ready checks. Only the client window is sampled."""
import ctypes as ct
from ctypes import wintypes as wt
import sys
import time
import os
import logging
from pathlib import Path
from logging.handlers import RotatingFileHandler
from PySide6.QtWidgets import QPushButton, QMessageBox

log=logging.getLogger('TFTLab.ready')
log.addHandler(logging.NullHandler())
log.propagate=False


def open_log():
    path=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'TFTLab'/'logs'/'ready.log'
    if not any(isinstance(h,RotatingFileHandler) for h in log.handlers):
        path.parent.mkdir(parents=True,exist_ok=True)
        handler=RotatingFileHandler(path,maxBytes=2*1024*1024,backupCount=2,encoding='utf-8')
        handler.setFormatter(logging.Formatter('%(asctime)s %(message)s'))
        log.addHandler(handler)
        log.setLevel(logging.INFO)
    return path

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from PySide6.QtCore import QTimer, Qt, QObject, Signal
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtWidgets import QCheckBox, QLabel, QSpinBox

user = ct.windll.user32
user.WindowFromPoint.restype = user.GetAncestor.restype = wt.HWND
user.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user.WindowFromPoint.argtypes = [wt.POINT]
user.GetForegroundWindow.restype = wt.HWND


kernel=ct.windll.kernel32
kernel.OpenProcess.restype=wt.HANDLE
kernel.CloseHandle.argtypes=[wt.HANDLE]
advapi=ct.windll.advapi32
advapi.OpenProcessToken.argtypes=[wt.HANDLE,wt.DWORD,ct.POINTER(wt.HANDLE)]
user.GetWindowThreadProcessId.argtypes=[wt.HWND,ct.POINTER(wt.DWORD)]


def process_elevated(pid):
    # Query only TokenElevation; never request adjustment rights.
    handle=kernel.OpenProcess(0x1000,False,pid)
    if not handle: return None
    token=wt.HANDLE()
    try:
        if not advapi.OpenProcessToken(handle,8,ct.byref(token)): return None
        value,length=wt.DWORD(),wt.DWORD()
        if advapi.GetTokenInformation(token,20,ct.byref(value),ct.sizeof(value),ct.byref(length)):
            return bool(value.value)
    finally:
        if token.value: kernel.CloseHandle(token)
        kernel.CloseHandle(handle)
    return None


def tft_elevated(hwnd):
    pid=wt.DWORD()
    if user.GetWindowThreadProcessId(hwnd,ct.byref(pid)):
        return process_elevated(pid.value)
    return None


def request_restart(window,settings):
    from PySide6.QtWidgets import QApplication
    if not getattr(sys,'frozen',False): return
    settings.sync()
    shell=ct.windll.shell32.ShellExecuteW
    shell.restype=ct.c_ssize_t
    shell.argtypes=[wt.HWND,wt.LPCWSTR,wt.LPCWSTR,wt.LPCWSTR,wt.LPCWSTR,ct.c_int]
    result=shell(int(window.winId()),'runas',sys.executable,None,str(Path(sys.executable).parent),1)
    if result>32:
        QApplication.quit()
    else:
        QMessageBox.information(window,'运行权限','未以管理员身份重启，当前窗口将继续运行。')


def is_tft(hwnd):
    name = ct.create_unicode_buffer(128)
    user.GetClassNameW(hwnd,name,128)
    if name.value != 'UnrealWindow': return False
    user.GetWindowTextW(hwnd,name,128)
    return name.value.strip() == 'TFT'


def client():
    found, tft = [], []
    @ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def visit(hwnd, _):
        if not user.IsWindowVisible(hwnd): return True
        if is_tft(hwnd):
            tft.append(hwnd)
            return True
        title = ct.create_unicode_buffer(128)
        cls = ct.create_unicode_buffer(128)
        user.GetWindowTextW(hwnd, title, 128)
        if title.value not in ('League of Legends', '英雄联盟'):
            return True
        user.GetClassNameW(hwnd, cls, 128)
        if cls.value == 'RCLIENT' and user.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True
    user.EnumWindows(visit, 0)
    if tft: return tft[0] if len(tft)==1 else None
    return found[0] if len(found) == 1 else None


def geometry(hwnd):
    rect, pos = wt.RECT(), wt.POINT()
    if (not hwnd or user.IsIconic(hwnd) or not user.GetClientRect(hwnd, ct.byref(rect))
            or not user.ClientToScreen(hwnd, ct.byref(pos)) or rect.right < 640 or rect.bottom < 400):
        return None
    return pos.x, pos.y, rect.right, rect.bottom


class MonitorInfo(ct.Structure):
    _fields_ = [('size',wt.DWORD),('monitor',wt.RECT),('work',wt.RECT),('flags',wt.DWORD)]


user.MonitorFromWindow.argtypes=[wt.HWND,wt.DWORD]
user.MonitorFromWindow.restype=wt.HANDLE
user.GetMonitorInfoW.argtypes=[wt.HANDLE,ct.POINTER(MonitorInfo)]


def monitor_rect(hwnd):
    info=MonitorInfo()
    info.size=ct.sizeof(info)
    if user.GetMonitorInfoW(user.MonitorFromWindow(hwnd,2),ct.byref(info)):
        return info.monitor


def capture(hwnd):
    monitor=monitor_rect(hwnd)
    screen=QGuiApplication.primaryScreen()
    if monitor:
        screen=next((s for s in QGuiApplication.screens() if
                     (s.geometry().x(),s.geometry().y())==(monitor.left,monitor.top)),screen)
    pix = screen.grabWindow(hwnd)
    if pix.isNull():
        return None
    image = pix.toImage().convertToFormat(QImage.Format_RGB32)
    image.setDevicePixelRatio(1)
    return image


gdi = ct.windll.gdi32
user.GetDC.restype = gdi.CreateCompatibleDC.restype = wt.HDC
gdi.CreateCompatibleBitmap.restype = gdi.SelectObject.restype = wt.HANDLE
gdi.CreateCompatibleDC.argtypes = [wt.HDC]
gdi.CreateCompatibleBitmap.argtypes = [wt.HDC,ct.c_int,ct.c_int]
gdi.SelectObject.argtypes = [wt.HDC,wt.HANDLE]
gdi.DeleteObject.argtypes = [wt.HANDLE]
gdi.DeleteDC.argtypes = [wt.HDC]
user.ReleaseDC.argtypes = [wt.HWND,wt.HDC]
user.PrintWindow.argtypes = [wt.HWND,wt.HDC,wt.UINT]
user.ChildWindowFromPointEx.argtypes = [wt.HWND,wt.POINT,wt.UINT]
user.ChildWindowFromPointEx.restype = wt.HWND


gdi.BitBlt.argtypes=[wt.HDC,ct.c_int,ct.c_int,ct.c_int,ct.c_int,wt.HDC,ct.c_int,ct.c_int,wt.DWORD]


def background_frame(hwnd,bounds,*,desktop=False):
    # PrintWindow is synchronous. Never call it from the application UI thread.
    width,height = bounds[2:]
    source = None if desktop else hwnd
    screen = user.GetDC(source)
    if not screen: return None
    dc = gdi.CreateCompatibleDC(screen)
    bitmap = gdi.CreateCompatibleBitmap(screen,width,height)
    try:
        if not bitmap or not dc: return None
        old = gdi.SelectObject(dc,bitmap)
        if not old: return None
        try:
            ct.windll.kernel32.SetLastError(0)
            if desktop:
                ok = gdi.BitBlt(dc,0,0,width,height,screen,bounds[0],bounds[1],0x00CC0020)
            else:
                ok = user.PrintWindow(hwnd,dc,3)  # client area + full content
            if not ok and ct.GetLastError()==5: raise PermissionError()
        finally:
            gdi.SelectObject(dc,old)
        if not ok: return None
        im = QImage.fromHBITMAP(bitmap).convertToFormat(QImage.Format_RGB32)
        if im.isNull(): return None
        return im
    finally:
        if bitmap: gdi.DeleteObject(bitmap)
        if dc: gdi.DeleteDC(dc)
        user.ReleaseDC(source,screen)


def visible(hwnd,bounds):
    x,y,w,h = bounds
    for u,v in ((.5,.48),(.5,.62),(.47,.62),(.53,.62)):
        hit=user.WindowFromPoint(wt.POINT(x+round(w*u),y+round(h*v)))
        if not hit or user.GetAncestor(hit,2)!=hwnd: return False
    return True


def usable(image):
    if image is None: return None
    if image.isNull(): return None
    sample=image.scaled(240,160,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
    pixels=bytes(sample.constBits())
    if all(max(pixels[i::4])-min(pixels[i::4])<6 for i in range(3)):
        return None
    return image


def captured_image(hwnd,bounds,image):
    if image is None:
        return usable(background_frame(hwnd,bounds))
    return usable(image)


def foreground_frame(hwnd,bounds):
    # Use physical client coordinates, not Qt logical coordinates on scaled displays.
    def exposed():
        if geometry(hwnd)!=bounds or not visible(hwnd,bounds): return False
        x,y,w,h=bounds
        for dx in (4,w//2,w-5):
            for dy in (4,h//2,h-5):
                hit=user.WindowFromPoint(wt.POINT(x+dx,y+dy))
                if not hit or user.GetAncestor(hit,2)!=hwnd: return False
        return True
    if exposed():
        try:
            image=usable(background_frame(hwnd,bounds,desktop=True))
        except PermissionError:
            image=None
        if image is not None and exposed(): return image,'屏幕区域截图'
    return capture(hwnd),'窗口截图'


def grab(hwnd,bounds):
    if visible(hwnd,bounds):
        image,mode=foreground_frame(hwnd,bounds)
        if image is not None: return image,mode
    return None,'后台截图'


def scan(hwnd,bounds,image,tag='自检'):
    start=time.monotonic()
    image=captured_image(hwnd,bounds,image)
    if image is None:
        log.warning('%s 截图失败：空帧或纯色，未执行 OCR',tag)
        return None
    log.info('%s 截图有效 %dx%d，开始 OCR',tag,image.width(),image.height())
    # Enlarge the actual dialog, including its small queue label.
    w,h=image.width(),image.height()
    rect=(int(.32*w),int(.30*h),int(.36*w),int(.48*h))
    crop=image.copy(*rect).scaledToWidth(1080,Qt.SmoothTransformation)
    lines=[(s,(rect[0]+x*rect[2])/w,(rect[1]+y*rect[3])/h) for s,x,y in read_lines(crop)]
    frame=classify(lines)
    log.info('%s OCR %dms 行数=%d 标题=%s 按钮=%s 已接受=%s',tag,
             round((time.monotonic()-start)*1000),len(lines),any(title(t) for t,_,_ in lines),
             bool(frame.button),frame.confirmed)
    if frame.prompt and not frame.button and not frame.confirmed:
        # The title is sometimes readable while OCR misses the animated button.
        for text,x,y in lines:
            if title(text) and .44<x<.56 and .40<y<.59:
                point=button_outline(image,x,y)
                if point:
                    log.info('%s 标题下方按钮轮廓定位成功',tag)
                    return Frame(True,point,False)
    return frame


def button_outline(image,x,y):
    # Find both turquoise strokes of the trapezoid, not a blind coordinate click.
    w,h=image.width(),image.height()
    def cyan(px,py):
        c=image.pixelColor(px,py)
        return c.blue()>95 and c.green()>70 and c.blue()-c.red()>55 and c.green()-c.red()>38
    for row in range(int(h*(y+.065)),int(h*(y+.15)),2):
        left=next((i for i in range(int(w*.031),int(w*.067)) if cyan(round(w*x)-i,row)),None)
        right=next((i for i in range(int(w*.031),int(w*.067)) if cyan(round(w*x)+i,row)),None)
        if left and right and abs(left-right)<.012*w and abs(row/h-y-.105)<.012:
            return x,row/h
    return None


def read_lines(image):
    # WinRT stays on the worker thread. No screenshots are saved or transmitted.
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat
    from winrt.windows.storage.streams import DataWriter
    import winrt.windows.foundation.collections
    engine = OcrEngine.try_create_from_language(Language('zh-CN'))
    if engine is None:
        raise RuntimeError('需要 Windows 简体中文 OCR')
    writer = DataWriter()
    writer.write_bytes(bytes(image.constBits()))
    bitmap = SoftwareBitmap.create_copy_from_buffer(writer.detach_buffer(), BitmapPixelFormat.BGRA8,
                                                    image.width(), image.height())
    result = engine.recognize_async(bitmap).get()
    lines = []
    for line in result.lines:
        boxes = [word.bounding_rect for word in line.words]
        if not boxes:
            continue
        x = (min(b.x for b in boxes)+max(b.x+b.width for b in boxes))/2
        y = (min(b.y for b in boxes)+max(b.y+b.height for b in boxes))/2
        lines.append((''.join(line.text.split()).upper().strip('!！'), x/image.width(), y/image.height()))
    return lines


@dataclass(frozen=True)
class Frame:
    prompt: bool
    button: tuple | None
    confirmed: bool


def title(text):
    return any(k in text for k in ('找到对局','找到比赛','对局已找到','对局已找至刂',
                                      '已找到比赛','找到一场对局','匹配成功','MATCHFOUND'))


def classify(lines):
    # The ready dialog is shared by ranked, normal and special queues.
    center=[(s.strip('!！。'),x,y) for s,x,y in lines if .42<x<.58 and .30<y<.78]
    heading=any(title(s) and .38<y<.60 for s,x,y in center)
    buttons=[(x,y) for s,x,y in center if s in ('接受','接受对局','确认接受','ACCEPT')
             and .45<x<.55 and .54<y<.74]
    done=any(s in ('已接受','等待其他玩家','等待其他玩家接受','ACCEPTED') for s,_,_ in center)
    return Frame(heading or bool(buttons),buttons[0] if len(buttons)==1 and not done else None,done)


class ScanEvents(QObject):
    finished=Signal(object)


class Gate:
    def __init__(self):
        self.fast_until = 0
        self.round = 1
        self.reset()

    def reset(self):
        self.sent = None
        self.notified = self.failed = self.suppressed = False
        self.interrupt()

    def interrupt(self):
        # Losing focus is not evidence that the previous dialog closed.
        self.missing = 0
        self.last_missing = None

    def update(self, frame, now):
        if self.sent is not None:
            reason = None
            if frame.button and not frame.confirmed and self.notified:
                reason = '已接受后再次出现接受按钮'
            elif not frame.prompt and not frame.confirmed:
                if self.last_missing is None or now-self.last_missing > .75:
                    self.interrupt()
                self.last_missing = now
                self.missing += 1
                if self.missing >= 3:
                    reason = '连续三帧未见弹窗'
            else:
                self.interrupt()
            if reason:
                log.info('第%d轮结束：%s，已观察到确认=%s，恢复检测',self.round,reason,self.notified)
                self.fast_until = now+5
                self.round += 1
                self.reset()
            elif frame.button and not self.suppressed:
                log.info('第%d轮仍有接受按钮，未检测到新一轮，避免重复点击',self.round)
                self.suppressed = True
            if self.sent is not None:
                if self.failed: return '输入失败，本次请手动接受', None
                if frame.confirmed and not self.notified:
                    self.notified = True
                    return '已接受对局', 'notify'
                return ('已接受对局' if self.notified else '已发送点击，等待确认'), None
        if not frame.button:
            if not frame.prompt:
                return '等待匹配', None
            return '已找到对局，等待按钮', None
        return '正在确认', 'click'


class MouseInput(ct.Structure):
    _fields_ = [('dx',wt.LONG),('dy',wt.LONG),('data',wt.DWORD),
                ('flags',wt.DWORD),('time',wt.DWORD),('extra',ct.c_size_t)]


class Input(ct.Structure):
    # MOUSEINPUT is the largest member of the Win32 INPUT union.
    _fields_ = [('kind',wt.DWORD),('mouse',MouseInput)]


user.SendInput.argtypes = [wt.UINT,ct.POINTER(Input),ct.c_int]
user.SendInput.restype = wt.UINT


def click(hwnd,bounds,point):
    x=bounds[0]+round(point[0]*bounds[2])
    y=bounds[1]+round(point[1]*bounds[3])
    def safe():
        if user.GetForegroundWindow()!=hwnd or not is_tft(hwnd) or geometry(hwnd)!=bounds:
            return False
        hit=user.WindowFromPoint(wt.POINT(x,y))
        return (hit and user.GetAncestor(hit,2)==hwnd and
                not any(user.GetAsyncKeyState(k)&0x8000 for k in (1,2,4,16,17,18)))
    if not safe():
        log.warning('跳过点击：前台、遮挡、窗口尺寸或按键状态不满足条件')
        return False
    # Send the move and both button events together so physical motion cannot
    # land between them. Absolute coordinates span the entire virtual desktop.
    left,top,width,height=(user.GetSystemMetrics(i) for i in (76,77,78,79))
    if not (left<=x<left+width and top<=y<top+height): return False
    clip=wt.RECT()
    if not user.GetClipCursor(ct.byref(clip)) or not (clip.left<=x<clip.right and clip.top<=y<clip.bottom):
        log.warning('鼠标活动范围不包含目标，等待下一帧')
        return False
    dx=((x-left)*65536+32768)//width
    dy=((y-top)*65536+32768)//height
    move=MouseInput(dx=dx,dy=dy,flags=0x8000|0x4000|1)
    events=(Input*3)(Input(0,move),Input(0,MouseInput(flags=2)),Input(0,MouseInput(flags=4)))
    if not safe(): return False
    ct.windll.kernel32.SetLastError(0)
    count=user.SendInput(3,events,ct.sizeof(Input))
    err=ct.GetLastError()
    log.info('TFT 前台点击 屏幕坐标=(%d,%d) SendInput=%d/3 WinError=%d',x,y,count,err)
    if count==2:
        user.SendInput(1,ct.byref(events[2]),ct.sizeof(Input))
    if count!=3: raise PermissionError()
    return True


def screenshot_test(window,worker,delay=None):
    from PySide6.QtWidgets import QPushButton,QDialog,QVBoxLayout,QMessageBox,QScrollArea
    from PySide6.QtGui import QPixmap
    button=QPushButton('截图测试')
    timer=QTimer(button)
    timer.setTimerType(Qt.PreciseTimer)
    def finish(error=None,image=None):
        timer.stop()
        button.setEnabled(True)
        button.setText('截图测试')
        if error:
            QMessageBox.warning(window,'TFT 截图测试',error)
            return
        dialog=QDialog(window)
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.setWindowTitle('TFT 截图预览')
        layout=QVBoxLayout(dialog)
        hwnd,(_,_,width,height)=target
        monitor=monitor_rect(hwnd)
        resolution=f'{monitor.right-monitor.left} × {monitor.bottom-monitor.top}' if monitor else '未知'
        layout.addWidget(QLabel(f'{mode}   ·   屏幕 {resolution}   ·   TFT 客户区 {width} × {height}   ·   原图 {image.width()} × {image.height()}'))
        area=window.screen().availableGeometry()
        dialog.resize(int(area.width()*.9),int(area.height()*.9))
        scroll=QScrollArea()
        scroll.setAlignment(Qt.AlignCenter)
        preview=QLabel()
        scroll.setWidget(preview)
        layout.addWidget(scroll,1)
        zoom=QPushButton('1:1 原图')
        zoom.setCheckable(True)
        layout.addWidget(zoom)
        def render(*_):
            dpr=scroll.devicePixelRatioF()
            size=scroll.maximumViewportSize()*dpr
            original=zoom.isChecked()
            frame=image
            if not original and (image.width()>size.width() or image.height()>size.height()):
                frame=image.scaled(size,Qt.KeepAspectRatio,Qt.SmoothTransformation)
            pixmap=QPixmap.fromImage(frame)
            pixmap.setDevicePixelRatio(dpr)
            preview.setPixmap(pixmap)
            preview.resize(pixmap.deviceIndependentSize().toSize())
            zoom.setText('适应窗口' if original else '1:1 原图')
        zoom.toggled.connect(render)
        previous=dialog.resizeEvent
        def resize(event):
            previous(event)
            render()
        dialog.resizeEvent=resize
        layout.addWidget(QLabel('请核对是否为当前云顶画面。截图仅预览，不保存、不执行点击。'))
        close=QPushButton('关闭预览')
        close.clicked.connect(dialog.close)
        layout.addWidget(close)
        dialog.open()
        render()
        dialog.windowHandle().screenChanged.connect(render)

    job=target=mode=None
    deadline=0
    def tick():
        nonlocal job,deadline,target,mode
        remaining=deadline-time.monotonic()
        if job is None:
            if remaining>0:
                ms=max(1,round(remaining*1000))
                button.setText(f'{(ms+999)//1000} s 后截图')
                timer.start(min(1000,ms))
                return
            hwnd=client()
            if not hwnd or not is_tft(hwnd):
                return finish('未找到唯一的 TFT 独立窗口，请先打开云顶客户端。')
            bounds=geometry(hwnd)
            if not bounds:
                if not user.IsIconic(hwnd):
                    return finish('无法读取 TFT 客户区或尺寸小于 640 × 400，请调整窗口后重试。')
                return finish('TFT 已最小化，请在客户端显示时测试。')
            timer.start(50)
            target=hwnd,bounds
            image,mode=grab(hwnd,bounds)
            button.setText('正在截图…')
            job=worker.submit(captured_image,hwnd,bounds,image)
            deadline=time.monotonic()+5
            return
        if not job.done():
            if remaining<=0:
                job.cancel()
                finish('截图超时，请将 TFT 切到前台后重试。')
            return
        try:
            image=job.result()
        except PermissionError:
            return finish('TFT 后台截图被系统拒绝。重新点击测试后，请在倒计时结束前切到云顶窗口。')
        except Exception as exc:
            return finish(f'{mode}失败：{exc}')
        finally:
            job=None
        if image is None:
            return finish(f'{mode}为空或纯色，请使用窗口模式，确保云顶整个窗口可见后重试。')
        if client()!=target[0] or geometry(target[0])!=target[1]:
            return finish('截图期间 TFT 窗口发生变化，请重试。')
        finish(image=image)

    def start():
        nonlocal deadline,job
        job=None
        button.setEnabled(False)
        deadline=time.monotonic()+(delay.value() if delay is not None else 3)
        tick()
    timer.timeout.connect(tick)
    button.clicked.connect(start)
    return button


def diagnostics(window,worker,page,setting):
    try:
        path=open_log()
    except OSError as exc:
        setting(page,'自动接受日志','无法创建日志文件',QLabel(str(exc)))
        return
    view=QPushButton('打开日志')
    def show_log():
        try:
            os.startfile(str(path))
        except OSError:
            QMessageBox.information(window,'日志位置',str(path))
    view.clicked.connect(show_log)
    setting(page,'自动接受日志','记录截图、识别和点击结果，不保存截图或原文',view)
    test=QPushButton('识别自检')
    timer=QTimer(test)
    job=None
    def start():
        nonlocal job
        from PySide6.QtGui import QFont,QPainter
        im=QImage(1600,900,QImage.Format_RGB32)
        im.fill('#142037')
        painter=QPainter(im)
        font=QFont('Microsoft YaHei UI');font.setPixelSize(24)
        painter.setFont(font);painter.setPen('#f0e6cf')
        painter.drawText(740,480,'对局已找到');painter.drawText(770,567,'接受！')
        painter.end()
        test.setEnabled(False)
        test.setText('自检中…')
        job=worker.submit(scan,None,None,im)
        timer.start(100)
    def finish():
        if not job.done(): return
        timer.stop();test.setEnabled(True);test.setText('识别自检')
        try:
            frame=job.result()
            result='已在模拟图上定位接受按钮' if frame and frame.button else '未定位到模拟按钮'
        except Exception:
            log.exception('自检 OCR 异常')
            result='OCR 异常，请查看日志'
        log.info('自检 %s',result)
        QMessageBox.information(window,'识别自检',result+'。自检不操作客户端。')
    timer.timeout.connect(finish)
    test.clicked.connect(start)
    setting(page,'OCR 识别自检','使用模拟弹窗，不需要排队，不发送点击',test)


def install(window, settings, tray, page, setting, indicator):
    enabled = QCheckBox('开启')
    delay = QSpinBox()
    delay.setRange(0,10000)
    delay.setSingleStep(50)
    delay.setSuffix(' ms')
    delay.setValue(settings.value('popupCaptureMs',200,type=int))
    delay.valueChanged.connect(lambda n:settings.setValue('popupCaptureMs',n))
    notify=QCheckBox('托盘通知')
    notify.setChecked(settings.value('readyNotify',True,type=bool))
    notify.toggled.connect(lambda on:settings.setValue('readyNotify',on))
    screenshot_delay=QSpinBox()
    screenshot_delay.setRange(0,30)
    screenshot_delay.setSuffix(' s')
    old_ms=settings.value('screenshotDelayMs',3000,type=int)
    screenshot_delay.setValue(settings.value('testCaptureSeconds',(old_ms+500)//1000,type=int))
    screenshot_delay.valueChanged.connect(lambda n:settings.setValue('testCaptureSeconds',n))
    state = QLabel()
    setting(page,'自动接受对局（实验性）','仅独立 TFT 前台，识别后会移动鼠标并点击',enabled)
    setting(page,'弹出后截图延迟','仅首次截图前等待，识别到按钮立即点击',delay)
    setting(page,'确认成功通知','识别到已接受状态后通知',notify)
    setting(page,'自动确认状态','需要 Windows 简体中文文字识别',state)
    own=process_elevated(os.getpid())
    restart=QPushButton('以管理员身份重启')
    restart.setEnabled(False)
    restart.clicked.connect(lambda:request_restart(window,settings))
    setting(page,'自动接受权限','仅在权限不足时按需重启，不改变默认启动权限',restart)
    worker = ThreadPoolExecutor(max_workers=1)
    setting(page,'测试截图延迟','仅用于手动截图测试，0 s 立即截图',screenshot_delay)
    setting(page,'云顶截图测试','按客户端实际尺寸截图，支持 1:1 原图查看',screenshot_test(window,worker,screenshot_delay))
    diagnostics(window,worker,page,setting)
    timer = QTimer(window)
    timer.setTimerType(Qt.PreciseTimer)
    events=ScanEvents(window)
    popup_at=None
    gate = Gate()
    pending = None
    last = None
    mode = None
    generation = 0
    seq=0
    tag=None
    def display(text):
        if enabled.isChecked() and last and last[0]:
            text = ('TFT' if is_tft(last[0]) else 'LOL') + ' · ' + text
        if text!=state.text(): log.info('状态 %s',text)
        state.setText(text)
        indicator.setText('自动确认：'+text)
    def tick(completed=None):
        nonlocal pending,last,mode,popup_at,gate,seq,tag
        if not enabled.isChecked(): return
        if completed is not None and (not pending or completed is not pending[0]): return
        if pending:
            future,token,hwnd,bounds,start = pending
            if not future.done():
                if time.monotonic()-start>2: display('等待客户端绘制')
                return
            pending = None
            now = time.monotonic()
            if token!=generation or now-start>1.5 or client()!=hwnd or geometry(hwnd)!=bounds:
                log.warning('%s 丢弃结果 耗时=%dms 过期=%s 窗口变化=%s',tag,round((now-start)*1000),now-start>1.5,client()!=hwnd or geometry(hwnd)!=bounds)
                return
            if user.GetForegroundWindow()!=hwnd:
                gate.interrupt()
                last=hwnd,bounds,False
                log.info('%s 识别期间切到后台，忽略该帧',tag)
                timer.setInterval(100); return
            try:
                frame = future.result()
                if frame is None:
                    display(mode+'为空，请检查遮挡或切换窗口模式')
                    timer.setInterval(900); return
            except PermissionError:
                log.warning('%s 后台截图被拒绝 WinError=5',tag)
                display('后台抓取被拒绝，请将客户端置于前台')
                timer.setInterval(900); return
            except Exception:
                log.exception('%s 截图或识别异常',tag)
                display('文字识别不可用，请检查中文 OCR')
                timer.setInterval(3000); return
            text, action = gate.update(frame,now)
            if action=='notify': log.info('%s 识别到已接受状态',tag)
            if action=='click':
                log.info('%s 第%d轮 尝试点击 客户区坐标=(%d,%d) 帧龄=%dms',tag,gate.round,round(frame.button[0]*bounds[2]),round(frame.button[1]*bounds[3]),round((now-start)*1000))
                try:
                    sent = now-start<.8 and click(hwnd,bounds,frame.button)
                except PermissionError:
                    gate.sent=now
                    gate.failed=True
                    display('输入失败，本次请手动接受')
                    timer.setInterval(1000); return
                if sent:
                    log.info('%s 点击消息发送成功，尚未验证客户端响应',tag)
                    gate.sent = now
                    text = '已发送点击，等待确认'
                else:
                    text = '截图已超过 800 ms，跳过点击' if now-start>=.8 else '目标不可安全点击，等待下一帧'
                    log.warning('%s %s',tag,text)
            elif action=='notify' and notify.isChecked():
                tray.showMessage('TFTLab','已自动接受对局')
            if gate.sent is not None and not gate.failed and not gate.notified and now-gate.sent>=2:
                text='已发送点击，未检测到已接受状态'
            display(text)
            fast = gate.sent is not None and now-gate.sent < 5 or now < gate.fast_until
            timer.setInterval(150 if fast else 180 if frame.prompt else 450)
            return
        hwnd = client()
        if hwnd and not is_tft(hwnd): hwnd=None
        bounds = geometry(hwnd)
        foreground=bool(bounds and user.GetForegroundWindow()==hwnd)
        if not last or hwnd!=last[0]:
            gate=Gate()
            popup_at=time.monotonic() if bounds else None
        elif not bounds:
            popup_at=None
        elif not last[1] or (foreground and not last[2] and popup_at is None):
            popup_at=time.monotonic()
        if last!=(hwnd,bounds,foreground): log.info('窗口 %s 客户区=%s 前台=%s 首帧延迟=%dms','TFT' if hwnd and is_tft(hwnd) else 'LOL' if hwnd else '无',bounds,foreground,delay.value())
        last=hwnd,bounds,foreground
        if not foreground: gate.interrupt()
        # Check before waiting for a minimized client, not just when a match appears.
        target=tft_elevated(hwnd) if hwnd else None
        mismatch=bool(hwnd and target is True and own is False)
        restart.setEnabled(bool(getattr(sys,'frozen',False) and mismatch))
        if mismatch:
            warning='权限不足，请以管理员身份重启 TFTLab'
            if warning not in state.text():
                log.warning('权限预检：TFT 已提升，TFTLab 普通权限，暂停自动接受')
                if tray: tray.showMessage('自动接受已暂停',warning)
            display(warning)
            timer.setInterval(1500); return
        if hwnd and (target is None or own is None):
            display('无法核实权限，自动接受已暂停')
            timer.setInterval(1500); return
        if not bounds:
            if hwnd and user.IsIconic(hwnd):
                display('已最小化，等待客户端弹出')
                timer.setInterval(50); return
            else:
                display('客户端尺寸异常' if hwnd else '等待客户端')
            timer.setInterval(1200); return
        if not foreground:
            popup_at=None
            display('等待 TFT 切到前台')
            timer.setInterval(100); return
        if popup_at is not None:
            remaining=delay.value()-(time.monotonic()-popup_at)*1000
            if remaining>0:
                display(f'等待首次截图 {int(remaining+0.999)} ms')
                timer.setInterval(min(50,int(remaining)+1)); return
            popup_at=None
            gate.fast_until=time.monotonic()+3
        seq+=1
        tag=f'自动#{seq}'
        start=time.monotonic()
        try:
            image,mode = grab(hwnd,bounds)
        except Exception:
            log.exception('%s 前台截图异常',tag)
            display('截图异常，请查看日志');timer.setInterval(900);return
        log.info('%s %s 耗时=%dms',tag,mode,round((time.monotonic()-start)*1000))
        timer.setInterval(500)
        future=worker.submit(scan,hwnd,bounds,image,tag)
        pending = future,generation,hwnd,bounds,start
        future.add_done_callback(events.finished.emit)
    def toggle(on):
        nonlocal generation,last,popup_at
        log.info('自动接受=%s 弹出后延迟=%dms',on,delay.value())
        generation+=1
        last=popup_at=None
        restart.setEnabled(False)
        settings.setValue('tftForegroundReadyEnabled',on)
        timer.stop()
        nonlocal pending
        pending = None
        display('正在检测客户端' if on else '未启用')
        if on: timer.start(200)
    timer.timeout.connect(tick)
    events.finished.connect(tick,Qt.QueuedConnection)
    enabled.setChecked(settings.value('tftForegroundReadyEnabled',False,type=bool))
    enabled.toggled.connect(toggle)
    toggle(enabled.isChecked())
