import io
from collections.abc import Callable

import pytest
from PIL import Image

from app.managers.image_processor import ImageProcessor


def _make_image_bytes(
    mode: str = "RGB",
    size: tuple[int, int] = (300, 200),
    img_format: str = "PNG",
) -> bytes:
    buf = io.BytesIO()
    Image.new(mode, size).save(buf, format=img_format)
    return buf.getvalue()


def test_base_preserves_original_dimensions_and_format() -> None:
    raw = _make_image_bytes(size=(300, 200), img_format="PNG")

    result = ImageProcessor.base(raw)

    with Image.open(io.BytesIO(result)) as out:
        assert out.size == (300, 200)
        assert out.format == "PNG"


@pytest.mark.parametrize(
    ("transform", "expected_size"),
    [
        (ImageProcessor.vertical, (1080, 1920)),
        (ImageProcessor.landscape, (1920, 1080)),
        (ImageProcessor.square, (1080, 1080)),
        (ImageProcessor.portrait, (1080, 1350)),
    ],
)
def test_image_variants_match_target_dimensions(
    transform: Callable[[bytes], bytes],
    expected_size: tuple[int, int],
) -> None:
    raw = _make_image_bytes(size=(500, 500), img_format="PNG")

    result = transform(raw)

    with Image.open(io.BytesIO(result)) as out:
        assert out.size == expected_size


def test_cmyk_jpeg_converts_to_rgb() -> None:
    # Photoshop/print JPEGs are often CMYK; processor must normalize them to RGB
    raw = _make_image_bytes(mode="CMYK", size=(300, 300), img_format="JPEG")

    result = ImageProcessor.square(raw)

    with Image.open(io.BytesIO(result)) as out:
        assert out.format == "JPEG"
        assert out.mode == "RGB"
        assert out.size == (1080, 1080)