"""Draw the original 'Low Tide' pattern at cell resolution. Run from the repo root."""

from pathlib import Path

from PIL import Image, ImageDraw

NIGHT = "#142F46"
SEA = "#186374"
PINE = "#287979"
FOAM = "#7BC0B4"
IVORY = "#FFF1CA"
SUN = "#FFC85E"
PEACH = "#FFA26B"
CLAY = "#DC5942"
BRICK = "#9D3E37"
MIST = "#CF7272"
RIDGE = "#765476"
HILL = "#394565"


def draw() -> Image.Image:
    im = Image.new("RGBA", (54, 72), MIST)
    d = ImageDraw.Draw(im)
    box = d.rectangle
    line = d.line
    poly = d.polygon
    # Late-summer sky, sun and illuminated wisps.
    box((0, 0, 53, 10), RIDGE)
    box((0, 9, 53, 13), MIST)
    box((0, 13, 53, 27), PEACH)
    box((0, 26, 53, 41), SUN)
    for y, x1, x2, fill in (
        (8, 12, 23, MIST),
        (9, 31, 43, RIDGE),
        (12, 7, 17, PEACH),
        (14, 5, 11, MIST),
        (14, 26, 36, MIST),
        (13, 20, 26, MIST),
        (17, 16, 23, IVORY),
        (16, 19, 21, IVORY),
        (17, 25, 25, IVORY),
        (24, 0, 6, SUN),
        (25, 4, 19, SUN),
        (26, 37, 46, PEACH),
    ):
        line((x1, y, x2, y), fill)
    d.ellipse((28, 17, 45, 34), IVORY)
    for x, y in ((23, 5), (43, 9)):
        line((x - 1, y, x + 1, y), IVORY)
        line((x, y - 1, x, y + 1), IVORY)
    d.point((27, 10), IVORY)
    d.point((36, 4), IVORY)
    for x, y in ((28, 21), (34, 16), (39, 20)):
        line([(x - 2, y - 1), (x, y), (x + 2, y - 1)], NIGHT)
    # Coastal layers and the channel.
    poly(
        [
            (0, 27),
            (16, 33),
            (24, 31),
            (28, 33),
            (36, 30),
            (41, 31),
            (51, 24),
            (54, 26),
            (54, 43),
            (0, 43),
        ],
        MIST,
    )
    poly(
        [(0, 26), (12, 31), (28, 35), (36, 34), (45, 32), (49, 29), (54, 28), (54, 44), (0, 44)],
        RIDGE,
    )
    poly([(34, 39), (43, 36), (47, 36), (54, 32), (54, 42)], HILL)
    box((0, 39, 53, 71), SEA)
    box((0, 39, 53, 41), FOAM)
    poly([(34, 39), (39, 39), (49, 58), (26, 58)], PINE)
    for y, x1, x2, fill in (
        (39, 30, 43, IVORY),
        (40, 33, 39, SUN),
        (41, 35, 41, IVORY),
        (42, 28, 38, SUN),
        (43, 33, 43, PEACH),
        (44, 34, 37, IVORY),
        (45, 30, 41, SUN),
        (46, 34, 38, PEACH),
        (47, 39, 43, FOAM),
        (48, 31, 37, SUN),
        (49, 34, 40, FOAM),
        (51, 31, 36, PEACH),
        (53, 37, 39, SUN),
        (42, 46, 53, PINE),
        (45, 46, 48, FOAM),
        (49, 26, 28, FOAM),
        (52, 19, 23, FOAM),
        (53, 26, 29, PINE),
        (56, 15, 24, PINE),
        (57, 14, 20, FOAM),
        (58, 21, 29, PINE),
        (60, 22, 25, FOAM),
        (61, 28, 33, PINE),
        (55, 33, 37, FOAM),
    ):
        line((x1, y, x2, y), fill)
    # Lighthouse and keeper's cottage.
    poly([(13, 18), (19, 18), (22, 39), (10, 39)], NIGHT)
    poly([(14, 19), (18, 19), (21, 38), (11, 38)], IVORY)
    for top, bottom in ((22, 25), (31, 34)):
        for y in range(top, bottom + 1):
            half = 2 + round((y - 19) * 3 / 19)
            line((16 - half, y, 16 + half, y), CLAY)
    poly([(14, 19), (15, 19), (13, 38), (11, 38)], PEACH)
    for y in (23, 28, 32):
        box((17, y, 17, y + 1), NIGHT)
    box((12, 17, 20, 18), NIGHT)
    box((13, 12, 19, 16), NIGHT)
    box((14, 13, 18, 16), IVORY)
    box((15, 13, 17, 16), SUN)
    line((16, 13, 16, 16), IVORY)
    poly([(11, 12), (16, 8), (21, 12)], NIGHT)
    poly([(13, 11), (16, 9), (19, 11)], CLAY)
    line((16, 7, 16, 9), NIGHT)
    box((20, 34, 28, 39), IVORY)
    box((20, 34, 23, 39), PEACH)
    poly([(19, 34), (23, 30), (27, 30), (30, 34)], BRICK)
    poly([(21, 33), (23, 31), (27, 31), (29, 33)], CLAY)
    box((25, 36, 26, 39), NIGHT)
    line((22, 36, 22, 37), NIGHT)
    # Rocks, pines, and a path that catches the last sunlight.
    poly(
        [
            (0, 28),
            (10, 39),
            (27, 39),
            (32, 44),
            (28, 44),
            (25, 47),
            (17, 47),
            (13, 51),
            (7, 54),
            (0, 54),
        ],
        NIGHT,
    )
    poly([(0, 34), (12, 38), (23, 39), (28, 42), (24, 43), (14, 42), (8, 44), (0, 45)], PINE)
    poly([(13, 39), (21, 39), (24, 41), (19, 41), (17, 42), (9, 43)], SUN)
    poly([(0, 49), (11, 46), (16, 47), (7, 51), (0, 52)], HILL)
    poly(
        [(0, 58), (6, 53), (10, 56), (13, 55), (25, 66), (44, 64), (54, 58), (54, 72), (0, 72)],
        HILL,
    )
    poly([(0, 59), (15, 62), (25, 68), (39, 58), (49, 58), (54, 51), (54, 72), (0, 72)], NIGHT)

    def pine(x, y, height, fill):
        line((x, y, x, y + height), fill)
        for i in range(3):
            span = max(1, height // 9 + i)
            top = y + i * height // 5
            poly([(x, top), (x - span, top + height // 3), (x + span, top + height // 3)], fill)

    for x, y, h, color in (
        (2, 23, 19, NIGHT),
        (7, 27, 14, NIGHT),
        (5, 33, 12, SEA),
        (50, 41, 19, HILL),
        (42, 48, 13, HILL),
        (46, 42, 23, NIGHT),
        (53, 36, 27, NIGHT),
        (37, 52, 16, NIGHT),
        (12, 51, 17, NIGHT),
        (4, 45, 22, NIGHT),
        (50, 50, 21, PINE),
        (45, 57, 14, SEA),
        (7, 57, 15, PINE),
        (17, 62, 12, SEA),
    ):
        pine(x, y, h, color)
    # Round the top into an arched window; leave corners fully transparent.
    mask = Image.new("L", im.size)
    md = ImageDraw.Draw(mask)
    md.ellipse((0, 0, 53, 53), 255)
    md.rectangle((0, 26, 53, 71), 255)
    im.putalpha(mask)
    return im


if __name__ == "__main__":
    target = Path(__file__).with_name("low-tide.png")
    draw().resize((540, 720), Image.Resampling.NEAREST).save(target, optimize=True)
    print(target)
