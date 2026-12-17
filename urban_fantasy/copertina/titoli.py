import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
F="fonts/"  # Cinzel e Cormorant Garamond (Google Fonts, licenza OFL), da scaricare qui
src,out=sys.argv[1],sys.argv[2]
im=Image.open(src).convert("RGBA"); W,H=im.size
def font(path,size,w=None):
    f=ImageFont.truetype(path,size)
    if w:
        try: f.set_variation_by_axes([w])
        except Exception as e: print(e)
    return f
cinzel=F+"Cinzel%5Bwght%5D.ttf"; corm_i=F+"CormorantGaramond-Italic%5Bwght%5D.ttf"
inter="/usr/share/fonts/truetype/inter/Inter-Light.ttf"
import glob
c=["/usr/share/fonts/opentype/inter/Inter-Light.otf"]
inter=c[0] if c else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
def tracked(d,txt,f,track):
    ws=[d.textlength(ch,font=f) for ch in txt]; return sum(ws)+track*(len(txt)-1),ws
def draw_line(layer,txt,f,y,track,fill):
    d=ImageDraw.Draw(layer); tw,ws=tracked(d,txt,f,track); x=(W-tw)/2
    for ch,w in zip(txt,ws):
        d.text((x,y),ch,font=f,fill=fill); x+=w+track
lines=[("CRONACHE DI UNA",font(cinzel,46,500),62,10),
       ("KITSUNE",font(cinzel,132,600),112,14),
       ("Prima coda – Il risveglio",font(corm_i,50,500),276,1)]
author=("SALENTINO44",font(inter,30),H-72,9)
glow=Image.new("RGBA",im.size,(0,0,0,0)); text=Image.new("RGBA",im.size,(0,0,0,0))
for t,f,y,tr in lines+[author]:
    draw_line(glow,t,f,y,tr,(70,150,255,255))
    draw_line(text,t,f,y,tr,(246,244,238,255))
shadow=Image.new("RGBA",im.size,(0,0,0,0))
for t,f,y,tr in lines+[author]: draw_line(shadow,t,f,y+3,tr,(0,0,0,200))
shadow=shadow.filter(ImageFilter.GaussianBlur(6))
g=glow.filter(ImageFilter.GaussianBlur(14)); a=g.getchannel("A").point(lambda v:int(v*1.0)); g.putalpha(a)
res=Image.alpha_composite(im,shadow); res=Image.alpha_composite(res,g); res=Image.alpha_composite(res,text)
res.convert("RGB").save(out); print(inter)
