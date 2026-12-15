const KEY = 'thread_id'

// One conversation per browser tab. The server keeps its messages.
export function threadId() {
  let id = sessionStorage.getItem(KEY)
  if (!id) {
    id = crypto.randomUUID()
    sessionStorage.setItem(KEY, id)
  }
  return id
}
