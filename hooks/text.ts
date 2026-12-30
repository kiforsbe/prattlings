/** Decides what is worth saying, and how it reads as plain speech. No engine calls here. */

/** With no summary to go by, a reply up to this long is read as it is. */
export const READ_WORDS = 60

export const countWords = (text: string) => text.split(/\s+/).filter(Boolean).length

const inlineCode = (code: string) => {
  if (/[\\/]/.test(code)) return 'that file'
  if (/^[\w.-]+$/.test(code)) return code.replaceAll('_', ' ')
  return 'that code'
}

/** Markdown to speakable text: code blocks, tables, links' addresses and paths are left out. */
export const clean = (markdown: string): string =>
  markdown
    .replace(/^ *(```|~~~)[\s\S]*?(^ *\1[^\n]*$|$(?![\s\S]))/gm, '')
    .replace(/^ *\|.*$/gm, '')
    .replace(/^ *([-*_] *){3,}$/gm, '')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, '')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/`([^`\n]+)`/g, (_, code: string) => inlineCode(code))
    .replace(/https?:\/\/\S+/g, 'a link')
    .replace(/\b[A-Za-z]:\\[^\s,;]+/g, 'that file')
    .replace(/<\/?[a-z][^>]*>/gi, '')
    .replace(/(\*\*|__|~~)(.+?)\1/g, '$2')
    .replace(/(^|[\s(])[*_]([^*_\n]+)[*_](?=[\s).,;:!?]|$)/gm, '$1$2')
    .replace(/\p{Extended_Pictographic}\uFE0F?/gu, '')
    .split('\n')
    .map(line => line.replace(/^\s*(#{1,6}\s+|>\s?|[-*+]\s+|\d+[.)]\s+)+/, '').trim())
    .filter(Boolean)
    .map(line => (/[.!?…:;,]["')\]]*$/.test(line) ? line : `${line}.`))
    .join('\n')

const ABBREVIATION = /(?:^|[\s(])(?:e\.g|i\.e|etc|vs|approx|Mr|Ms|Mrs|Dr|St|No)\.$/i

/** The first sentence and what follows; `isWhole` is false while the sentence may still grow. */
export const splitFirst = (text: string) => {
  const end = /[.!?…]["')\]]*(?=\s)|\n/g
  for (let hit = end.exec(text); hit; hit = end.exec(text)) {
    const at = hit.index + hit[0].length
    const first = text.slice(0, at).trim()
    if (ABBREVIATION.test(first)) continue
    return { first, rest: text.slice(at).trim(), isWhole: true }
  }
  return { first: text.trim(), rest: '', isWhole: false }
}

/** The reply's closing question, said even when there is no summary. */
export const closingQuestion = (text: string) => {
  const last = text.trim().split('\n').at(-1) ?? ''
  return /\?["')\]]*$/.test(last) ? (last.split(/(?<=[.!?])\s+/).at(-1) ?? '') : ''
}

/** What to say when Haiku could not be reached. */
export const withoutSummary = (reply: string) => {
  const text = clean(reply)
  if (countWords(text) <= READ_WORDS) return text
  return [splitFirst(text).first, closingQuestion(text)].filter(Boolean).join('\n')
}
