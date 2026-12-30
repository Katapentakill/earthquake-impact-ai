import { API_URL, eventsApi } from './api';
import WebSocketClient from './websocket';

const CADA_MS = 60_000;
const REINTENTO_MS = 5_000;

/** Repite algo cada cierto rato, solo con la página a la vista: una pestaña olvidada no debe mantener despierto al servidor. */
export function cadaRato(hacer: () => void, ms: number): () => void {
  const id = setInterval(() => {
    if (!document.hidden) hacer();
  }, ms);
  return () => clearInterval(id);
}

/** Avisa cuando hay algo nuevo, de la forma que diga el servidor. Devuelve cómo dejar de escuchar. */
export function escuchar(alHaberNovedad: () => void, alCambiarEstado: (conectado: boolean) => void): () => void {
  let terminar = () => {};
  let cerrado = false;

  const conectar = async () => {
    try {
      const avisos = await eventsApi.getAvisos();
      if (cerrado) return;
      if (avisos === 'poll') {
        alCambiarEstado(true);
        terminar = cadaRato(alHaberNovedad, CADA_MS);
        return;
      }
      const ws = new WebSocketClient(`${(API_URL || window.location.origin).replace(/^http/, 'ws')}/ws`);
      ws.onStatus(alCambiarEstado);
      ws.onMessage((mensaje) => mensaje.type === 'new_earthquake' && alHaberNovedad());
      ws.connect();
      terminar = () => ws.disconnect();
    } catch {
      if (cerrado) return;
      const id = setTimeout(conectar, REINTENTO_MS);
      terminar = () => clearTimeout(id);
    }
  };
  conectar();

  return () => {
    cerrado = true;
    terminar();
  };
}
