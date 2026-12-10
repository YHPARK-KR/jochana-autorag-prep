import subprocess as sp, sys, re, os
V=sys.argv[1]
def dur(f): return float(sp.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f]).strip())
def marks(log):
    m=dict(re.findall(r'MARK (\w+) ([\d.]+)', open(log).read())); return float(m['load_start']), float(m['load_end'])
from PIL import Image, ImageDraw, ImageFont
F=ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc',34,index=6)
def tag(text, path):
    w=int(F.getlength(text))+44; im=Image.new('RGBA',(w,64),(0xe3,0x26,0x2d,255)); d=ImageDraw.Draw(im); d.text((22,11),text,font=F,fill=(0xff,0xfd,0xfa,255)); im.save(path)
tag('실제 실행 화면', f'{V}/tag_1x.png')
GAP=0.7
F2=ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc',30,index=6)
F3=ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc',38,index=6)
def pill(text, path, font, pad=(28,12), bg=(0x14,0x11,0x0f,235)):
    w=int(font.getlength(text))+pad[0]*2; h=font.size+pad[1]*2+6
    im=Image.new('RGBA',(w,h),(0,0,0,0)); d=ImageDraw.Draw(im); d.rounded_rectangle([0,0,w-1,h-1],radius=h//2,fill=bg); d.text((pad[0],pad[1]-1),text,font=font,fill=(0xff,0xfd,0xfa,255)); im.save(path); return path
TOP={'s1':'장면 1. 소개','s2':'장면 2. 왜 지금 필요한가','s3':'장면 3. 무엇이 어려운가 (실제 화면)','s6':'장면 4. 실제 실행: 누리온로보틱스 변환','s7':'장면 5. 결과: 전환 전 | 전환 후','s8':'장면 6. 보류 계정: AutoRAG Agent 실제 호출','s9':'장면 7. 실제 공시 결과'}
BOT={'s3':'회계사가 고객사마다 계정 수십 개 × 3개년을 손으로 판단','s6':'AutoRAG 검색(임베딩 Qwen) → Qwen 세 자리 판단 → 코드 판정 → 3개년 검산','s7':'3개년 세전이익·당기순이익 검산 통과, 정답표 16줄 모두 일치','s8':'Agent가 근거를 더 찾고, 범주는 회계사가 확정'}
def vclip(src, segs, out):
    # segs: [(start,end,speed)]
    parts=[]; fl=''; i=0
    for (a,b,s) in segs:
        t=f'{V}/tag_{s}.png'
        if s>1 and not os.path.exists(t): tag(f'로딩 구간 {s}배속', t)
        if s==1: t=f'{V}/tag_1x.png'
        fl+=f'[0:v]trim={a:.2f}:{b:.2f},setpts=(PTS-STARTPTS)/{s},crop=1536:864:0:0,scale=1920:1080:flags=lanczos,fps=30[r{i}];[r{i}][t{i}]overlay=W-w-28:28:shortest=1[v{i}];'
        parts.append(t); i+=1
    ins=['-i',src]
    for k,t in enumerate(parts): ins+=['-loop','1','-i',t]
    fl=fl.replace('[t','[T')
    for k in range(i): fl=fl.replace(f'[T{k}]',f'[{k+1}:v]')
    fl+=''.join(f'[v{k}]' for k in range(i))+f'concat=n={i}:v=1:a=0,format=yuv420p[v]'
    sp.run(['ffmpeg','-v','error','-y',*ins,'-filter_complex',fl,'-map','[v]','-shortest','-c:v','libx264','-preset','fast','-crf','18','-r','30','-an',out],check=True)
    return dur(out)
def still(img, d, out):
    sp.run(['ffmpeg','-v','error','-y','-loop','1','-t',f'{d:.2f}','-i',img,'-vf','scale=1920:1080,fps=30,format=yuv420p','-c:v','libx264','-preset','fast','-crf','18','-an',out],check=True)
def concat(files, out):
    open(f'{V}/l.txt','w').write(''.join(f"file '{f}'\n" for f in files))
    sp.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',f'{V}/l.txt','-c','copy',out],check=True)
def mux(video, audio, out, fade=True):
    d=dur(video); sc=os.path.basename(out)[2:-4]
    ins=['-i',video,'-i',audio]; ov='[0:v]'; n=2
    if sc in TOP:
        ins+=['-i',pill(TOP[sc],f'{V}/top_{sc}.png',F2)]; ov+=f'[{n}:v]overlay=(W-w)/2:22[o{n}];'; last=f'[o{n}]'; n+=1
    else: last='[0:v]'; ov=''
    if sc in BOT:
        ins+=['-i',pill(BOT[sc],f'{V}/bot_{sc}.png',F3,pad=(36,14))]; ov+=f'{last}[{n}:v]overlay=(W-w)/2:H-h-40[o{n}];'; last=f'[o{n}]'; n+=1
    sp.run(['ffmpeg','-v','error','-y',*ins,'-filter_complex',f'{ov}{last}fade=t=in:d=0.3,fade=t=out:st={d-0.3:.2f}:d=0.3[v];[1:a]apad,atrim=0:{d:.2f}[a]','-map','[v]','-map','[a]','-c:v','libx264','-preset','fast','-crf','18','-r','30','-c:a','aac','-b:a','192k','-ar','44100','-ac','2','-t',f'{d:.2f}',out],check=True)
clips=[]
for sc,imgs in [('s1',['s1.png']),('s2',['s2.png']),('s3',['s3app.png'])]:
    a=f'{V}/vo/{sc}.mp3'; still(f'{V}/shots/{imgs[0]}', dur(a)+GAP, f'{V}/v_{sc}.mp4'); mux(f'{V}/v_{sc}.mp4', a, f'{V}/c_{sc}.mp4'); clips.append(f'{V}/c_{sc}.mp4')
# s6 live: narration s6 -> s4 -> s5 over one continuous real run
aud=f'{V}/demo_vo.wav'
sp.run(['ffmpeg','-v','error','-y','-i',f'{V}/vo/s6.mp3','-i',f'{V}/vo/s4.mp3','-i',f'{V}/vo/s5.mp3','-filter_complex','[0:a]apad=pad_dur=0.6[a0];[1:a]apad=pad_dur=0.6[a1];[2:a]apad=pad_dur=0.7[a2];[a0][a1][a2]concat=n=3:v=0:a=1[a]','-map','[a]','-ar','44100','-ac','2',aud],check=True)
A=dur(aud); src=f'{V}/live_cur.webm'; L=dur(src); ls,le=marks(f'{V}/rc_live.log')
inter=ls+1.0-1.0; tail=(L-0.3)-le
sp_live=max(2,int((le-ls-1.0)/(A-inter-tail)))
vclip(src,[(1.0,ls+1.0,1),(ls+1.0,le,sp_live),(le,L-0.3,1)],f'{V}/v_s6r.mp4')
gap=A+0.4-dur(f'{V}/v_s6r.mp4')
sp.run(['ffmpeg','-v','error','-y','-i',f'{V}/v_s6r.mp4','-vf',f'tpad=stop_mode=clone:stop_duration={max(gap,0.05):.2f}','-c:v','libx264','-preset','fast','-crf','18','-an',f'{V}/v_s6.mp4'],check=True)
mux(f'{V}/v_s6.mp4',aud,f'{V}/c_s6.mp4'); clips.append(f'{V}/c_s6.mp4')
# s7 stills
a=f'{V}/vo/s7.mp3'; d=dur(a)+GAP; still(f'{V}/shots/s7a.png',d/2,f'{V}/v7a.mp4'); still(f'{V}/shots/s7b.png',d/2,f'{V}/v7b.mp4'); concat([f'{V}/v7a.mp4',f'{V}/v7b.mp4'],f'{V}/v_s7.mp4'); mux(f'{V}/v_s7.mp4',a,f'{V}/c_s7.mp4'); clips.append(f'{V}/c_s7.mp4')
# s8: 보류 still + agent live + 회계사 확정 still
src=f'{V}/agent_cur.webm'; L=dur(src); as_,ae=marks(f'{V}/rc_agent.log')
sp_ag=max(2,int((ae-as_-1.5)/8))
still(f'{V}/shots/s8a.png',4.0,f'{V}/v8a.mp4')
vclip(src,[(1.0,as_+1.5,1),(as_+1.5,ae,sp_ag),(ae,L-0.3,1)],f'{V}/v8b.mp4')
still(f'{V}/shots/s8c.png',4.0,f'{V}/v8c.mp4')
concat([f'{V}/v8a.mp4',f'{V}/v8b.mp4',f'{V}/v8c.mp4'],f'{V}/v_s8.mp4'); mux(f'{V}/v_s8.mp4',f'{V}/vo/s8.mp3',f'{V}/c_s8.mp4'); clips.append(f'{V}/c_s8.mp4')
a=f'{V}/vo/s9.mp3'; still(f'{V}/shots/s9.png',dur(a)+GAP+1.5,f'{V}/v_s9.mp4'); mux(f'{V}/v_s9.mp4',a,f'{V}/c_s9.mp4'); clips.append(f'{V}/c_s9.mp4')
concat(clips, f'{V}/k1118-demo-v2.mp4')
for c in clips: print(os.path.basename(c), round(dur(c),1))
print('speeds live', sp_live, 'agent', sp_ag, 'TOTAL', round(dur(f'{V}/k1118-demo-v2.mp4'),1))
