from PIL import Image, ImageDraw

from conflict_lens import images as IM


def pic(path, shift=0, date=None):
    img = Image.new("RGB", (64, 64), "white")
    ImageDraw.Draw(img).rectangle([10 + shift, 10, 40 + shift, 50], fill="black")
    ex = img.getexif()
    if date:
        ex[306] = date
    img.save(path, exif=ex)


def test_same_picture_found_across_folders_and_archive(tmp_path):
    (tmp_path / "r").mkdir()
    (tmp_path / "old").mkdir()
    pic(tmp_path / "r" / "a.jpg", date="2026:09:01 10:00:00")
    pic(tmp_path / "r" / "b.jpg", shift=20)
    pic(tmp_path / "old" / "a_old.jpg", date="2019:05:02 08:00:00")
    res = IM.scan([tmp_path / "r"], [tmp_path / "old"])
    assert len(res["same_picture"]) == 1
    g = res["same_picture"][0]
    assert g["in_archive"] and g["earliest"].startswith("2019-05-02")
    md = IM.markdown(res)
    assert "possibly an old picture re-used" in md and "TinEye" in md and "none uploaded" in md
