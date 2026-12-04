import type { AxiosError } from 'axios'

export const base = '/api/sigex'
export const statusLabel: Record<string, string> = {
  conferencia: 'Em conferência', marcacao: 'Aguardando marcação', espera: 'Em espera',
  confirmada: 'Aguardando registro no AGHU', agendada: 'Agendada', realizada: 'Realizada',
  ausencia: 'Não compareceu', cancelada: 'Cancelada', reagendada: 'Reagendada',
}
export const dates = new Intl.DateTimeFormat('pt-BR', {
  timeZone: 'America/Recife', dateStyle: 'short', timeStyle: 'short',
})
export const day = new Intl.DateTimeFormat('pt-BR', { timeZone: 'America/Recife', dateStyle: 'short' })
export const dateText = (value: string | null | undefined) => value ? dates.format(new Date(value)) : '—'

export function feedback(error: unknown) {
  return (error as AxiosError<{ detail?: string }>).response?.data?.detail
    || 'Não foi possível concluir a operação. Tente novamente.'
}

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}
export interface Item {
  id: number
  request_code: string
  patient_name: string | null
  prontuario: string | null
  exam_code: string
  exam_name: string
  unit: string | null
  professional_name: string | null
  sid: string | null
  status: string
  source: string
  days_elapsed: number
  requested_at: string
  issues: string[]
  priority: { score: number | null; version: number | null }
}
