from hashlib import sha256
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.api.auth import Db, check_origin
from app.api.chat import ChatUser, ChatWriter
from app.api.devices import PROOF_HEX, enrollment_scope, verify_device_signature
from app.models.device import EncryptedEvent, EncryptionDevice
from app.services.chat import in_membership_period, require_member


def require_relay(request: Request):
    if not request.app.state.settings.e2ee_ciphertext_relay:
        raise HTTPException(404, 'Ciphertext relay unavailable')


router = APIRouter(prefix='/conversations/{conversation_id}/encrypted-events', tags=['ciphertext relay'],
                   dependencies=[Depends(require_relay)])


class DeviceRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    device_id: UUID
    proof: PROOF_HEX


class WriteEvent(DeviceRequest):
    client_id: UUID
    ciphertext: Annotated[str, Field(min_length=2, max_length=60_000, pattern='^[a-f0-9]+$')]


class ReadEvents(DeviceRequest):
    after: Annotated[int, Field(ge=0, le=2**53 - 1)] = 0


def application_frame(conversation_id: UUID, packet: bytes) -> bool:
    # RFC 9420 MLS 1.0 PrivateMessage, with this application's 36-byte group id.
    # The only frame accepted here is application data with empty public AAD.
    prefix = b'\x00\x01\x00\x02\x24' + str(conversation_id).encode('ascii')
    position = len(prefix) + 8  # The epoch is meaningful only to the MLS clients.
    if not packet.startswith(prefix) or packet[position:position + 2] != b'\x01\x00':
        return False
    position += 2
    for _ in range(2):  # EncryptedSenderData and ciphertext, both TLS <V> vectors.
        if position >= len(packet):
            return False
        length_bytes = 1 << (packet[position] >> 6)
        length_end = position + length_bytes
        if length_bytes > 4 or length_end > len(packet):
            return False
        size = int.from_bytes(packet[position:length_end], 'big') & ((1 << (length_bytes * 8 - 2)) - 1)
        minimum = {1: 16, 2: 64, 4: 16384}[length_bytes]
        if size < minimum or length_end + size > len(packet):
            return False
        position = length_end + size
    return position == len(packet)


def verified_device(db, actor_id, fields: DeviceRequest, data: str):
    device = db.get(EncryptionDevice, fields.device_id)
    if device is None or device.user_id != actor_id or device.revoked_at is not None:
        raise HTTPException(404, 'Device not found')
    verify_device_signature(device.signing_key, data, fields.proof)
    return device


def event_payload(event: EncryptedEvent) -> dict:
    return {'sequence': event.sequence, 'device_id': event.device_id, 'client_id': event.client_id,
            'ciphertext': event.ciphertext.hex()}


@router.post('', status_code=201)
def append_event(request: Request, db: Db, actor: ChatWriter, conversation_id: UUID, fields: WriteEvent):
    require_member(db, conversation_id, actor.id)
    try:
        packet = bytes.fromhex(fields.ciphertext)
    except ValueError:
        raise HTTPException(422, 'Invalid MLS application frame') from None
    if not application_frame(conversation_id, packet):
        raise HTTPException(422, 'Invalid MLS application frame')
    checksum = sha256(packet).hexdigest()
    payload = (f'securechat:relay-write:v1\n{actor.id}\n{conversation_id}\n{fields.device_id}\n'
               f'{fields.client_id}\n{checksum}\n{enrollment_scope(request)}')
    verified_device(db, actor.id, fields, payload)
    existing = db.scalar(select(EncryptedEvent).where(
        EncryptedEvent.conversation_id == conversation_id, EncryptedEvent.device_id == fields.device_id,
        EncryptedEvent.client_id == fields.client_id,
    ))
    if existing is not None:
        if existing.ciphertext != packet:
            raise HTTPException(409, 'Message identifier already used')
        return event_payload(existing)
    if db.scalar(select(EncryptedEvent.sequence).where(
        EncryptedEvent.conversation_id == conversation_id, EncryptedEvent.ciphertext_sha256 == checksum,
    )) is not None:
        raise HTTPException(409, 'Ciphertext already submitted')
    event = EncryptedEvent(conversation_id=conversation_id, device_id=fields.device_id, client_id=fields.client_id,
                           ciphertext=packet, ciphertext_sha256=checksum)
    db.add(event)
    db.flush()
    result = event_payload(event)
    db.commit()
    return result


@router.post('/read', dependencies=[Depends(check_origin)])
def read_events(request: Request, response: Response, db: Db, actor: ChatUser, conversation_id: UUID, fields: ReadEvents):
    require_member(db, conversation_id, actor.id)
    payload = (f'securechat:relay-read:v1\n{actor.id}\n{conversation_id}\n{fields.device_id}\n'
               f'{fields.after}\n{enrollment_scope(request)}')
    device = verified_device(db, actor.id, fields, payload)
    rows = db.scalars(select(EncryptedEvent).where(
        EncryptedEvent.conversation_id == conversation_id, EncryptedEvent.sequence > fields.after,
        EncryptedEvent.created_at >= device.created_at,
        in_membership_period(conversation_id, actor.id, EncryptedEvent.created_at),
    ).order_by(EncryptedEvent.sequence).limit(20))
    response.headers['Cache-Control'] = 'no-store'
    return [event_payload(row) for row in rows]
