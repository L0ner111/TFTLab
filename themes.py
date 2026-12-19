from PySide6.QtGui import QColor, QImage, QImageReader
from PySide6.QtCore import Qt, QSize
from collections import Counter
import re

PRESETS = ['#ddb878', '#bcc4cd', '#bf9fea', '#83ccdc']

def load_image(path):
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and max(size.width(),size.height()) > 3840:
        reader.setScaledSize(size.scaled(QSize(3840,3840), Qt.KeepAspectRatio))
    return reader.read()

def sample(image):
    thumb = image.scaled(60,60,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
    votes = Counter()
    for x in range(thumb.width()):
        for y in range(thumb.height()):
            c = thumb.pixelColor(x,y)
            h,s,v,a = c.getHsv()
            if a>100 and s>24 and v>35:
                votes[((h+10)//20)%18] += s*v
    if not votes:return PRESETS[1]
    return QColor.fromHsv(votes.most_common(1)[0][0]*20,105,239).name()

class Theme:
    def __init__(self,accent):
        self.accent = accent
        self.hue = QColor(accent).hue()
        self.depth = 0.25 if accent == PRESETS[1] else 1

    def tone(self,hexcode):
        if self.accent == PRESETS[0]:return hexcode
        c=QColor(hexcode)
        h,s,v,a=c.getHsv()
        return QColor.fromHsv(self.hue,int(min(112,s+10)*self.depth),v,a).name()

    def render(self,css,opacity):
        css=re.sub(r'#[0-9a-fA-F]{6}\b',lambda m:self.tone(m[0]) if m[0]!='#65c99a' else m[0],css)
        for rgb in ('43,35,32','226,201,174'):
            c=QColor(self.tone(QColor(*map(int,rgb.split(','))).name()))
            css=css.replace(rgb,','.join(map(str,c.getRgb()[:3])))
        return css.replace('@alpha',str(opacity)).replace('@accent',self.accent).replace('@wash',self.accent[1:])
