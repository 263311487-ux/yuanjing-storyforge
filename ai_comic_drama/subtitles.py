"""Provider-neutral SRT generation from manifest dialogue timing."""
import re

def segments(text, duration, *, start=0.0, speaker="", max_chars=32):
    text=(text or "").replace("\n"," ").strip()
    if not text: return []
    parts=[x.strip() for x in re.split(r"(?<=[。！？….!?])", text) if x.strip()]
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    parts = [s[i:i+max_chars] for s in parts for i in range(0, len(s), max_chars)]
    weights=[max(len(x),1) for x in parts]; total=sum(weights); t=float(start); window=max(float(duration),0.1); out=[]
    for i,part in enumerate(parts):
        end=float(start)+window*sum(weights[:i+1])/total
        out.append({"start":round(t,3),"end":round(min(end,float(start)+window),3),"text":part,"speaker":speaker}); t=end
    return out

def timestamp(seconds):
    minutes, ms = divmod(round(max(0, seconds) * 1000), 60000)
    h, m = divmod(minutes, 60)
    s = ms / 1000
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".",",")

def srt_for_manifest(manifest):
    entries=[]; offset=0.0
    for shot in manifest.get("shots",[]):
        entries += segments(shot.get("subtitle", shot.get("dialogue") or shot.get("text") or ""),shot.get("duration",0),start=offset,speaker=shot.get("speaker") or shot.get("voice") or "")
        offset += float(shot.get("duration",0) or 0)
    lines=[]
    for i,seg in enumerate(entries,1): lines += [str(i),f"{timestamp(seg['start'])} --> {timestamp(seg['end'])}",(seg['speaker']+"：" if seg['speaker'] else "")+seg['text'],""]
    return "\n".join(lines)
