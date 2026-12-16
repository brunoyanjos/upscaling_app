from pathlib import Path

from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCE = PROJECT_ROOT / "assets" / "app_icon.png"
DESTINATION = PROJECT_ROOT / "assets" / "app_icon.ico"
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def main() -> None:
    with Image.open(SOURCE) as source:
        icon = source.convert("RGBA")
        icon.save(DESTINATION, format="ICO", sizes=SIZES)


if __name__ == "__main__":
    main()
