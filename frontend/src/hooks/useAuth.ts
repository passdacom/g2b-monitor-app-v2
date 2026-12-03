import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import type { User, Settings, Group } from '../lib/types'
export function useAuth() {
  const cache = useQueryClient()
  const me = useQuery({
    queryKey: ['auth'],
    queryFn: ({ signal }) => api<{ user: User | null }>('/auth/me', 'GET', undefined, signal),
  })
  async function setSession(user: User | null) {
    await cache.cancelQueries()
    cache.removeQueries({ predicate: (q) => q.queryKey[0] !== 'auth' })
    cache.setQueryData(['auth'], { user })
  }
  return { me, user: me.data?.user ?? null, setSession }
}
export function useSettings(user: User | null) {
  return useQuery({
    queryKey: ['settings', user?.id],
    enabled: !!user,
    queryFn: ({ signal }) => api<Settings>('/auth/settings', 'GET', undefined, signal),
  })
}
export function useGroups(user: User | null) {
  return useQuery({
    queryKey: ['groups', user?.id],
    enabled: !!user,
    queryFn: ({ signal }) => api<Group[]>('/groups', 'GET', undefined, signal),
  })
}
