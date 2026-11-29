import sys,re
src=open(sys.argv[1],encoding='latin-1').read().splitlines()
out=[];cur=None
for l in src:
    s=l.split(';')[0].strip()
    u=s.upper()
    m=re.match(r'PROC\s+(\w+)',s,re.I)
    if m: cur=m.group(1); out.append(f'{cur} PROC NEAR'); continue
    if u=='ENDP' or re.match(r'ENDP\s+\w+',s,re.I):
        out.append(f'{cur} ENDP'); cur=None; continue
    if re.match(r'SEGMENT\s+\w+\s+USE32',s,re.I) or u=='ENDS' or u in('IDEAL','MASM'): out.append(';'+l); continue
    l=re.sub(r'\bSETFLAG\b','or',l,flags=re.I);l=re.sub(r'\bMASKFLAG\b','and',l,flags=re.I)
    l=re.sub(r'\bALIGN\s+16\b','ALIGN 4',l,flags=re.I)
    out.append(l)
if not any(x.strip().upper()=='END' for x in out): out.append('END')
open(sys.argv[2],'w').write('\n'.join(out)+'\n')
