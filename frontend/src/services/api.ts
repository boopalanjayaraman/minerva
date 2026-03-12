import axios from 'axios'
import { auth } from '@/lib/firebase'

const api = axios.create({ baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000' })

api.interceptors.request.use(async (config) => {
  const user = auth?.currentUser
  if (user) {
    const token = await user.getIdToken()
    config.headers.Authorization = `Bearer ${token}`
  } else {
    // Demo mode — use stored demo token
    const demo = sessionStorage.getItem('demo_token')
    if (demo) config.headers.Authorization = `Bearer ${demo}`
  }
  return config
})

export default api
