from app.render.camera import camera_at, matrix
from app.schemas import CameraKey, EditPlan, Graphic, Word
from app.services.planner import sanitize
from app.services.youtube import is_channel, normalise_channel


def test_channel_detection():
    assert is_channel("@nischa") and is_channel("https://www.youtube.com/@nischa")
    assert not is_channel("https://youtu.be/HNVg81nA2J8") and not is_channel("https://www.youtube.com/watch?v=abc")
    assert normalise_channel("nischa") == "https://www.youtube.com/@nischa/videos"


def test_camera_eases_and_cuts():
    keys = [CameraKey(t=0, z=1.0), CameraKey(t=2, z=1.2), CameraKey(t=2.01, z=1.3, mode="shift_right")]
    assert camera_at(keys, 1.0)[1] == 1.1 or abs(camera_at(keys, 1.0)[1] - 1.1) < 1e-6
    assert camera_at(keys, 3)[0] == "shift_right"
    m = matrix("center", 1.0, (960, 420))
    assert m[0][0] == 1 and m[0][2] == 0


def test_sanitize_clamps_and_snaps():
    words = [Word(w="a", s=1.0, e=1.2), Word(w="b", s=5.0, e=5.3)]
    plan = EditPlan(duration=10, words=words, graphics=[
        Graphic(id="x", template="kinetic_card", start=0.8, end=1.5, params={}),
        Graphic(id="x", template="text_over", start=4.9, end=30, params={})])
    out = sanitize(plan)
    assert out.graphics[0].start == 1.0 and out.graphics[0].hide_captions
    assert out.graphics[0].end >= 4.0 and out.graphics[1].end == 10
    assert out.graphics[1].id != out.graphics[0].id and out.camera
