#!/usr/bin/env python3
"""般若心経の印刷用シート（A4 縦書き・ふりがな付き）を SVG に組む。文字は輪郭にするので、どの環境でも同じ形で出る。
使い方: python3 make_insatsu_sheet.py ku.json ShipporiMincho-Medium.ttf out.svg"""
import json,sys
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
src,font,out=sys.argv[1:4]
ku=[[tuple(x) for x in k] for k in json.load(open(src))]
tt=TTFont(font); gs=tt.getGlyphSet(); upm=tt['head'].unitsPerEm
face=hb.Face(hb.Blob.from_file_path(font)); hf=hb.Font(face); order=tt.getGlyphOrder()
def vglyph(c):
    c={"｜":"ー"}.get(c,c)     # データでは縦棒で書いてある長音
    b=hb.Buffer(); b.add_str(c); b.direction='ttb'; b.script='Hira'; b.language='ja'
    hb.shape(hf,b,{'vert':True}); g=order[b.glyph_infos[0].codepoint]
    assert g!='.notdef',c
    return g
W,H=182.0,269.0            # A4 から余白 14mm を引いた大きさ。余白は SVG の中に含める（印刷の余白が「なし」でも端に付かない）
EM=7.4; PITCH=8.95; RUBY=3.45; GAPMIN=4.0
title,body,close=ku[0],ku[1:-1],ku[-1]
seq=body+[close]
def dp(n):                 # 句の途中で折らず、列の長さがそろう区切りを選ぶ
    L=[len(k)*PITCH for k in seq]; N=len(seq); INF=1e18
    def cost(i,j,last):
        s=sum(L[i:j]); g=j-i-1; free=H-s
        if g==0 or free<g*GAPMIN: return INF
        if last: return 0
        return (free/g-7)**2*g
    best=[[INF]*(N+1) for _ in range(n+1)]; pre={}; best[0][0]=0
    for c in range(1,n+1):
        for j in range(1,N+1):
            for i in range(j):
                if best[c-1][i]<INF:
                    v=best[c-1][i]+cost(i,j,c==n)
                    if v<best[c][j]: best[c][j]=v; pre[c,j]=i
    if best[n][N]>=INF: return None
    r=[];j=N
    for c in range(n,0,-1): i=pre[c,j]; r.append(seq[i:j]); j=i
    return best[n][N],r[::-1]
res=[(n,dp(n)) for n in range(9,14)]
for n,r in res: print(n,r and round(r[0]))
n,(c,cols)=min(((n,r) for n,r in res if r),key=lambda x:x[1][0])
cols=[[title]]+cols
defs={}; uses=[]
def put(ch,cx,cy,em):      # 字面の中心を枠の中心に置く。小書きのかなは縦書き用の位置を保つ
    g=vglyph(ch)
    if g not in defs:
        p=SVGPathPen(gs,ntos=lambda v:str(round(v))); gs[g].draw(p); defs[g]=(len(defs),p.getCommands())
    s=em/upm; asc=0.88*upm; w=tt['hmtx'][g][0]
    uses.append(f'<use href="#g{defs[g][0]}" transform="matrix({s:.5f} 0 0 {-s:.5f} {cx-w*s/2:.2f} {cy-em/2+asc*s:.2f})"/>')
cp=(W-EM-RUBY)/(len(cols)-1)
for ci,col in enumerate(cols):
    x=W-RUBY-EM/2-ci*cp
    used=sum(map(len,col))*PITCH; gaps=len(col)-1
    last=ci==len(cols)-1
    g=(H-used)/gaps if gaps and not last else 7
    y=0
    for k in col:
        for kan,yomi in k:
            cy=y+PITCH/2; put(kan,x,cy,EM)
            r=min(RUBY,(PITCH-.1)/max(len(yomi),1)*1.0) if len(yomi)>2 else RUBY
            top=cy-len(yomi)*r/2
            for i,h in enumerate(yomi): put(h,x+EM/2+RUBY/2+.05,top+r*(i+.5),r)
            y+=PITCH
        y+=g
    print(ci,round(g,1),'　'.join(''.join(a for a,_ in k) for k in col))
svg=(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-14 -14 210 297" width="210mm" height="297mm" role="img" aria-label="般若心経の全文（ふりがな付き・縦書き）"><defs>'
 +''.join(f'<path id="g{i}" d="{d}"/>' for i,d in defs.values())+'</defs><g fill="#000">'+''.join(uses)+'</g></svg>')
open(out,'w').write(svg); print(len(svg))
