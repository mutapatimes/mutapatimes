"""Export original fixture graphics. No social credentials or posting required."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from sport_desk import matches,TOURS,CAT,ROOT
from datetime import datetime
import sys

def draw(g,w,h):
    base=Path('/System/Library/Fonts/Supplemental')
    green='#103e32'
    img=Image.new('RGB',(w,h),green)
    d=ImageDraw.Draw(img)
    def line(y,txt,size,serif=False,ink='#fffbea'):
        name=('Georgia Bold.ttf' if serif else 'Arial Bold.ttf') if base.exists() else ('DejaVuSerif-Bold.ttf' if serif else 'DejaVuSans-Bold.ttf')
        while size>13:
            f=ImageFont.truetype(str(base/name) if base.exists() else name,size)
            if d.textlength(txt,font=f)<w*.86:break
            size-=1
        d.text((w*.5,h*y),txt,font=f,anchor='mm',fill=ink)
    for r in range(50,2*w,53):
        x,y=w*.95,h*.5
        d.ellipse((x-r,y-r,x+r,y+r),outline='#205342',width=2)
    d.line((w*.07,h*.21,w*.93,h*.21),fill='#dfcc99',width=2)
    line(.17,'The Mutapa Times',int(w*.045),True)
    if g is None:
        line(.48,'Zimbabwe sport',int(w*.108),True)
        line(.71,'Fixtures, results and coverage',int(w*.04),ink='#f4cf87')
        return img
    line(.27,TOURS[g['tour']][1]+'   /   '+g['kind'],int(w*.036),ink='#f4cf87')
    line(.39,'Zimbabwe',int(w*.133),True)
    line(.49,'v',int(w*.057),True,'#f4cf87')
    line(.59,g['opp'],int(w*.133),True)
    date=g['start'].astimezone(CAT)
    line(.71,date.strftime('%d %B %Y'+('   ·   %H:%M CAT' if g['timed'] else '')),int(w*.044))
    line(.775,g['venue'],int(w*.036))
    line(.85,'mutapatimes.com/sport',int(w*.03),ink='#f4cf87')
    return img

if __name__=='__main__':
    dest=Path(sys.argv[1]);dest.mkdir(exist_ok=True,parents=True)
    groups={}
    for g in matches():
        if g['result'] or g['start'].date()<datetime.now(CAT).date(): continue
        groups.setdefault(g["tour"],[]).append(g["key"])
        for w,h in [(1080,1350),(1080,1920),(1600,900)]:
            draw(g,w,h).save(dest/f"{g['key']}-{w}x{h}.png")
    import shutil,subprocess
    for tour,keys in groups.items():
        exe=shutil.which('ffmpeg')
        if not exe:
            from imageio_ffmpeg import get_ffmpeg_exe
            exe=get_ffmpeg_exe()
        listing=dest/'frames.txt'
        listing.write_text(''.join(f"file '{key}-1080x1920.png'\nduration 4\n" for key in keys)+f"file '{keys[-1]}-1080x1920.png'\n")
        filters=f"fps=24,fade=in:0:6,fade=out:{96*len(keys)-7}:6,format=yuv420p"
        subprocess.run([exe,'-loglevel','error','-f','concat','-i',str(listing),'-vf',filters,'-frames:v',str(96*len(keys)),'-preset','veryfast','-c:v','libx264','-movflags','+faststart','-y',str(dest/(tour+'.mp4'))],check=True)
        listing.unlink()
