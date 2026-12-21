from datetime import datetime
from hmac import digest
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from nacl.exceptions import BadSignatureError
from nacl.signing import VerifyKey
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.api.auth import Db
from app.api.chat import ChatUser, ChatWriter
from app.core.security import COOKIE_NAME
from app.db.base import utc_now
from app.models.device import EncryptionDevice


def require_enrollment(request: Request):
    if not request.app.state.settings.e2ee_device_enrollment:
        raise HTTPException(404, 'Device enrollment unavailable')


router = APIRouter(prefix='/auth/encryption-devices', tags=['encryption devices'],
                   dependencies=[Depends(require_enrollment)])
PROOF_HEX = Annotated[str, Field(min_length=128, max_length=128, pattern='^[a-f0-9]{128}$')]


class DeviceEnrollment(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: UUID
    signing_key: Annotated[str, Field(min_length=64, max_length=64, pattern='^[a-f0-9]{64}$')]
    proof: PROOF_HEX


class DeviceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    signing_key: str
    created_at: datetime
    revoked_at: datetime | None


def enrollment_scope(request: Request) -> str:
    token = request.cookies[COOKIE_NAME]
    return digest(token.encode('ascii'), b'securechat:device-enrollment-session:v1', 'sha256').hex()


def verify_device_signature(public_key: str, payload: str, signature: str) -> None:
    try:
        VerifyKey(bytes.fromhex(public_key)).verify(payload.encode('ascii'), bytes.fromhex(signature))
    except BadSignatureError:
        raise HTTPException(422, 'Device signature could not be verified') from None


@router.get('', response_model=list[DeviceResponse])
def list_devices(response: Response, db: Db, actor: ChatUser):
    response.headers['Cache-Control'] = 'no-store'
    return list(db.scalars(select(EncryptionDevice).where(EncryptionDevice.user_id == actor.id)
                           .order_by(EncryptionDevice.created_at, EncryptionDevice.id)))


@router.get('/scope')
def get_enrollment_scope(request: Request, response: Response, actor: ChatUser):
    response.headers['Cache-Control'] = 'no-store'
    return {'scope': enrollment_scope(request)}


@router.post('', response_model=DeviceResponse)
def enroll(request: Request, db: Db, actor: ChatWriter, fields: DeviceEnrollment):
    payload = f'securechat:device-enrollment:v1\n{actor.id}\n{fields.id}\n{fields.signing_key}\n{enrollment_scope(request)}'
    verify_device_signature(fields.signing_key, payload, fields.proof)
    device = db.get(EncryptionDevice, fields.id)
    if device is not None:
        if device.user_id != actor.id or device.signing_key != fields.signing_key or device.revoked_at is not None:
            raise HTTPException(409, 'Device registration unavailable')
        return DeviceResponse.model_validate(device)
    if db.scalar(select(EncryptionDevice.id).where(EncryptionDevice.signing_key == fields.signing_key)) is not None:
        raise HTTPException(409, 'Device registration unavailable')
    device = EncryptionDevice(id=fields.id, user_id=actor.id, signing_key=fields.signing_key)
    db.add(device)
    db.flush()
    result = DeviceResponse.model_validate(device)
    db.commit()
    return result


@router.post('/{device_id}/revoke', status_code=204)
def revoke(device_id: UUID, db: Db, actor: ChatWriter):
    device = db.get(EncryptionDevice, device_id)
    if device is None or device.user_id != actor.id:
        raise HTTPException(404, 'Device not found')
    if device.revoked_at is None:
        device.revoked_at = utc_now()
        db.commit()
