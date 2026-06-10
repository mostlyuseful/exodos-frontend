import { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { Link } from 'react-router-dom';
import { fetchGames, waitForBackend } from '../api';
import type { GameListItem } from '../types';

const ROW_HEIGHT = 36;
const OVERSCAN = 20;

export default function GameList() {
  const [games, setGames] = useState<GameListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [backendReady, setBackendReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  const [scrollTop, setScrollTop] = useState(0);
  const spacerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    waitForBackend()
      .then(() => setBackendReady(true))
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (!backendReady) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetchGames()
      .then((data) => {
        if (!cancelled) {
          setGames(data.games);
          setTotal(data.total);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [backendReady]);

  const handleScroll = useCallback(() => {
    const spacer = spacerRef.current;
    if (!spacer) return;
    const rect = spacer.getBoundingClientRect();
    setScrollTop(Math.max(0, -rect.top));
  }, []);

  useEffect(() => {
    window.addEventListener('scroll', handleScroll, { passive: true });
    handleScroll();
    return () => window.removeEventListener('scroll', handleScroll);
  }, [handleScroll, loading]);

  const containerHeight = typeof window !== 'undefined' ? window.innerHeight : 900;
  const visibleRange = useMemo(() => {
    const totalHeight = games.length * ROW_HEIGHT;
    const startIdx = Math.max(0, Math.floor(scrollTop / ROW_HEIGHT) - OVERSCAN);
    const endIdx = Math.min(
      games.length,
      Math.ceil((scrollTop + containerHeight) / ROW_HEIGHT) + OVERSCAN,
    );
    return { startIdx, endIdx, totalHeight, offsetY: startIdx * ROW_HEIGHT };
  }, [games.length, scrollTop]);

  const visibleGames = games.slice(visibleRange.startIdx, visibleRange.endIdx);

  if (!backendReady && !error) return <div className="state-msg">Starting up…</div>;
  if (loading) return <div className="state-msg">Loading games…</div>;
  if (error) return <div className="state-msg state-error">Error: {error}</div>;

  return (
    <div className="game-list-container" ref={containerRef}>
      <h1 className="app-title">eXoDOS</h1>
      <p className="subtitle">{games.length > 0 ? `${total} games` : 'No games found'}</p>

      {games.length > 0 && (
        <div style={{ height: visibleRange.totalHeight, position: 'relative' }} ref={spacerRef}>
          <ul
            className="game-list"
            style={{ position: 'absolute', top: visibleRange.offsetY, left: 0, right: 0 }}
          >
            {visibleGames.map((game) => (
              <li key={game.id}>
                <Link to={`/games/${game.id}`} className="game-link">
                  <span className="game-title">{game.title}</span>
                  <span className="game-meta">
                    {game.genre && <span className="game-genre">{game.genre}</span>}
                    {game.release_date && (
                      <span className="game-year">{game.release_date.slice(0, 4)}</span>
                    )}
                    {game.is_favorite && <span className="game-fav">★</span>}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
