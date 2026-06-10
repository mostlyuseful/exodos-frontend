import { useState, useEffect } from 'react';
import { fetchGame } from '../api';
import type { GameDetail as GameDetailType } from '../types';
import GameDetail from './GameDetail';

interface Props {
  gameId: string;
  onClose: () => void;
}

export default function GameDetailModal({ gameId, onClose }: Props) {
  const [game, setGame] = useState<GameDetailType | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetchGame(gameId)
      .then((data) => {
        if (!cancelled) {
          setGame(data);
          document.title = `${data.title} — eXoDOS`;
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [gameId]);

  // Close on Escape
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [onClose]);

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <button className="modal-close" onClick={onClose} aria-label="Close">
          ✕
        </button>
        {loading && <div className="state-msg">Loading…</div>}
        {error && <div className="state-msg state-error">Error: {error}</div>}
        {game && !loading && <GameDetail game={game} embedded onNavigate={onClose} />}
      </div>
    </div>
  );
}
