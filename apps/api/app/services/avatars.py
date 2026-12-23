import base64
from io import BytesIO
from uuid import UUID

from fastapi import HTTPException, Response
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.encryption import open_message
from app.services.scanner import RejectedAttachment, ScannerUnavailable

PERSON_AVATAR = UUID(int=1)
DEPARTMENT_AVATAR = UUID(int=2)


def prepare_avatar(data: bytes, scanner=None) -> str:
    if scanner is not None:
        try:
            scanner.scan(BytesIO(data))
        except RejectedAttachment:
            raise HTTPException(415, 'Avatar rejected by scanning') from None
        except ScannerUnavailable:
            raise HTTPException(503, 'Avatar scanner unavailable') from None
    try:
        with Image.open(BytesIO(data), formats=('PNG', 'JPEG', 'WEBP')) as image:
            if image.width * image.height > 16_000_000 or getattr(image, 'is_animated', False):
                raise ValueError
            image = ImageOps.exif_transpose(image)
            image.thumbnail((384, 384))
            clean = Image.new('RGB', image.size, (255, 255, 255))
            pixels = image.convert('RGBA')
            clean.paste(pixels, mask=pixels.getchannel('A'))
            output = BytesIO()
            clean.save(output, format='JPEG', quality=88, optimize=True)
            return base64.b64encode(output.getvalue()).decode('ascii')
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        raise HTTPException(415, 'Invalid avatar image') from None


def protected_avatar(db, entity_id, context, ciphertext):
    if not ciphertext:
        raise HTTPException(404, 'Avatar not found')
    image = open_message(db.info['data_keys'], entity_id, context, ciphertext)
    return Response(base64.b64decode(image), media_type='image/jpeg', headers={
        'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff',
    })
