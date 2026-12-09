import time,traceback
from dataclasses import replace
from clock_runtime.clock_contract import packet_time
from .frame_pipeline import FrameGate,offer_latest
from .bundle_guard import BundleError

def inference_loop(source,slot,generation,stop,results,events):
    from .posefit_adapter import PoseFitAdapter
    adapter=None;last_seq=-1;gate=FrameGate();dropped=0
    try:
        adapter=PoseFitAdapter();events.put(('ready',getattr(adapter,'bundle_diagnostics',{})))
        while not stop.is_set():
            frame=slot.wait_for_frame(source.key,last_seq,timeout=.05)
            if frame is None:continue
            frame=replace(frame,captured=packet_time(frame.captured))
            if not gate.accept(frame.generation,frame.sequence,frame.captured,generation.value):last_seq=frame.sequence;continue
            if adapter.generation!=frame.generation:dropped=0;last_seq=frame.sequence-1
            dropped+=max(0,frame.sequence-last_seq-1);last_seq=frame.sequence
            result=adapter.process(frame,dropped)
            if not stop.is_set() and result.generation==generation.value:offer_latest(results,result)
    except BundleError as exc:events.put(('error',dict(stage=exc.category,message=str(exc),code=exc.code,detail=exc.detail,traceback=traceback.format_exc())))
    except BaseException as exc:events.put(('error',dict(stage='inference',message=str(exc),traceback=traceback.format_exc())))
    finally:
        try:
            if adapter is not None:adapter.close()
            events.put(('inference_closed',{}))
        except BaseException as exc:events.put(('error',dict(stage='Pose cleanup',message=str(exc),traceback=traceback.format_exc())))
        # Do not hang exit on an unread image in multiprocessing's feeder pipe.
        results.cancel_join_thread()
