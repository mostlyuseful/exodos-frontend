import { useState, useEffect, useCallback } from 'react';
import { launchGame } from '../api';
import { useToast } from './Toast';

interface Props {
  src: string | null;
  alt: string;
  gameId: string;
  version?: number;
  year?: string;
  favorite?: boolean;
}

export default function CoverImage({ src, alt, gameId, version, year, favorite }: Props) {
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState(false);
  const [launching, setLaunching] = useState(false);
  const { addToast } = useToast();

  // Cache-bust only for images that previously failed (placeholder → real cover).
  // Already-loaded images keep their cached src to avoid shimmer flicker.
  const imgSrc = src && error && version ? `${src}?v=${version}` : src || undefined;

  // Reset state when underlying src changes (navigation)
  useEffect(() => {
    setLoaded(false);
    setError(false);
  }, [src]);

  // When imgSrc changes due to cache-bust on a previously errored image, clear error
  useEffect(() => {
    if (imgSrc) setError(false);
  }, [imgSrc]);

  const handlePlay = async (e: React.MouseEvent) => {
    e.preventDefault(); // don't navigate to detail
    if (launching) return;
    setLaunching(true);
    try {
      await launchGame(gameId);
      addToast({ type: 'success', message: `Launching ${alt}…` });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Unknown error';
      addToast({ type: 'error', message: `Failed to launch ${alt}: ${msg}`, autoDismiss: false });
    } finally {
      setLaunching(false);
    }
  };

  // Ref callback: detect cached images where onLoad fires before React attaches handler.
  // Only fast-path success here; let onError handle real failures.
  const imgRef = useCallback((el: HTMLImageElement | null) => {
    if (!el) return;
    if (el.complete && el.naturalWidth > 0) {
      setLoaded(true);
    }
  }, []);

  return (
    <div className="cover-tile">
      {!loaded && !error && <div className="cover-shimmer" />}
      {error ? (
        <div className="cover-placeholder">{alt[0]?.toUpperCase() || '?'}</div>
      ) : (
        <img
          ref={imgRef}
          src={imgSrc}
          alt={alt}
          decoding="async"
          onLoad={() => setLoaded(true)}
          onError={() => setError(true)}
          className={`cover-img ${loaded ? 'cover-loaded' : ''}`}
        />
      )}
      <div className="cover-overlay">
        <span className="cover-title">{alt}</span>
        {year && <span className="cover-year">{year}</span>}
      </div>
      {favorite && <div className="cover-fav-badge" title="Favorite">❤️</div>}
      <button
        className="cover-play-btn"
        onClick={handlePlay}
        disabled={launching}
        title="Launch game"
        aria-label={`Launch ${alt}`}
      >
        ▶
      </button>
    </div>
  );
}
