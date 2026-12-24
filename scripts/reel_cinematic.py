"""Render a verified Campeach cinematic cut from supplied footage and aligned speech.

No generation, no remote fetch and no publication. No loop of arbitrary footage.
Each scene must declare exact visual subject and corresponding complete narration
clip from an authorized asset. A separately prepared Google Flow opening is
optional for preparation, but required for the requested Flow format.
"""
import argparse, hashlib, json, math, re, subprocess
from pathlib import Path

FPS = 30
WIDTH, HEIGHT = 1080, 1920
STYLE = "2026-12-24-cinematic-matched"

def probe(path):
    p=Path(path)
    if not p.is_file():
        raise ValueError(f"Missing staged asset: {p.name}")
    raw=subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(p)],text=True)
    return json.loads(raw)

def filehash(path):
    sha=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1048576),b""):
            sha.update(chunk)
    return sha.hexdigest()

def make_plan(payload, directory, require_flow=True, probe_fn=probe):
    """Validate a prepared editorial manifest, check source media lengths and keep
    the footage/narration correspondence immutable. Tags are human-inspected, not
    inferred from filenames or randomly assigned from the camp catalog.
    """
    camp=str(payload.get("camp_id",""))
    if not re.fullmatch(r"[a-z0-9-]+",camp):
        raise ValueError("Invalid camp ID")
    scenes=payload.get("scenes",[])
    if not 3 <= len(scenes) <= 8:
        raise ValueError("Require three to eight scenes")
    if require_flow and scenes[0].get("source_kind")!="google-flow":
        raise ValueError("Google Flow opening missing; no substitute generator")
    directory=Path(directory).resolve()
    source_ids=set()
    clips=[]
    def asset(value):
        p=(directory/value).resolve()
        if directory not in p.parents:
            raise ValueError("Asset path outside prepared folder")
        return p
    for idx,s in enumerate(scenes):
        kind=s.get("source_kind")
        if kind not in ("drive-original","google-flow"):
            raise ValueError("Unknown footage provenance")
        vid=asset(s["video"]); aud=asset(s["voice"])
        if s.get("camp_id")!=camp:
            raise ValueError("Cross-camp footage not allowed")
        subject=s.get("visual_subject","").strip()
        txt=s.get("spoken_text","").strip()
        if not subject or not txt or not s.get("reviewed_match"):
            raise ValueError("Scene needs inspected footage-to-speech match")
        if kind=="google-flow":
            if not s.get("illustrative") or s.get("location_claim"):
                raise ValueError("AI sequence must not pretend to depict an actual amenity")
            if not s.get("approved_asset_id"):
                raise ValueError("Flow asset not authorized/staged")
        elif not s.get("drive_file_id"):
            raise ValueError("Drive footage needs its verified source ID")
        else:
            source_ids.add(s["drive_file_id"])
        vd, ad=probe_fn(vid),probe_fn(aud)
        vstream=next((x for x in vd["streams"] if x["codec_type"]=="video"),None)
        if not vstream or not any(x["codec_type"]=="audio" for x in ad["streams"]):
            raise ValueError("Wrong media stream")
        if kind=="drive-original" and max(vstream.get("width",0),vstream.get("height",0))<1920:
            raise ValueError("Original clip must support 1080p vertical rendering")
        start=float(s.get("source_start",0))
        voice_duration=float(ad["format"]["duration"])
        duration=math.ceil(max(voice_duration+.27,3.3 if idx==0 else 0)*FPS)/FPS
        rate=float(s.get('playback_rate',1))
        if rate not in (0.5,1.0): raise ValueError('Unsupported playback rate')
        if not all(math.isfinite(x) for x in (start,voice_duration,duration)) or start<0 or voice_duration<=0 or duration*rate+start>float(vd["format"]["duration"])+.01:
            raise ValueError("Insufficient footage; never loop or truncate narration")
        lines=s.get("caption_lines",[])
        if not lines or not all(isinstance(x,str) and len(x)<=39 for x in lines) or len(lines)>3:
            raise ValueError("Captions must fit mobile safe area")
        if " ".join(lines).strip()!=txt:
            raise ValueError("Captions must reproduce the supplied words exactly")
        clips.append(dict(s,video_path=str(vid),voice_path=str(aud),duration=duration,voice_duration=voice_duration))
    if len(source_ids)<3:
        raise ValueError("At least three distinct verified original Drive shots")
    seconds=sum(c["duration"] for c in clips)
    if not 15<=seconds<=40:
        raise ValueError("Runtime outside 15-40 seconds")
    return {"camp_id":camp,"clips":clips,"duration":seconds,"strategy_version":STYLE,
            "requires_ai_disclosure":any(c["source_kind"]=="google-flow" for c in clips)}

def ass_time(value):
    c=round(value*100)
    return f"{c//360000}:{c//6000%60:02}:{c//100%60:02}.{c%100:02}"

