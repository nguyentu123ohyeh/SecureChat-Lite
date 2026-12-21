import initialize, { Group, Identity, KeyPackage, Provider, RatchetTree } from './openmls_wasm.js'

let provider
let identity
let group
const encoder = new TextEncoder()
const decoder = new TextDecoder('utf-8', { fatal: true })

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
    return decoder.decode(group.process_message(provider, packet))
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
