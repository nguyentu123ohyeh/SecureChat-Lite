import { readFileSync } from 'node:fs'

export function readFixture() {
  try {
    const input = readFileSync(0, 'utf8').replace(/^\uFEFF+/, '')
    const fixture = JSON.parse(input)
    if (!fixture || !Array.isArray(fixture.accounts) || typeof fixture.url !== 'string'
      || !fixture.accounts.every(account => typeof account?.username === 'string' && typeof account?.password === 'string')) {
      throw new Error()
    }
    return fixture
  } catch {
    // JavaScript's JSON parse exceptions can contain the original input, including credentials.
    console.error('Invalid browser test fixture input.')
    process.exit(1)
  }
}
