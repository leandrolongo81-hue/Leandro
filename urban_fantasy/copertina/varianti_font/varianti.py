import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
F="/tmp/claude-0/s/229857901397/scratchpad/fonts/"
SRC="/home/user/Leandro/urban_fantasy/copertina/copertina-senza-testo.png"
INTER="/usr/share/fonts/opentype/inter/Inter-Light.otf"
def mk(path,size,w=None):
    f=ImageFont.truetype(path,size)
    if w:
        try: f.set_variation_by_axes([w])
        except Exception: pass
    return f
def width(txt,f,tr):
    d=ImageDraw.Draw(Image.new("L",(1,1))); return sum(d.textlength(c,font=f) for c in txt)+tr*(len(txt)-1)
def fit(path,txt,target,tr,w=None):
    s=20
    while width(txt,mk(path,s+2,w),tr*(s+2)/100)<=target: s+=2
    return mk(path,s,w), tr*s/100
def line(layer,txt,f,y,tr,fill):
    d=ImageDraw.Draw(layer); x=(layer.size[0]-width(txt,f,tr))/2
    for c in txt: d.text((x,y),c,font=f,fill=fill); x+=d.textlength(c,font=f)+tr
def render(v,out):
    im=Image.open(SRC).convert("RGBA"); W,H=im.size
    t1,t1w=fit(F+v["t"],v.get("l1","CRONACHE DI UNA"),600,v.get("tr1",22),v.get("w1"))
    t2,t2w=fit(F+v["t"],"KITSUNE",680,v.get("tr2",10),v.get("w2"))
    st,stw=fit(F+v["s"],"Prima coda – Il risveglio",470,v.get("trs",2),v.get("ws"))
    au=mk(INTER,30)
    y1=62; y2=y1+t1.size*1.15; y3=y2+t2.size*1.2
    L=[(v.get("l1","CRONACHE DI UNA"),t1,y1,t1w),("KITSUNE",t2,y2,t2w),("Prima coda – Il risveglio",st,y3,stw),("SALENTINO44",au,H-72,9)]
    mk_l=lambda: Image.new("RGBA",im.size,(0,0,0,0))
    sh,gl,tx=mk_l(),mk_l(),mk_l()
    for t,f,y,tr in L:
        line(sh,t,f,y+3,tr,(0,0,0,200)); line(gl,t,f,y,tr,(70,150,255,255)); line(tx,t,f,y,tr,(246,244,238,255))
    r=Image.alpha_composite(im,sh.filter(ImageFilter.GaussianBlur(6)))
    r=Image.alpha_composite(r,gl.filter(ImageFilter.GaussianBlur(14)))
    r=Image.alpha_composite(r,tx); r.convert("RGB").save(out); print(out, y3+st.size)
V={
 "A_cinzel":dict(t="Cinzel%5Bwght%5D.ttf",w1=500,w2=600,s="CormorantGaramond-Italic%5Bwght%5D.ttf",ws=500),
 "B_playfair":dict(t="PlayfairDisplay%5Bwght%5D.ttf",w1=400,w2=500,tr1=18,tr2=6,s="PlayfairDisplay-Italic%5Bwght%5D.ttf",ws=400),
 "C_marcellus":dict(t="Marcellus-Regular.ttf",s="Unna-Italic.ttf"),
 "D_decorative":dict(t="CinzelDecorative-Regular.ttf",tr2=6,s="CormorantGaramond-Italic%5Bwght%5D.ttf",ws=500),
 "E_josefin":dict(t="JosefinSans%5Bwght%5D.ttf",w1=300,w2=200,tr1=30,tr2=18,s="JosefinSans-Italic%5Bwght%5D.ttf",ws=300),
}
for k,v in V.items(): render(v,f"/tmp/claude-0/s/229857901397/scratchpad/cop/v_{k}.png")
# foglio di confronto: parte alta di ogni variante
ims=[Image.open(f"/tmp/claude-0/s/229857901397/scratchpad/cop/v_{k}.png").crop((0,0,1024,420)).resize((512,210)) for k in V]
sheet=Image.new("RGB",(1024,210*3+40),(20,20,30)); d=ImageDraw.Draw(sheet); lab=mk(INTER,18)
for i,(k,im) in enumerate(zip(V,ims)):
    x=(i%2)*512; y=(i//2)*(210+10)
    sheet.paste(im,(x,y)); d.rectangle((x,y,x+34,y+26),fill=(0,0,0)); d.text((x+10,y+3),k[0],font=lab,fill=(255,255,255))
sheet.save("/tmp/claude-0/s/229857901397/scratchpad/cop/confronto.png")
