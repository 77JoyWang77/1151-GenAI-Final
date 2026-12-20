"""narration.json → TTS（Yating）→ 每段影片 → 串接 → 燒字幕 → demo.mp4"""
import json
import re
import subprocess
import sys
from pathlib import Path

PRES = Path(sys.argv[1]).resolve()
RATE = sys.argv[2] if len(sys.argv) > 2 else "1.05"
NARRATION = sys.argv[3] if len(sys.argv) > 3 else "narration.json"
OUTNAME = sys.argv[4] if len(sys.argv) > 4 else "demo.mp4"
BREAK_LONG, BREAK_SHORT = 300, 100  # 句間停頓（毫秒）
SCRATCH = Path(__file__).resolve().parent
WORK = PRES / "video_build"
WORK.mkdir(exist_ok=True)
DEMO = next((PRES / "demo" / "video").glob("*.webm"), None)  # 舊版示範模式錄影；沒有也能跑
PAD = 0.6  # 每段結尾留白


def run(cmd, cwd=None):
    subprocess.run(cmd, check=True, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def duration(f):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def chunks(text, limit=24):
    """字幕切段：在標點後斷開，每段不超過 limit 字。"""
    parts = [p for p in re.split(r"(?<=[。；：，、？！])", text) if p.strip()]
    out, cur = [], ""
    for p in parts:
        if cur and len(cur) + len(p) > limit:
            out.append(cur)
            cur = ""
        cur += p
    if cur:
        out.append(cur)
    return [c.rstrip("，、；：") for c in out]


def ts(t):
    h, m = int(t // 3600), int(t % 3600 // 60)
    s = t % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"


def edge_wav(text, voice_rate, wav):
    """Edge 神經語音：逐句合成（快取），句間補 350ms 靜音，串成一個 wav。"""
    import asyncio, hashlib, edge_tts
    voice, rate = voice_rate.split("@")
    cache = WORK / "edge_cache"
    cache.mkdir(exist_ok=True)
    sents = [x for x in re.split(r"(?<=[。；：！？])", text) if x.strip()]
    files = []
    for sent in sents:
        f = cache / (hashlib.md5(f"{voice}|{rate}|{sent}".encode()).hexdigest() + ".mp3")
        for attempt in range(4):
            if f.exists() and f.stat().st_size > 1000:
                break
            try:
                asyncio.run(edge_tts.Communicate(sent, voice, rate=rate).save(str(f)))
            except Exception:
                f.unlink(missing_ok=True)
        files.append(f)
    inputs, labels = [], []
    for k, f in enumerate(files):
        inputs += ["-i", str(f)]
        labels.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=mono[a{k}];")
    sil = "anullsrc=r=48000:cl=mono,atrim=duration=0.35[s];"
    seq = "".join(f"[a{k}]" + ("[s%d]" % k if k < len(files) - 1 else "") for k in range(len(files)))
    splits = len(files) - 1
    fc = "".join(labels)
    if splits:
        fc += sil + "[s]asplit=%d%s;" % (splits, "".join("[s%d]" % k for k in range(splits)))
    fc += seq + "concat=n=%d:v=0:a=1[out]" % (len(files) + splits)
    run(["ffmpeg", "-y", *inputs, "-filter_complex", fc, "-map", "[out]", str(wav)])


segments = json.loads((PRES / NARRATION).read_text(encoding="utf-8"))


def ssml(t):
    t = re.sub(r"([。；：])", rf"\1<break time='{BREAK_LONG}ms'/>", t)
    t = re.sub(r"([，、])", rf"\1<break time='{BREAK_SHORT}ms'/>", t)
    return f"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='zh-TW'>{t}</speak>"


srt, t0, parts = [], 0.0, []
for i, seg in enumerate(segments, 1):
    txt = WORK / f"t{i:02d}.txt"
    wav = WORK / f"a{i:02d}.wav"
    if "@" in RATE:  # 例如 zh-TW-HsiaoChenNeural@-8%
        edge_wav(seg["text"], RATE, wav)
    else:
        txt.write_text(ssml(seg["text"]), encoding="utf-8")
        run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRATCH / "tts_winrt.ps1"),
             "-TextFile", str(txt), "-OutWav", str(wav), "-Voice", "Microsoft Yating", "-Rate", RATE, "-Ssml"])
    a = duration(wav)
    d = a + PAD
    mp4 = WORK / f"s{i:02d}.mp4"
    audio = ["-i", str(wav), "-af", f"apad=pad_dur={PAD}", "-c:a", "aac", "-ar", "48000", "-ac", "2"]
    common = ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", "-t", f"{d:.3f}"]
    if seg["visual"] == "demo":
        span = seg["demo_end"] - seg["demo_start"]
        speed = d / span  # >1 放慢、<1 加快，讓畫面剛好配合旁白
        run(["ffmpeg", "-y", "-ss", str(seg["demo_start"]), "-t", str(span), "-i", str(DEMO), *audio,
             "-filter:v", f"setpts={speed:.4f}*PTS,scale=1920:1080,fps=30", "-map", "0:v", "-map", "1:a", *common, str(mp4)])
    elif seg["visual"] == "live":
        # clips：[[開始, 結束, 相對速度], ...]；依相對速度分配這段旁白的長度，整段剛好等於旁白
        clips = seg["clips"]
        weights = [(e - s0) / sp for s0, e, sp in clips]
        parts_f, labels = [], []
        for k, ((s0, e, sp), w) in enumerate(zip(clips, weights)):
            factor = d * w / sum(weights) / (e - s0)  # <1 加速
            parts_f.append(f"[0:v]trim=start={s0}:end={e},setpts=(PTS-STARTPTS)*{factor:.5f}[v{k}]")
            labels.append(f"[v{k}]")
        fc = ";".join(parts_f) + f";{''.join(labels)}concat=n={len(clips)}:v=1:a=0,scale=1920:1080,fps=30[v]"
        run(["ffmpeg", "-y", "-i", str(PRES / seg["video"]), *audio, "-filter_complex", fc,
             "-map", "[v]", "-map", "1:a", *common, str(mp4)])
    else:
        run(["ffmpeg", "-y", "-loop", "1", "-i", str(PRES / seg["visual"]), *audio,
             "-vf", "scale=1920:1080", "-map", "0:v", "-map", "1:a", *common, str(mp4)])
    # 字幕：依字數比例分配這段旁白的時間
    cs = chunks(seg["text"])
    total = sum(len(c) for c in cs)
    t = t0
    for c in cs:
        dt = a * len(c) / total
        srt.append((t, t + dt - 0.05, c))  # 留一點間隔，避免前後兩條同時出現
        t += dt
    t0 += duration(mp4)
    parts.append(mp4)
    print(f"段 {i}: 旁白 {a:.1f}s")

(WORK / "list.txt").write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
(WORK / "subs.srt").write_text("".join(f"{k}\n{ts(a)} --> {ts(b)}\n{c}\n\n" for k, (a, b, c) in enumerate(srt, 1)),
                               encoding="utf-8")
run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "joined.mp4"], cwd=WORK)
# 畫面縮小靠上，底部 120px 白色字幕帶
style = "FontName=Microsoft JhengHei,FontSize=12,PrimaryColour=&H00303030,BorderStyle=1,Outline=0,Shadow=0,MarginV=9"
run(["ffmpeg", "-y", "-i", "joined.mp4", "-vf", f"scale=1600:900,pad=1920:1080:160:60:white,subtitles=subs.srt:force_style='{style}'",
     "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "copy", str(PRES / OUTNAME)], cwd=WORK)
print(f"完成：{PRES / OUTNAME}，長度 {duration(PRES / OUTNAME):.1f} 秒")
