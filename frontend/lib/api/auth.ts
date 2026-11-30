import { api } from './client'
import type { DoctorProfileInput, User } from './types'

export const authApi = {
  register: (data: {
    email: string
    password: string
    full_name: string
    phone?: string
    role?: 'user' | 'doctor'
    doctor_profile?: DoctorProfileInput
  }) =>
    api.post<{ access_token: string; refresh_token: string; user: User }>('/auth/register', data),

  login: (data: { email: string; password: string }) =>
    api.post<{ access_token: string; refresh_token: string; user: User }>('/auth/login', data),

  refresh: (refreshToken: string) =>
    api.post<{ access_token: string; refresh_token: string }>('/auth/refresh', {
      refresh_token: refreshToken,
    }),

  /** Revokes this session's refresh token on the server (all sessions if omitted). */
  logout: (refreshToken?: string | null) =>
    api.post('/auth/logout', refreshToken ? { refresh_token: refreshToken } : {}),

  me: () => api.get<User>('/auth/me'),
}
