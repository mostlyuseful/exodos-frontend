import type { GameListResponse, GameDetail } from './types';

const BASE_URL = '/api';

export async function waitForBackend(maxRetries = 30, delayMs = 1000): Promise<void> {
  for (let i = 0; i < maxRetries; i++) {
    try {
      const res = await fetch(`${BASE_URL}/health`);
      if (res.ok) return;
    } catch {
      // backend not ready yet
    }
    await new Promise((r) => setTimeout(r, delayMs));
  }
  throw new Error('Backend did not start within timeout');
}

async function request<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`);
  if (!res.ok) {
    throw new Error(`API error: ${res.status} ${res.statusText}`);
  }
  return res.json();
}

export function fetchGames(params?: Record<string, string>): Promise<GameListResponse> {
  const qs = new URLSearchParams({ limit: '0', ...params });
  return request<GameListResponse>(`/games?${qs}`);
}

export function fetchGame(id: string): Promise<GameDetail> {
  return request<GameDetail>(`/games/${encodeURIComponent(id)}`);
}

export function patchFavorite(id: string, favorite: boolean): Promise<unknown> {
  return fetch(`${BASE_URL}/games/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ favorite }),
  }).then((res) => {
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  });
}

export function fetchGenres(): Promise<string[]> {
  return fetch(`${BASE_URL}/genres`).then((res) => {
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  });
}

export function fetchYears(): Promise<string[]> {
  return fetch(`${BASE_URL}/years`).then((res) => {
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  });
}

export function fetchDevelopers(): Promise<string[]> {
  return fetch(`${BASE_URL}/developers`).then((res) => {
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  });
}

export function fetchPublishers(): Promise<string[]> {
  return fetch(`${BASE_URL}/publishers`).then((res) => {
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  });
}

export function fetchRatings(): Promise<string[]> {
  return fetch(`${BASE_URL}/ratings`).then((res) => {
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  });
}

export function fetchSeries(): Promise<string[]> {
  return fetch(`${BASE_URL}/series`).then((res) => {
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  });
}

export function fetchPlaylists(): Promise<string[]> {
  return fetch(`${BASE_URL}/playlist-tags`).then((res) => {
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  });
}

export function fetchUserPlaylists(): Promise<{id: string; name: string; game_count: number}[]> {
  return fetch(`${BASE_URL}/playlists`).then((res) => {
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  });
}

export function createPlaylist(name: string): Promise<{id: string; name: string}> {
  return fetch(`${BASE_URL}/playlists`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  }).then((res) => {
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  });
}

export function addToPlaylist(playlistId: string, gameId: string): Promise<unknown> {
  return fetch(`${BASE_URL}/playlists/${encodeURIComponent(playlistId)}/games`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ game_id: gameId }),
  }).then((res) => {
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  });
}

export function removeFromPlaylist(playlistId: string, gameId: string): Promise<unknown> {
  return fetch(`${BASE_URL}/playlists/${encodeURIComponent(playlistId)}/games/${encodeURIComponent(gameId)}`, {
    method: 'DELETE',
  }).then((res) => {
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  });
}

export function launchGame(id: string): Promise<{ status: string; game_id: string }> {
  return fetch(`${BASE_URL}/games/${encodeURIComponent(id)}/launch`, {
    method: 'POST',
  }).then((res) => {
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  });
}
