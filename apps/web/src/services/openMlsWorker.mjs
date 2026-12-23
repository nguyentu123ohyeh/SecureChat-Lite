import initialize, { Group, Identity, KeyPackage, Provider, RatchetTree } from './openmls_wasm.js'

let provider
let identity
let group
const encoder = new TextEncoder()
const decoder = new TextDecoder('utf-8', { fatal: true })
const maxFileBytes = 25 * 1024 * 1024
const fileLabel = encoder.encode('securechat:mls-file:v1')
const fileEnvelopeTag = 0xff

function fileBytes(bytes, maximum) {
  if (!(bytes instanceof Uint8Array) || !bytes.byteLength || bytes.byteLength > maximum) {
    throw new Error('Invalid file length')
  }
  return bytes
}

function decodeBytes(value, length) {
  if (!Array.isArray(value) || value.length !== length
    || !value.every(byte => Number.isInteger(byte) && byte >= 0 && byte <= 255)) {
    throw new Error('Invalid file envelope')
  }
  return Uint8Array.from(value)
}

function verifyMember(member) {
  return KeyPackage.from_verified_device(member.keyPackage, member.name, member.signingKey)
}

function inviteMember(targetGroup, keyPackage) {
  const joined = targetGroup.propose_and_commit_add(provider, identity, keyPackage)
  targetGroup.merge_pending_commit(provider)
  return { proposal: joined.proposal, commit: joined.commit, welcome: joined.welcome,
    tree: targetGroup.export_ratchet_tree().to_bytes() }
}

const operations = {
  async open(name) {
    if (provider) throw new Error('MLS device is already open')
    await initialize()
    provider = new Provider()
    identity = new Identity(provider, name)
    return { name, signingKey: identity.signature_public_key(), keyPackage: identity.key_package(provider).to_bytes() }
  },
  create({ conversationId, member }) {
    if (group) throw new Error('MLS group is already open')
    const verified = verifyMember(member)
    const candidate = Group.create_new(provider, identity, conversationId)
    const invite = inviteMember(candidate, verified)
    group = candidate
    return invite
  },
  join({ welcome, tree }) {
    if (group) throw new Error('MLS group is already open')
    group = Group.join(provider, welcome, RatchetTree.from_bytes(tree))
  },
  invite(member) {
    return inviteMember(group, verifyMember(member))
  },
  remove(member) {
    const commit = group.begin_remove_device(provider, identity, member.name, member.signingKey)
    group.merge_pending_commit(provider)
    return commit
  },
  control(packet) {
    group.process_message(provider, packet)
    return group.is_active()
  },
  encrypt(message) {
    return group.create_message(provider, identity, encoder.encode(message))
  },
  decrypt(packet) {
    const plaintext = group.process_message(provider, packet)
    try { return decoder.decode(plaintext) } finally { plaintext.fill(0) }
  },
  async sealFile(bytes) {
    const file = fileBytes(bytes, maxFileBytes)
    const key = crypto.getRandomValues(new Uint8Array(32))
    const nonce = crypto.getRandomValues(new Uint8Array(12))
    try {
      const cipher = await crypto.subtle.importKey('raw', key, 'AES-GCM', false, ['encrypt'])
      const ciphertext = await crypto.subtle.encrypt({ name: 'AES-GCM', iv: nonce, additionalData: fileLabel }, cipher, file)
      const fields = encoder.encode(JSON.stringify({
        version: 1, key: Array.from(key), nonce: Array.from(nonce), bytes: file.byteLength,
      }))
      const envelope = new Uint8Array(fields.length + 1)
      envelope[0] = fileEnvelopeTag
      envelope.set(fields, 1)
      fields.fill(0)
      try {
        return { envelope: group.create_message(provider, identity, envelope), ciphertext: new Uint8Array(ciphertext) }
      } finally {
        envelope.fill(0)
      }
    } finally {
      key.fill(0)
    }
  },
  async openFile({ envelope, ciphertext }) {
    const file = fileBytes(ciphertext, maxFileBytes + 16)
    const plaintext = group.process_message(provider, envelope)
    let fields
    try {
      if (plaintext[0] !== fileEnvelopeTag) throw new Error('Invalid file envelope')
      fields = JSON.parse(decoder.decode(plaintext.subarray(1)))
    } finally { plaintext.fill(0) }
    if (fields?.version !== 1 || file.byteLength <= 16 || fields.bytes !== file.byteLength - 16) {
      throw new Error('Invalid file envelope')
    }
    const nonce = decodeBytes(fields.nonce, 12)
    const key = decodeBytes(fields.key, 32)
    fields.key.fill(0)
    try {
      const cipher = await crypto.subtle.importKey('raw', key, 'AES-GCM', false, ['decrypt'])
      return new Uint8Array(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: nonce, additionalData: fileLabel }, cipher, file))
    } finally {
      key.fill(0)
    }
  },
}

let work = Promise.resolve()
self.onmessage = ({ data }) => {
  work = work.then(async () => {
    try {
      if (!Object.hasOwn(operations, data.operation)) throw new Error('Unsupported MLS operation')
      const result = await operations[data.operation](data.payload)
      self.postMessage({ id: data.id, result })
    } catch {
      self.postMessage({ id: data.id, error: 'OpenMLS operation failed' })
    }
  })
}
