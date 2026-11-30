"""Build captions (ASS) and the ffmpeg command that assembles the C14 edit."""
import json, subprocess, sys

DUR = 58.233
words = json.load(open("/home/claude/c14/words_final.json"))
HIDE = [(19.85, 24.24), (36.55, 41.0)]  # full-screen text cards carry the words

# ---------- captions: text only, no box
def hidden(t):
    return any(a - 0.05 <= t < b for a, b in HIDE)

chunks, cur = [], []
for i, w in enumerate(words):
    if hidden(w["s"]):
        if cur: chunks.append(cur); cur = []
        continue
    if cur:
        gap = w["s"] - cur[-1]["e"]
        text = " ".join(x["w"] for x in cur + [w])
        if len(cur) >= 5 or len(text) > 28 or gap > 0.35 or cur[-1]["w"][-1] in ".,?!”":
            chunks.append(cur); cur = []
    cur.append(w)
if cur: chunks.append(cur)
# merge one-word orphans into the chunk before when it stays readable
merged = []
for c in chunks:
    if merged and len(c) == 1 and c[0]["s"] - merged[-1][-1]["e"] < 0.35 and \
       len(" ".join(x["w"] for x in merged[-1] + c)) <= 34:
        merged[-1] = merged[-1] + c
    else:
        merged.append(c)
chunks = merged

def ts(t):
    t = max(0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"

events = []
for i, c in enumerate(chunks):
    start = c[0]["s"]
    nxt = chunks[i + 1][0]["s"] if i + 1 < len(chunks) else DUR
    end = min(nxt, c[-1]["e"] + 0.6)
    for a, b in HIDE:  # never run into a hidden window
        if start < a < end: end = a
    end = max(end, start + 0.45)
    text = " ".join(x["w"] for x in c)
    events.append(f"Dialogue: 0,{ts(start)},{ts(end)},Cap,,0,0,0,,{text}")

ass = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Poppins,64,&H00FFFFFF,&H00FFFFFF,&H70000000,&H96000000,-1,0,0,0,100,100,0,0,1,3,2,2,80,80,72,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(events) + "\n"
open("/home/claude/c14/captions.ass", "w").write(ass)
print(len(events), "caption chunks")

parts = ["[0:v]format=yuv420p,setsar=1[base]"]
OVL = [("g1_chart", 4.88), ("g2_card_gap", 19.85), ("g3_pills", 32.15), ("g4_card_position", 36.55)]
inputs = ["-i", "/home/claude/c14/base_graded.mp4", "-i", "/home/claude/c14/audio_fixed.wav"]
prev = "base"
for k, (name, t0) in enumerate(OVL, start=2):
    inputs += ["-framerate", "30", "-i", f"/home/claude/c14/gfx/{name}/%05d.png"]
    parts.append(f"[{k}:v]format=rgba,setpts=PTS-STARTPTS+{t0}/TB[o{k}]")
    parts.append(f"[{prev}][o{k}]overlay=eof_action=pass:format=auto[v{k}]")
    prev = f"v{k}"
parts.append(f"[{prev}]ass=/home/claude/c14/captions.ass:fontsdir=/usr/share/fonts/truetype/google-fonts,format=yuv420p[out]")

cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *inputs,
       "-filter_complex", ";".join(parts), "-map", "[out]", "-map", "1:a",
       "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", "-b:a", "192k",
       "-movflags", "+faststart", "-t", str(DUR), sys.argv[1] if len(sys.argv) > 1 else "/home/claude/c14/C14_edit_v2.mp4"]
subprocess.run(cmd, check=True)
print("done")
