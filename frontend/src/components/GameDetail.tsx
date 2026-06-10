import { useState, useEffect, type ReactNode } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { fetchGame, patchFavorite, launchGame, fetchUserPlaylists, createPlaylist, addToPlaylist, removeFromPlaylist } from '../api';
import { useToast } from './Toast';
import type { GameDetail as GameDetailType } from '../types';

function ratingStars(rating: number | null): string {
  if (rating == null) return '—';
  const full = Math.round(rating);
  return '★'.repeat(full) + '☆'.repeat(5 - full);
}

interface Props {
  /** Pre-fetched game data (modal mode). If provided, skips fetch and useParams. */
  game?: GameDetailType;
  /** If true, render without back button (modal-embedded mode). */
  embedded?: boolean;
  /** Called before navigating away from embedded modal links. */
  onNavigate?: () => void;
}

export default function GameDetail({ game: preloadedGame, embedded, onNavigate }: Props = {}) {
  const { id: paramId } = useParams<{ id: string }>();
  const id = preloadedGame?.id ?? paramId;
  const [game, setGame] = useState<GameDetailType | null>(preloadedGame ?? null);
  const [loading, setLoading] = useState(!preloadedGame);
  const [error, setError] = useState<string | null>(null);
  const [fav, setFav] = useState(false);
  const [launching, setLaunching] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [playlists, setPlaylists] = useState<{id: string; name: string; game_count: number}[]>([]);
  const [newPlName, setNewPlName] = useState('');
  const { addToast } = useToast();
  const navigate = useNavigate();

  const handleLaunch = async () => {
    if (!id || !game || launching) return;
    setLaunching(true);
    try {
      await launchGame(id);
      addToast({ type: 'success', message: `Launching ${game.title}…` });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Unknown error';
      addToast({ type: 'error', message: `Failed to launch ${game.title}: ${msg}`, autoDismiss: false });
    } finally {
      setLaunching(false);
    }
  };

  useEffect(() => {
    if (!id || preloadedGame) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetchGame(id)
      .then((data) => {
        if (!cancelled) {
          setGame(data);
          setFav(data.is_favorite);
          document.title = `${data.title} — eXoDOS`;
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    fetchUserPlaylists()
      .then(setPlaylists)
      .catch(() => {});

    return () => { cancelled = true; };
  }, [id]);

  // Keyboard: Esc closes expanded cover
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (expanded) {
          setExpanded(false);
        } else {
          navigate(-1);
        }
      } else if (e.key === 'Enter' && game && !launching && !expanded) {
        e.preventDefault();
        handleLaunch();
      }
    };
    window.addEventListener('keydown', handler);
    return () => window.removeEventListener('keydown', handler);
  }, [game, launching, id, expanded]);

  const toggleFavorite = async () => {
    if (!id || !game) return;
    const newFav = !fav;
    setFav(newFav); // optimistic
    try {
      await patchFavorite(id, newFav);
    } catch {
      setFav(!newFav); // revert
    }
  };

  const handleEmbeddedNavigate = () => {
    if (expanded) setExpanded(false);
    onNavigate?.();
  };

  if (loading) return <div className="state-msg"><div className="detail-spinner" /></div>;
  if (error) return <div className="state-msg state-error">Error: {error}</div>;
  if (!game) return <div className="state-msg">Game not found</div>;

  const extrasByType: Record<string, string> = {};
  for (const e of game.extras || []) {
    extrasByType[e.type] = e.path;
  }

  return (
    <div className="detail-page">
      {!embedded && <Link to="/" className="detail-home-link">eXoDOS</Link>}

      <div className="detail-header">
        <div className="detail-cover-wrap" onClick={() => setExpanded(true)} style={{ cursor: 'pointer' }}>
          <img
            src={game.cover_url ?? undefined}
            alt={game.title}
            className="detail-cover"
            onError={(e) => {
              (e.target as HTMLImageElement).style.display = 'none';
            }}
          />
        </div>
        <div className="detail-header-info">
          <div className="detail-title-row">
            {embedded ? (
              <Link to={`/games/${game.id}`} className="detail-title-link" onClick={handleEmbeddedNavigate}>{game.title}</Link>
            ) : (
              <h1 className="detail-title">{game.title}</h1>
            )}
            <button
              className={`fav-btn ${fav ? 'fav-active' : ''}`}
              onClick={toggleFavorite}
              title={fav ? 'Remove from favorites' : 'Add to favorites'}
            >
              {fav ? '❤️' : '🤍'}
            </button>
          </div>
          <div className="detail-meta-block">
            {game.developer && <Meta label="Developer" value={game.developer} link={`/gallery?developer=${encodeURIComponent(game.developer)}`} onClick={handleEmbeddedNavigate} />}
            {game.publisher && <Meta label="Publisher" value={game.publisher} link={`/gallery?publisher=${encodeURIComponent(game.publisher)}`} onClick={handleEmbeddedNavigate} />}
            <Meta
              label="Genre"
              value={
                game.genre
                  ? game.genre
                      .split(';')
                      .map((part) => part.trim())
                      .filter(Boolean)
                      .map((part, idx, arr) => (
                        <span key={part}>
                          <Link to={`/gallery?genre=${encodeURIComponent(part)}`} className="detail-link-value" onClick={handleEmbeddedNavigate}>{part}</Link>
                          {idx < arr.length - 1 ? '; ' : ''}
                        </span>
                      ))
                  : '—'
              }
            />
            <Meta label="Released" value={game.release_date ?? '—'} link={game.release_date ? `/gallery?year_from=${encodeURIComponent(game.release_date.slice(0, 4))}&year_to=${encodeURIComponent(game.release_date.slice(0, 4))}` : undefined} onClick={handleEmbeddedNavigate} />
            <Meta
              label="Rating"
              value={
                game.community_rating != null
                  ? `${ratingStars(game.community_rating)} (${game.community_votes} votes)`
                  : '—'
              }
            />
            <Meta label="Play Mode" value={game.play_mode ?? '—'} />
            {game.max_players != null && game.max_players > 0 && (
              <Meta label="Max Players" value={String(game.max_players)} />
            )}
            {game.series && (
              <Meta
                label="Series"
                value={
                  game.series
                    .split(';')
                    .map((part) => part.trim())
                    .filter(Boolean)
                    .map((part, idx, arr) => (
                      <span key={part}>
                        <Link to={`/gallery?series=${encodeURIComponent(part)}`} className="detail-link-value" onClick={handleEmbeddedNavigate}>{part}</Link>
                        {idx < arr.length - 1 ? '; ' : ''}
                      </span>
                    ))
                }
              />
            )}
            {game.source && <Meta label="Source" value={game.source} />}
            {game.rating && <Meta label="ESRB" value={game.rating} link={`/gallery?rating=${encodeURIComponent(game.rating)}`} onClick={handleEmbeddedNavigate} />}
          </div>

          <button
            className="launch-btn"
            disabled={launching}
            onClick={handleLaunch}
          >
            {launching ? 'Launching…' : '▶ Launch Game'}
          </button>
        </div>
      </div>

      {game.description && (
        <div className="detail-description">
          <h2>Description</h2>
          <p>{game.description}</p>
        </div>
      )}

      <div className="detail-playlists">
        <h2>Playlists</h2>
        <div className="playlist-toggles">
          {playlists.map((pl) => {
            const checked = game.playlist_ids?.includes(pl.id);
            return (
              <label key={pl.id} className="playlist-toggle">
                <input
                  type="checkbox"
                  checked={!!checked}
                  onChange={async () => {
                    try {
                      if (checked) {
                        await removeFromPlaylist(pl.id, game.id);
                      } else {
                        await addToPlaylist(pl.id, game.id);
                      }
                      setPlaylists((prev) =>
                        prev.map((p) =>
                          p.id === pl.id
                            ? { ...p, game_count: p.game_count + (checked ? -1 : 1) }
                            : p
                        )
                      );
                    } catch {
                      addToast({ type: 'error', message: 'Failed to update playlist' });
                    }
                  }}
                />
                {pl.name} ({pl.game_count})
              </label>
            );
          })}
        </div>
        <form
          className="playlist-new"
          onSubmit={async (e) => {
            e.preventDefault();
            const name = newPlName.trim();
            if (!name) return;
            try {
              const pl = await createPlaylist(name);
              setPlaylists((prev) => [...prev, { ...pl, game_count: 0 }]);
              setNewPlName('');
            } catch {
              addToast({ type: 'error', message: 'Failed to create playlist' });
            }
          }}
        >
          <input
            type="text"
            className="playlist-new-input"
            placeholder="New playlist…"
            value={newPlName}
            onChange={(e) => setNewPlName(e.target.value)}
          />
          <button type="submit" className="playlist-new-btn">+</button>
        </form>
      </div>

      {Object.keys(extrasByType).length > 0 && (
        <div className="detail-extras">
          <h2>Extras</h2>
          <div className="extras-list">
            {extrasByType.video && (
              <a
                href={`/api/extras/${game.id}/video`}
                className="extra-link"
                target="_blank"
                rel="noreferrer"
              >
                🎬 Watch Video
              </a>
            )}
            {extrasByType.manual && (
              <a
                href={`/api/extras/${game.id}/manual`}
                className="extra-link"
                target="_blank"
                rel="noreferrer"
              >
                📖 View Manual
              </a>
            )}
            {extrasByType.music && (
              <a
                href={`/api/extras/${game.id}/music`}
                className="extra-link"
                download
              >
                🎵 Download Music
              </a>
            )}
          </div>
        </div>
      )}

      {expanded && (
        <div className="cover-lightbox" onClick={() => setExpanded(false)}>
          <img
            src={game?.cover_url ?? undefined}
            alt={game?.title}
            className="cover-lightbox-img"
          />
        </div>
      )}
    </div>
  );
}

function Meta({ label, value, link, onClick }: { label: string; value: ReactNode; link?: string; onClick?: () => void }) {
  return (
    <div className="detail-field">
      <span className="detail-label">{label}</span>
      {link ? (
        <Link to={link} className="detail-link-value" onClick={onClick}>{value}</Link>
      ) : (
        <span>{value}</span>
      )}
    </div>
  );
}
