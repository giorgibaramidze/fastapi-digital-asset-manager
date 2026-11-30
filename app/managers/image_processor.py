import io

from PIL import Image, ImageOps


class ImageProcessor:
    """Stateless Pillow image transformations using in-memory streams."""

    @staticmethod
    def _process(data: bytes, size: tuple[int, int] | None = None) -> bytes:
        """Open image bytes, optionally resize/crop, and save in the same format."""
        with Image.open(io.BytesIO(data)) as img:
            img_format = img.format or "PNG"
            output = ImageOps.exif_transpose(img)
            if size is not None:
                output = ImageOps.fit(output, size, method=Image.Resampling.LANCZOS)

            if img_format.upper() == "JPEG" and output.mode not in ("RGB", "L"):
                # JPEG does not support alpha/palette channels (RGBA, P)
                output = output.convert("RGB")

            buffer = io.BytesIO()
            output.save(buffer, format=img_format)
            return buffer.getvalue()

    @staticmethod
    def base(data: bytes) -> bytes:
        return ImageProcessor._process(data)

    @staticmethod
    def vertical(data: bytes) -> bytes:
        return ImageProcessor._process(data, size=(1080, 1920))

    @staticmethod
    def landscape(data: bytes) -> bytes:
        return ImageProcessor._process(data, size=(1920, 1080))

    @staticmethod
    def square(data: bytes) -> bytes:
        return ImageProcessor._process(data, size=(1080, 1080))

    @staticmethod
    def portrait(data: bytes) -> bytes:
        return ImageProcessor._process(data, size=(1080, 1350))
