"""Bounded image tiling for InternVL-style models; no GPU dependencies."""
import base64
from io import BytesIO
import math

from PIL import Image, ImageOps


def decode_image(uri, max_bytes=16 * 1024 * 1024, max_pixels=25_000_000):
    if not isinstance(uri, str) or not uri.startswith(("data:image/png;base64,", "data:image/jpeg;base64,", "data:image/webp;base64,")):
        raise ValueError("Only base64 PNG/JPEG/WEBP images are accepted; remote URLs are disabled.")
    encoded = uri.split(",", 1)[1]
    if len(encoded) > (max_bytes * 4 // 3 + 8):
        raise ValueError("Image payload exceeds byte limit.")
    data = base64.b64decode(encoded, validate=True)
    if len(data) > max_bytes:
        raise ValueError("Image payload exceeds byte limit.")
    with Image.open(BytesIO(data)) as image:
        if image.width * image.height > max_pixels:
            raise ValueError("Image exceeds pixel limit.")
        image = ImageOps.exif_transpose(image).convert("RGBA")
        canvas = Image.new("RGB", image.size, "white")
        canvas.paste(image, mask=image.getchannel("A"))
        return canvas


def image_tiles(image, max_patches=2, size=448):
    if not 1 <= max_patches <= 4:
        raise ValueError("CPU max_patches must be between 1 and 4.")
    width, height = image.size
    grids = [(cols, rows) for cols in range(1, max_patches + 1) for rows in range(1, max_patches + 1) if cols * rows <= max_patches]
    def cost(grid):
        cols, rows = grid
        area = cols * rows * size * size
        # Preserve aspect ratio first; use more tiles only when source has detail.
        return (round(abs(math.log((cols / rows) / (width / height))), 8),
                -cols * rows if width * height >= area else cols * rows)
    cols, rows = min(grids, key=cost)
    resized = image.resize((cols * size, rows * size), Image.Resampling.BICUBIC)
    tiles = [resized.crop((col * size, row * size, (col + 1) * size, (row + 1) * size))
             for row in range(rows) for col in range(cols)]
    if len(tiles) > 1:
        tiles.append(image.resize((size, size), Image.Resampling.BICUBIC))
    return tiles


def pixel_values(image, max_patches=2):
    import numpy as np
    import torch
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)[:, None, None]
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)[:, None, None]
    tiles = []
    for tile in image_tiles(image, max_patches):
        array = np.asarray(tile, dtype=np.float32).transpose(2, 0, 1) / 255.0
        tiles.append(torch.from_numpy((array - mean) / std))
    return torch.stack(tiles).to(dtype=torch.float32, device="cpu")
