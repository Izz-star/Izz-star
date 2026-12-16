
import os
import json
import math
import urllib.request
from datetime import datetime, timedelta, timezone
from calendar import month_abbr

from PIL import Image, ImageDraw, ImageFont


# ==================================================
# CONFIGURATION
# ==================================================

USERNAME = os.environ["GITHUB_USERNAME"]
TOKEN = os.environ["GITHUB_TOKEN"]

OUTPUT = "assets/activity-parkour.gif"

WIDTH = 1040
HEIGHT = 290

START_X = 55
START_Y = 105

CELL_W = 11
CELL_H = 9

GAP_X = 18
GAP_Y = 23

DEPTH = 5

FRAME_DURATION = 100
FRAMES_PER_JUMP = 5

BG = "#080D14"
WHITE = "#F0F7FF"
MUTED = "#8195A8"
CYAN = "#62D9FF"


# ==================================================
# FONT
# ==================================================

def get_font(size):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
    ]

    for path in paths:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)

    return ImageFont.load_default()


FONT_TITLE = get_font(23)
FONT_SMALL = get_font(11)
FONT_MONTH = get_font(10)


# ==================================================
# GITHUB GRAPHQL
# ==================================================

def fetch_calendar():
    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=364)

    query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                color
                weekday
              }
            }
          }
        }
      }
    }
    """

    variables = {
        "login": USERNAME,
        "from": f"{start}T00:00:00Z",
        "to": f"{today}T23:59:59Z"
    }

    body = json.dumps({
        "query": query,
        "variables": variables
    }).encode("utf-8")

    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "Activity-Parkour"
        }
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))

    if result.get("errors"):
        raise RuntimeError(
            f"GitHub GraphQL error: {result['errors']}"
        )

    user = result.get("data", {}).get("user")

    if not user:
        raise RuntimeError(
            f"GitHub user '{USERNAME}' not found."
        )

    calendar = user["contributionsCollection"]["contributionCalendar"]

    days = []

    for week in calendar["weeks"]:
        for item in week["contributionDays"]:
            day_date = datetime.strptime(
                item["date"], "%Y-%m-%d"
            ).date()

            days.append({
                "date": day_date,
                "count": item["contributionCount"],
                "color": item["color"],
                "weekday": item["weekday"]
            })

    return start, today, days, calendar["totalContributions"]


# ==================================================
# COLOR UTILITIES
# ==================================================

def hex_rgb(value):
    value = value.lstrip("#")

    return tuple(
        int(value[i:i + 2], 16)
        for i in (0, 2, 4)
    )


def shade(color, factor):
    rgb = hex_rgb(color)

    return tuple(
        max(0, min(255, int(c * factor)))
        for c in rgb
    )


def platform_color(day):
    if day["count"] == 0:
        return "#172431"

    return day["color"]


# ==================================================
# DRAW 3D PLATFORM
# ==================================================

def draw_platform(draw, x, y, day):
    color = platform_color(day)

    top = hex_rgb(color)
    side = shade(color, 0.65)
    front = shade(color, 0.42)

    # Front face
    draw.polygon(
        [
            (x, y + CELL_H),
            (x + CELL_W, y + CELL_H),
            (x + CELL_W + DEPTH, y + CELL_H + DEPTH),
            (x + DEPTH, y + CELL_H + DEPTH)
        ],
        fill=front
    )

    # Right face
    draw.polygon(
        [
            (x + CELL_W, y),
            (x + CELL_W + DEPTH, y + DEPTH),
            (x + CELL_W + DEPTH, y + CELL_H + DEPTH),
            (x + CELL_W, y + CELL_H)
        ],
        fill=side
    )

    # Top face
    draw.rectangle(
        [
            x,
            y,
            x + CELL_W,
            y + CELL_H
        ],
        fill=top
    )

    # Active platform highlight
    if day["count"] > 0:
        draw.line(
            [
                (x + 1, y + 1),
                (x + CELL_W - 1, y + 1)
            ],
            fill="#D5FFE5",
            width=1
        )


# ==================================================
# STICKMAN
# ==================================================

def draw_stickman(draw, foot_x, foot_y, pose):
    color = WHITE

    # Character proportions
    head_radius = 4

    # Body movement
    lean = [0, 2, 3, 1, 0][pose]

    head_x = foot_x + lean
    head_y = foot_y - 29

    # Head
    draw.ellipse(
        [
            head_x - head_radius,
            head_y - head_radius,
            head_x + head_radius,
            head_y + head_radius
        ],
        outline=color,
        width=2
    )

    # Body
    shoulder_y = foot_y - 20
    hip_y = foot_y - 10

    draw.line(
        [
            (head_x, head_y + head_radius),
            (foot_x, hip_y)
        ],
        fill=color,
        width=2
    )

    # Arms
    arm_poses = [
        ((-7, -3), (7, -5)),
        ((-8, -7), (8, -11)),
        ((-7, -12), (7, -12)),
        ((-8, -9), (8, -5)),
        ((-7, -4), (7, -4))
    ]

    left_arm, right_arm = arm_poses[pose]

    draw.line(
        [
            (head_x, shoulder_y),
            (head_x + left_arm[0], shoulder_y + left_arm[1])
        ],
        fill=color,
        width=2
    )

    draw.line(
        [
            (head_x, shoulder_y),
            (head_x + right_arm[0], shoulder_y + right_arm[1])
        ],
        fill=color,
        width=2
    )

    # Legs
    leg_poses = [
        ((-5, -3), (5, -3)),
        ((-7, -6), (6, 0)),
        ((-6, -8), (7, -7)),
        ((-5, -1), (7, -6)),
        ((-4, 0), (4, 0))
    ]

    left_leg, right_leg = leg_poses[pose]

    draw.line(
        [
            (foot_x, hip_y),
            (foot_x + left_leg[0], foot_y + left_leg[1])
        ],
        fill=color,
        width=2
    )

    draw.line(
        [
            (foot_x, hip_y),
            (foot_x + right_leg[0], foot_y + right_leg[1])
        ],
        fill=color,
        width=2
    )


# ==================================================
# CALENDAR POSITIONS
# ==================================================

def get_positions(start, days):
    monday = start - timedelta(days=start.weekday())

    positions = {}

    for day in days:
        offset = (day["date"] - monday).days

        week = offset // 7
        weekday = day["weekday"]

        x = START_X + week * GAP_X
        y = START_Y + weekday * GAP_Y

        positions[day["date"]] = {
            "x": x,
            "y": y,
            "count": day["count"]
        }

    return positions


# ==================================================
# DRAW COMPLETE SCENE
# ==================================================

def draw_scene(start, today, days, total, character=None):
    image = Image.new(
        "RGB",
        (WIDTH, HEIGHT),
        BG
    )

    draw = ImageDraw.Draw(image)

    # Header
    draw.text(
        (45, 25),
        "ACTIVITY / PARKOUR",
        font=FONT_TITLE,
        fill=WHITE
    )

    draw.text(
        (47, 57),
        f"@{USERNAME}  |  CONTRIBUTION TIMELINE",
        font=FONT_SMALL,
        fill=MUTED
    )

    draw.text(
        (WIDTH - 245, 32),
        f"{total} CONTRIBUTIONS",
        font=FONT_TITLE,
        fill=CYAN
    )

    draw.line(
        [(45, 82), (WIDTH - 45, 82)],
        fill="#243644",
        width=1
    )

    # Month labels
    current_month = None
    monday = start - timedelta(days=start.weekday())

    for day in days:
        current = day["date"]

        if current.month != current_month and current.day <= 7:
            current_month = current.month

            week = (current - monday).days // 7
            x = START_X + week * GAP_X

            draw.text(
                (x, 89),
                month_abbr[current.month].upper(),
                font=FONT_MONTH,
                fill=MUTED
            )

    # Calendar platforms
    positions = get_positions(start, days)

    for day in days:
        pos = positions[day["date"]]

        draw_platform(
            draw,
            pos["x"],
            pos["y"],
            day
        )

    # Character shadow and character
    if character:
        cx, cy, pose = character

        draw.ellipse(
            [
                cx - 7,
                cy + 3,
                cx + 7,
                cy + 6
            ],
            fill="#253441"
        )

        draw_stickman(
            draw,
            cx,
            cy,
            pose
        )

    # Footer
    draw.text(
        (45, HEIGHT - 25),
        "GITHUB GRAPHQL DATA / AUTO-GENERATED",
        font=FONT_SMALL,
        fill=MUTED
    )

    draw.text(
        (WIDTH - 200, HEIGHT - 25),
        "PARKOUR SYSTEM / ON",
        font=FONT_SMALL,
        fill=CYAN
    )

    return image


# ==================================================
# ANIMATION
# ==================================================

def generate_frames(start, today, days, total):
    positions = get_positions(start, days)

    active_days = [
        day for day in days
        if day["count"] > 0
    ]

    active_points = []

    for day in active_days:
        pos = positions[day["date"]]

        active_points.append((
            pos["x"] + CELL_W // 2,
            pos["y"] + CELL_H + DEPTH
        ))

    frames = []

    # No contributions
    if not active_points:
        return [
            draw_scene(start, today, days, total)
        ]

    # Only one active day
    if len(active_points) == 1:
        x, y = active_points[0]

        for _ in range(6):
            frames.append(
                draw_scene(
                    start, today, days, total,
                    (x, y, 0)
                )
            )

        return frames

    # Jump from one active platform to the next
    for index in range(len(active_points) - 1):
        x1, y1 = active_points[index]
        x2, y2 = active_points[index + 1]

        for frame_index in range(FRAMES_PER_JUMP):
            t = frame_index / (FRAMES_PER_JUMP - 1)

            # Smooth movement
            eased = t * t * (3 - 2 * t)

            x = x1 + (x2 - x1) * eased
            y = y1 + (y2 - y1) * eased

            # Jump arc
            jump_height = 24 * math.sin(math.pi * t)

            # Character pose
            pose = min(
                4,
                round(t * 4)
            )

            frames.append(
                draw_scene(
                    start,
                    today,
                    days,
                    total,
                    (
                        round(x),
                        round(y - jump_height),
                        pose
                    )
                )
            )

    # Pause at the final active platform
    last_x, last_y = active_points[-1]

    for _ in range(5):
        frames.append(
            draw_scene(
                start, today, days, total,
                (last_x, last_y, 4)
            )
        )

    return frames


# ==================================================
# SAVE GIF
# ==================================================

def save_gif(frames):
    os.makedirs("assets", exist_ok=True)

    # Convert all frames to RGB for consistent GIF output
    frames = [
        frame.convert("RGB")
        for frame in frames
    ]

    frames[0].save(
        OUTPUT,
        format="GIF",
        save_all=True,
        append_images=frames[1:],
        duration=FRAME_DURATION,
        loop=0,
        optimize=True,
        disposal=2
    )

    print(f"GIF created: {OUTPUT}")
    print(f"Frames: {len(frames)}")


# ==================================================
# MAIN
# ==================================================

def main():
    print("Fetching GitHub contribution calendar...")

    start, today, days, total = fetch_calendar()

    active_count = sum(
        1 for day in days
        if day["count"] > 0
    )

    print(f"Account: {USERNAME}")
    print(f"Total contributions: {total}")
    print(f"Active days: {active_count}")

    frames = generate_frames(
        start,
        today,
        days,
        total
    )

    save_gif(frames)


if __name__ == "__main__":
    main()
