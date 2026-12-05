"""Temporary Spanish narration, used only after an authorized quota fallback."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
import edge_tts

VOICE = 'es-DO-RamonaNeural'
PROFILE = 'edge-tts-es-DO-RamonaNeural'


def duration(path):
    seconds=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(path)]))
    if seconds <= 0:
        raise RuntimeError('Narration segment has no audio')
    return seconds


def generate_edge_voice(texts, output):
    if not texts or any(not t.strip() for t in texts):
        raise ValueError('Narration segments must contain text')
    output=Path(output); output.parent.mkdir(parents=True,exist_ok=True)
    work=output.parent/'fallback-segments';work.mkdir(exist_ok=True)
    cache=Path(os.environ.get('CAMPEACH_VOICE_CACHE','/tmp/campeach-voice'))/'edge-spanish'
    cache.mkdir(parents=True,exist_ok=True)

    async def fetch_segments():
        sources=[]
        for text in texts:
            digest=hashlib.sha256((VOICE+'\n'+text).encode()).hexdigest()
            target=cache/(digest+'.mp3')
            if not target.exists():
                pending=cache/(digest+'.partial.mp3')
                try:
                    await edge_tts.Communicate(text,VOICE,proxy=os.environ.get('HTTPS_PROXY'),connect_timeout=20,receive_timeout=60).save(str(pending))
                    duration(pending)
                    pending.replace(target)
                finally:
                    pending.unlink(missing_ok=True)
            sources.append(target)
        return sources

    sources=asyncio.run(fetch_segments())
    subprocess.run(['ffmpeg','-y','-loglevel','error','-f','lavfi','-i','anullsrc=r=48000:cl=mono','-t','0.2',str(work/'pause.wav')],check=True)
    timings=[];cursor=0;concat=[]
    for i,(text,source) in enumerate(zip(texts,sources)):
        wave=work/f'segment-{i}.wav'
        subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(source),'-ar','48000','-ac','1',str(wave)],check=True)
        seconds=duration(wave)
        timings.append({'text':text,'start':cursor,'end':cursor+seconds,'duration':seconds})
        cursor+=seconds;concat.append(f"file 'segment-{i}.wav'")
        if i<len(texts)-1:
            concat.append("file 'pause.wav'");cursor+=.2
    manifest=work/'concat.txt';manifest.write_text('\n'.join(concat)+'\n')
    subprocess.run(['ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i',str(manifest),'-af','loudnorm=I=-16:TP=-1.5:LRA=7','-ar','48000','-ac','1',str(output)],check=True)
    if abs(duration(output)-cursor)>.1:
        raise RuntimeError('Complete narration length mismatch')
    output.with_suffix('.json').write_text(json.dumps(timings,ensure_ascii=False))
    output.with_suffix('.provider.json').write_text(json.dumps({'profile':PROFILE,'voice':VOICE,'temporary':True}))
    return timings
