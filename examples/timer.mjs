// A kitchen timer with a cat. Needs Node 20 or later, and no packages.
//
//     node timer.mjs 5 tea

const HOST = 'http://127.0.0.1:47800/v1'
const post = (path, content, connection) =>
  fetch(`${HOST}/${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(connection && { Authorization: `Bearer ${connection}` }) },
    body: JSON.stringify(content),
  })

/** Every line of an answer that goes on for as long as we are connected. */
async function* events(answer) {
  let held = ''
  for await (const piece of answer.body.pipeThrough(new TextDecoderStream())) {
    const lines = (held + piece).split('\n')
    held = lines.pop()
    for (const line of lines) if (line.trim()) yield JSON.parse(line)
  }
}

const [minutes = '1', what = 'tea'] = process.argv.slice(2)
const answer = await post('connect', { protocol: 1, client: 'kitchen timer' })
if (!answer.ok) throw new Error((await answer.json()).error)

let connection
for await (const event of events(answer)) {
  if (event.ev === 'welcome') {
    connection = event.connection
    await post('messages', [{ cmd: 'open', session: what, avatar: 'tabby' }, { cmd: 'state', doing: 'working' }], connection)
    setTimeout(
      () => post('messages', { cmd: 'say', id: 1, text: `Your ${what} is ready!`, mood: 'happy' }, connection),
      Number(minutes) * 60_000,
    )
  }
  if (event.ev === 'opened') console.log(`${event.character?.name ?? 'A voice'} will tell you in ${minutes} minutes.`)
  if (event.ev === 'done' && event.id === 1) break
}
await post('messages', { cmd: 'close' }, connection)
process.exit()
