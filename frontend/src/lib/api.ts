import axios from 'axios';
import type { EventsResponse, EventWithImpacts } from '@/types';

/** Dónde está el servidor. Vacía, la página y el servidor comparten dirección (así es en AWS). */
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

// Un servidor dormido puede tardar casi un minuto en contestar la primera vez.
const api = axios.create({ baseURL: API_URL, timeout: 65_000 });

/** Cómo entrega el servidor lo nuevo: por WebSocket, o preguntándole cada cierto rato. */
export type Avisos = 'ws' | 'poll';

export const eventsApi = {
  getEvents: async (params?: { limit?: number; start_date?: string }): Promise<EventsResponse> => (await api.get('/api/events/', { params })).data,
  getEventDetail: async (eventId: string): Promise<EventWithImpacts> => (await api.get(`/api/events/${eventId}`)).data,
  getAvisos: async (): Promise<Avisos> => ((await api.get('/health')).data.live === 'poll' ? 'poll' : 'ws'),
};
