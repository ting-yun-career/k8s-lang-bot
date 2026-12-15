import axios from 'axios'

export type Message = { role: 'user' | 'assistant'; content: string }
export type Outgoing = { message: string; message_id: string; thread_id: string }
export type ChatReply = { reply: string; thread_id: string; provider: string; model: string }

// Long timeout: the local LLM is slow.
const api = axios.create({ baseURL: '/api', timeout: 130_000 })

export async function sendChat(body: Outgoing) {
  const { data } = await api.post<ChatReply>('/chat', body)
  return data
}

export async function getHistory(threadId: string) {
  const { data } = await api.get<{ messages: Message[] }>(`/chat/${threadId}`)
  return data.messages
}

export function errorText(error: unknown) {
  if (axios.isAxiosError(error)) {
    if (error.code === 'ECONNABORTED') return 'That took too long. Please try again.'
    if (error.response?.status === 502) return 'The assistant is unavailable right now. Please try again.'
  }
  return 'Something went wrong. Please try again.'
}
