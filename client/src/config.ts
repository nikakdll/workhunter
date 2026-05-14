/**
 * Базовый URL API.
 * В development по умолчанию пустая строка: запросы идут на origin Vite,
 * прокси в vite.config.ts пересылает /resume, /auth, /favorites на backend (cookies).
 * Явно задайте VITE_API_BASE_URL, если клиент и API на разных хостах без прокси.
 */
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";