def safe_ass(value):
    return value.replace(chr(92),"").replace("{","").replace("}","").replace("\n"," ")

def ass_text(plan):
    ass="""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Voice,DejaVu Sans,48,&H00FFFFFF,&H00FFFFFF,&H00191813,&H00252018,-1,0,0,0,100,100,0,0,1,3,2,2,100,170,385,1
Style: Title,DejaVu Serif,78,&H00E9F8EB,&H00FFFFFF,&H00203320,&H0013130A,-1,0,0,0,100,100,1,0,1,4,8,8,85,165,285,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    t=0.0
    for clip in plan["clips"]:
        start=ass_time(t); end=ass_time(t+clip["voice_duration"])
        lines=r"\N".join(safe_ass(s) for s in clip["caption_lines"])
        ass+=f"Dialogue: 0,{start},{end},Voice,,0,0,0,,{lines}\n"
        if clip.get("title"):
            title=safe_ass(clip["title"].upper())
            if len(title)>25: raise ValueError("Short titles only")
            tags=r"{\fad(130,160)\frz-3\xshad4\yshad8}"
            title_end=ass_time(t+min(clip["duration"],2.7))
            ass+=f"Dialogue: 1,{start},{title_end},Title,,0,0,0,,{tags}{title}\n"
        t+=clip["duration"]
    return ass

def command(plan, subtitles, output):
    """Only edit existing authorized material; no synthesized beds or audio."""
    args=["ffmpeg","-hide_banner","-loglevel","error","-y","-filter_complex_threads","2"]
    filters=[]; pairs=[]
    for idx,c in enumerate(plan["clips"]):
        n=round(c["duration"]*FPS)
        args.extend(["-ss",str(c.get("source_start",0)),"-i",c["video_path"],"-i",c["voice_path"]])
        filters.extend([
            f"[{idx*2}:v]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase:flags=lanczos,crop={WIDTH}:{HEIGHT},setsar=1,setpts=PTS/{c.get('playback_rate',1)},fps={FPS},trim=end_frame={n},setpts=PTS-STARTPTS[v{idx}]",
            f"[{idx*2+1}:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=duration={c['duration']:.6f},asetpts=PTS-STARTPTS[a{idx}]"
        ])
        pairs.append(f"[v{idx}][a{idx}]")
    filters.append("".join(pairs)+f"concat=n={len(pairs)}:v=1:a=1[cut][voice]")
    # The CLI resolves subtitles to a generated local file; reject quoting ambiguities.
    escaped=str(subtitles)
    if any(c in escaped for c in ("'",":","\\","[","]",",")): raise ValueError("Unsupported subtitle path")
    filters.append(f"[cut]ass='{escaped}'[picture]")
    args.extend(["-filter_complex",";".join(filters),"-map","[picture]","-map","[voice]",
                 "-c:v","libx264","-threads","4","-preset","veryfast","-crf","22",
                 "-maxrate","4.3M","-bufsize","7M","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k",
                 "-movflags","+faststart",str(output)])
    return args

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--check-only",action="store_true")
    args=parser.parse_args()
    payload=json.loads(args.manifest.read_text())
    plan=make_plan(payload,args.manifest.parent)
    if args.check_only:
        print(json.dumps({"duration":plan["duration"],"strategy_version":STYLE,
                          "requires_ai_disclosure":plan["requires_ai_disclosure"],
                          "subjects":[c["visual_subject"] for c in plan["clips"]]},ensure_ascii=False))
        return
    if args.output is None or args.output.exists(): raise ValueError("Provide new local output path")
    subtitles=args.output.with_suffix(".ass")
    if subtitles.exists(): raise ValueError("Subtitle output already exists")
    subtitles.write_text(ass_text(plan),encoding="utf-8")
    subprocess.run(command(plan,subtitles,args.output),check=True)
    result=probe(args.output)
    v=next(s for s in result["streams"] if s["codec_type"]=="video")
    if (v["width"],v["height"],v["codec_name"])!=(1080,1920,"h264"):
        raise RuntimeError("Unexpected output format")
    if abs(float(result["format"]["duration"])-plan["duration"])>.12:
        raise RuntimeError("Rendered duration differs from scene plan")
    audit={"duration":plan["duration"],"camp_id":plan["camp_id"],"strategy_version":STYLE,
           "requires_ai_disclosure":plan["requires_ai_disclosure"],"sha256":filehash(args.output),
           "scenes":[{"subject":c["visual_subject"],"text":c["spoken_text"],"duration":c["duration"],
                      "source_kind":c["source_kind"],"source_id":c.get("drive_file_id") or c.get("approved_asset_id")} for c in plan["clips"]]}
    args.output.with_suffix(".audit.json").write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding="utf-8")

if __name__=="__main__": main()
