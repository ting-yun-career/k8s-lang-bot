import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type SubmitEvent } from 'react'
import { errorText, getHistory, sendChat, type Message } from './api'
import { site } from './site'
import { threadId } from './thread'

export default function ChatWidget() {
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState('')
  const [thread] = useState(threadId)
  const logRef = useRef<HTMLDivElement>(null)
  const queryClient = useQueryClient()
  const historyKey = ['history', thread]

  // Loaded once, then updated here as messages are sent.
  const history = useQuery({
    queryKey: historyKey,
    queryFn: () => getHistory(thread),
    staleTime: Infinity,
  })
  const messages = history.data ?? []
  const append = (message: Message) =>
    queryClient.setQueryData<Message[]>(historyKey, (old = []) => [...old, message])

  const chat = useMutation({
    mutationFn: sendChat,
    // Fail with an error when offline instead of pausing.
    networkMode: 'always',
    onSuccess: ({ reply }) => append({ role: 'assistant', content: reply }),
  })

  // Wait for the old messages, so they do not overwrite a new one.
  const blocked = chat.isPending || history.isPending

  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight })
  }, [open, history.data, chat.status])

  function submit(event: SubmitEvent) {
    event.preventDefault()
    const content = draft.trim()
    if (!content || blocked) return
    append({ role: 'user', content })
    setDraft('')
    chat.mutate({ message: content, message_id: crypto.randomUUID(), thread_id: thread })
  }

  return (
    <div className="chat" onKeyDown={(e) => e.key === 'Escape' && setOpen(false)}>
      {open && (
        <section className="chat-panel" aria-label="Chat">
          <header className="chat-header">
            <strong>{site.assistant}</strong>
            <button type="button" aria-label="Close chat" onClick={() => setOpen(false)}>
              ×
            </button>
          </header>

          <div className="chat-log" ref={logRef} role="log">
            <p className="bubble assistant">{site.greeting}</p>
            {messages.map((message, index) => (
              <p key={index} className={`bubble ${message.role}`}>
                {message.content}
              </p>
            ))}
            {chat.isPending && (
              <p className="bubble assistant typing" role="status" aria-label={`${site.assistant} is typing`}>
                <span />
                <span />
                <span />
              </p>
            )}
            {chat.isError && (
              <div className="chat-error" role="alert">
                {errorText(chat.error)}
                <button type="button" onClick={() => chat.mutate(chat.variables)}>
                  Retry
                </button>
              </div>
            )}
          </div>

          <form className="chat-form" onSubmit={submit}>
            <input
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder="Type your message"
              aria-label="Your message"
              autoFocus
            />
            <button type="submit" className="button" disabled={blocked || !draft.trim()}>
              Send
            </button>
          </form>
        </section>
      )}

      <button type="button" className="button chat-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? 'Close chat' : site.chatButton}
      </button>
    </div>
  )
}
