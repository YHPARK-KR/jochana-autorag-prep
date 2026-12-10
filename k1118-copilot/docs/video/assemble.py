import subprocess as sp, sys, json
V=sys.argv[1]
def dur(f): return float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f]).strip())
GAP=0.7; LIVE_LEN=26.0
# (scene, [images or video], narration)
plan=[('s1',['s1.png']),('s2',['s2.png']),('s3',['s3.png']),('s4',['s4.png']),('s5',['s5.png']),('s6',['LIVE']),('s7',['s7a.png','s7b.png']),('s8',['s8a.png','s8b.png','s8c.png']),('s9',['s9.png'])]
clips=[]
for sc,vis in plan:
    a=f'{V}/vo/{sc}.mp3'; ad=dur(a)
    total = max(ad+GAP, LIVE_LEN) if vis==['LIVE'] else ad+GAP+(1.5 if sc=='s9' else 0)
    out=f'{V}/clip_{sc}.mp4'
    if vis==['LIVE']:
        src=f'{V}/live.webm'; ld=dur(src); f=ld/total
        vf=f"setpts=PTS/{f:.4f},fps=30,scale=1920:1080"
        cmd=['ffmpeg','-v','error','-y','-i',src,'-i',a,'-i',f'{V}/tag.png','-filter_complex',f'[0:v]{vf}[b];[b][2:v]overlay=W-w-28:28,format=yuv420p,fade=t=in:d=0.3,fade=t=out:st={total-0.3:.2f}:d=0.3[v];[1:a]apad,atrim=0:{total:.2f}[a]','-map','[v]','-map','[a]','-t',f'{total:.2f}']
    else:
        n=len(vis); per=total/n
        ins=[]; fl=''
        for i,im in enumerate(vis):
            ins+=['-loop','1','-t',f'{per:.2f}','-i',f'{V}/shots/{im}']
            fl+=f'[{i}:v]scale=1920:1080,fps=30,format=yuv420p,fade=t=in:d=0.3,fade=t=out:st={per-0.3:.2f}:d=0.3[v{i}];'
        fl+=''.join(f'[v{i}]' for i in range(n))+f'concat=n={n}:v=1:a=0[v];[{n}:a]apad,atrim=0:{total:.2f}[a]'
        cmd=['ffmpeg','-v','error','-y',*ins,'-i',a,'-filter_complex',fl,'-map','[v]','-map','[a]','-t',f'{total:.2f}']
    cmd+=['-c:v','libx264','-preset','fast','-crf','18','-pix_fmt','yuv420p','-r','30','-c:a','aac','-b:a','192k','-ar','44100','-ac','2',out]
    sp.run(cmd,check=True); clips.append(out); print(sc, round(total,2))
open(f'{V}/list.txt','w').write(''.join(f"file '{c}'\n" for c in clips))
sp.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',f'{V}/list.txt','-c','copy',f'{V}/k1118-demo.mp4'],check=True)
print('total', dur(f'{V}/k1118-demo.mp4'))
