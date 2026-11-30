"""Smooth zoom-in/zoom-out camera moves + colour grade -> base_graded.mp4 (video only)."""
import subprocess, numpy as np, cv2
W, H, FPS = 1920, 1080, 30
N = 1747
# (mode, [(t, z), ...]); mode c = centred on Chris, s = shifted right for the chart
SEGS = [
 ("c", [(0,1.00),(1.55,1.04),(1.95,1.14),(2.45,1.14),(3.0,1.02),(4.88,1.05)]),
 ("s", [(4.88,1.30),(19.85,1.37)]),
 ("c", [(19.85,1.06),(24.25,1.06),(28.5,1.00),(28.9,1.14),(29.6,1.14),(30.2,1.03),(32.15,1.06),(35.35,1.02),(35.75,1.12),(36.55,1.13)]),
 ("c", [(36.55,1.06),(41.0,1.06),(42.35,1.02),(42.75,1.12),(45.6,1.15),(46.2,1.02),(51.3,1.07),(54.0,1.03),(54.45,1.12),(58.3,1.18)]),
]
def ease(u):
    u = min(max(u, 0), 1); return u*u*u*(u*(u*6-15)+10)
def cam(t):
    for mode, keys in SEGS:
        if keys[0][0] <= t < keys[-1][0] or (mode, keys) == SEGS[-1]:
            for (ta, za), (tb, zb) in zip(keys, keys[1:]):
                if t < tb or (ta, za) == keys[-2]:
                    return mode, za + (zb - za) * ease((t - ta) / (tb - ta))
def matrix(t):
    mode, z = cam(t)
    if mode == "s": x0, y0 = 0.0, 123.0
    else: x0, y0 = 960 - 960 / z, 420 - 420 / z
    return np.float32([[z, 0, -z * x0], [0, z, -z * y0]])

GRADE = ("curves=master='0/0.035 0.25/0.25 0.5/0.49 0.8/0.76 1/0.92',eq=saturation=1.06,"
         "colorbalance=rm=0.025:bm=-0.025:rh=0.015:bh=-0.02,format=yuv420p")
dec = subprocess.Popen(["ffmpeg","-v","error","-i","src.mp4","-f","rawvideo","-pix_fmt","bgr24","-"], stdout=subprocess.PIPE)
enc = subprocess.Popen(["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","bgr24","-s",f"{W}x{H}","-r",str(FPS),"-i","-",
                        "-vf",GRADE,"-c:v","libx264","-preset","veryfast","-crf","14","base_graded.mp4"], stdin=subprocess.PIPE)
for i in range(N):
    buf = dec.stdout.read(W*H*3)
    if len(buf) < W*H*3: break
    f = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    out = cv2.warpAffine(f, matrix(i / FPS), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    enc.stdin.write(out.tobytes())
enc.stdin.close(); enc.wait(); dec.wait(); print("frames", i + 1)
