from boot24 import *
from video24 import Source,VideoEngine,H23VideoEngine,Controls
import argparse,time,uuid,numpy as np

def main():
    p=argparse.ArgumentParser(description='H24 DEVELOPMENT automatic offline runtime. No webcam accuracy claim.')
    src=p.add_mutually_exclusive_group();src.add_argument('--recording');src.add_argument('--video')
    p.add_argument('--timestamps');p.add_argument('--headless',action='store_true');p.add_argument('--max-frames',type=int);p.add_argument('--start-paused',action='store_true');p.add_argument('--stay-open',action='store_true');p.add_argument('--mode',choices=('H24','H23','H10'),default='H24');p.add_argument('--list',action='store_true');p.add_argument('--preview-frame',type=int)
    a=p.parse_args()
    if a.headless and a.start_paused:p.error('--start-paused requires the native GUI')
    if a.max_frames is not None and a.max_frames<1:p.error('--max-frames must be positive')
    if a.list:
        for x in rows(OUT/'COHORT_INVENTORY.csv'):
            if x['selected']=='True':print(x['recording_id'],x['activity'],x['participant_id'],'DEVELOPMENT')
        return
    if a.mode=='H24' and not read(OUT/'audit/numeric_admission.json')['PASS']:raise RuntimeError('H24 rejected by safety gates; use H10 rollback')
    loaded=runtime();r=loaded.runtime;cv=r.cv2;bundle=load_bundle();mode=a.mode if a.mode in ('H10','H23') else 'CANDIDATE_A'
    engine=VideoEngine(loaded,mode,bundle);controls=Controls(engine)
    rid=a.recording or (None if a.video else read(OUT/'DEFAULT_DEMO.json')['recording_id']);source=Source(rid,a.video,a.timestamps)
    session=OUT/'sessions'/('offline_'+time.strftime('%Y%m%dT%H%M%S')+'_'+uuid.uuid4().hex[:8]);session.mkdir();trace=[];actions=[];paused=a.start_paused;last=None;running=True;raw=[None]
    infer=engine.c.infer
    def capture(v):
        out=infer(v);raw[0]=out.numpy()[0].copy();return out
    engine.c.infer=capture
    try:
        while running:
            if not paused or last is None:
                start=time.perf_counter_ns();item=source.next()
                if item is None:
                    if a.stay_open and not a.headless:paused=True
                    else:break
                else:
                    i,image,stamp=item;image,lm,result,stages=engine.process(image,stamp);ms=(time.perf_counter_ns()-start)/1e6
                    body=result.pop('body');credit=result.pop('credit');ep=engine.c.probabilities
                    if lm is None:raw[0]=None
                    rawtop=str(engine.c.classes[int(np.argmax(raw[0]))]) if raw[0] is not None else 'No Pose'
                    ematop=str(engine.c.classes[int(np.argmax(ep))]) if ep is not None else 'No Pose'
                    reject='NO_POSE' if lm is None else 'CONFIDENCE_BELOW_0.65' if result['raw_model_label']=='Unknown' else 'ACCEPTED'
                    visibility=max(min(lm[k+s].visibility for k in (11,13,15,23,25,27)) for s in (0,1)) if lm else 0.
                    trace.append(dict(frame_index=i,source_seconds=float(stamp),generation=controls.generation,**result,mlp_raw_top=rawtop,ema_top=ematop,rejection_reason=reject,chain_visibility=visibility,timer_status='UNVERIFIED_SESSION_NO_NEW_HUMAN_REFERENCE',decode_inclusive_ms=ms,**stages))
                    last=(image,lm,result,ms,rawtop,ematop,reject,visibility,float(stamp),i)
            if a.headless and (a.preview_frame is None or last[-1]!=a.preview_frame):
                if a.max_frames and len(trace)>=a.max_frames:break
                continue
            image,lm,result,ms,rawtop,ematop,reject,visibility,sec,i=last;picture=image.copy()
            if lm:
                for j,k in r.mp.solutions.pose.POSE_CONNECTIONS:
                    if min(lm[j].visibility,lm[k].visibility)>=.5:cv.line(picture,(int(lm[j].x*picture.shape[1]),int(lm[j].y*picture.shape[0])),(int(lm[k].x*picture.shape[1]),int(lm[k].y*picture.shape[0])),(70,230,100),1)
            canvas=np.full((max(430,picture.shape[0]),picture.shape[1]+440,3),24,np.uint8);canvas[:picture.shape[0],:picture.shape[1]]=picture
            lines=[f'PoseFit H24 | {a.mode} | '+('PAUSED' if paused else 'RUNNING'),'DEVELOPMENT - no production promotion',f'Frame {i} | source {sec:.3f}s',f'Raw MLP: {rawtop}',f'EMA top: {ematop}',f'Accepted model: {result["raw_model_label"]}',f'Confidence: {result["model_confidence"]:.3f} | {reject}',f'Final automatic: {result["label"]}',f'Reason: {result["decision_reason"]}',f'Chain visibility (min): {visibility:.2f}',f'Squat: {result["squat"]} ({result["squat_state"]})',f'Push-up: {result["pushup"]} ({result["pushup_state"]})',f'Plank: {result["plank_total"]:.3f}s ({result["plank_state"]})','Timer: UNVERIFIED session / no live human GT',f'{1000/max(ms,.001):.1f} FPS | latency {ms:.1f}ms','SPACE pause/resume | R reset | Q close','1 H24 automatic | 2 H10 automatic','Exercise selection is not an inference input']
            for j,line in enumerate(lines):cv.putText(canvas,line,(picture.shape[1]+10,22+j*22),cv.FONT_HERSHEY_SIMPLEX,.43,(235,235,235),1,cv.LINE_AA)
            if a.preview_frame==i:cv.imwrite(str(session/'preview.png'),canvas)
            if a.headless:
                if a.max_frames and len(trace)>=a.max_frames:break
                continue
            cv.imshow('PoseFit H24 technical QA',canvas);key=cv.waitKey(30 if paused else 1)&255
            if key in (ord('q'),27):running=False
            elif key==ord(' '):
                paused=not paused
                if paused:controls.pause()
                else:controls.resume()
                actions.append(dict(action='pause' if paused else 'resume',frame_index=i,generation=controls.generation))
            elif key==ord('r'):
                controls.reset();actions.append(dict(action='reset',frame_index=i,generation=controls.generation));last=None
            elif key in (ord('1'),ord('2')):
                controls.switch('CANDIDATE_A' if key==ord('1') else 'H10');a.mode='H24' if key==ord('1') else 'H10';actions.append(dict(action='switch_'+a.mode,frame_index=i,generation=controls.generation));last=None
            if a.max_frames and len(trace)>=a.max_frames:break
    finally:source.close();engine.close();cv.destroyAllWindows()
    if trace:table(session/'trace.csv',trace)
    save(session/'summary.json',dict(mode=a.mode,recording_id=rid,video=a.video,frames=len(trace),actions=actions,webcam_acceptance='NOT TESTED',new_human_reference=False,timer='UNVERIFIED session; research evaluation references are separate'))
    print('H24_SESSION',session,flush=True)
if __name__=='__main__':main()
