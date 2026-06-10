import { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import { fetchGames, waitForBackend } from '../api';
import type { GameListItem } from '../types';
import CoverImage from './CoverImage';
import FilterBar, { filtersFromParams, paramsFromFilters } from './FilterBar';
import { useCoverVersion } from '../hooks/useCoverVersion';
import GameDetailModal from './GameDetailModal';

const TILE_WIDTH = 200;
const TILE_HEIGHT = 280;
const TILE_GAP = 12;
const OVERSCAN_ROWS = 5;

export default function Gallery() {
  const [searchParams, setSearchParams] = useSearchParams();
  const filters = filtersFromParams(searchParams);
  const filterParams = paramsFromFilters(filters);

  const [games, setGames] = useState<GameListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [backendReady, setBackendReady] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedGameId, setSelectedGameId] = useState<string | null>(null);
  const coverVersion = useCoverVersion();
  const containerRef = useRef<HTMLDivElement>(null);

  const [itemsPerRow, setItemsPerRow] = useState(5);
  const [scrollTop, setScrollTop] = useState(0);
  const spacerRef = useRef<HTMLDivElement>(null);

  useEffect(() => { document.title = 'eXoDOS'; }, []);

  useEffect(() => {
    if ('scrollRestoration' in window.history) {
      window.history.scrollRestoration = 'manual';
    }
  }, []);

  useEffect(() => {
    waitForBackend()
      .then(() => setBackendReady(true))
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    const handler = () => {
      const el = containerRef.current;
      if (!el) return;
      const style = getComputedStyle(el);
      const padLeft = parseFloat(style.paddingLeft) || 0;
      const padRight = parseFloat(style.paddingRight) || 0;
      const w = el.clientWidth - padLeft - padRight;
      setItemsPerRow(Math.max(1, Math.floor((w + TILE_GAP) / (TILE_WIDTH + TILE_GAP))));
    };
    handler();
    window.addEventListener('resize', handler);
    return () => window.removeEventListener('resize', handler);
  }, []);

  useEffect(() => {
    if (!backendReady) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetchGames(filterParams)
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
  }, [searchParams, backendReady]);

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
  const rowH = TILE_HEIGHT + TILE_GAP;
  const visibleRange = useMemo(() => {
    const totalRows = Math.ceil(games.length / itemsPerRow);
    const visibleStartRow = Math.floor(scrollTop / rowH);
    const visibleEndRow = Math.ceil((scrollTop + containerHeight) / rowH);

    const startRow = Math.max(0, visibleStartRow - OVERSCAN_ROWS);
    const endRow = Math.min(totalRows, visibleEndRow + OVERSCAN_ROWS);

    const startIdx = startRow * itemsPerRow;
    const endIdx = Math.min(endRow * itemsPerRow, games.length);

    return {
      startIdx,
      endIdx,
      totalHeight: totalRows * rowH,
      offsetY: startRow * rowH,
    };
  }, [games.length, itemsPerRow, scrollTop]);

  const visibleGames = games.slice(visibleRange.startIdx, visibleRange.endIdx);

  const handleGameClick = useCallback((gameId: string) => {
    setSelectedGameId(gameId);
    window.history.pushState(null, '', `/games/${gameId}`);
  }, []);

  const handleCloseModal = useCallback(() => {
    setSelectedGameId(null);
    window.history.pushState(null, '', window.location.pathname + window.location.search);
    // Re-fetch games to reflect favorite/playlist changes made in modal
    fetchGames(filterParams).then((data) => {
      setGames(data.games);
      setTotal(data.total);
    }).catch(() => {});
  }, [filterParams]);

  useEffect(() => {
    const handler = () => setSelectedGameId(null);
    window.addEventListener('popstate', handler);
    return () => window.removeEventListener('popstate', handler);
  }, []);

  return (
    <div className="gallery-container" ref={containerRef}>
      <h1 className="app-title">eXoDOS</h1>
      <FilterBar total={total} />

      {!backendReady && !error && <div className="state-msg">Starting up…</div>}
      {loading && backendReady && <div className="state-msg">Loading games…</div>}
      {error && games.length === 0 && <div className="state-msg state-error">Error: {error}</div>}

      {!loading && games.length > 0 && (
        <>
          <div style={{ height: visibleRange.totalHeight, position: 'relative' }} ref={spacerRef}>
            <div
              className="gallery-grid"
              style={{ position: 'absolute', top: visibleRange.offsetY, left: 0, right: 0 }}
            >
              {visibleGames.map((game) => (
                <div
                  key={game.id}
                  className="gallery-link"
                  onClick={() => handleGameClick(game.id)}
                  style={{ cursor: 'pointer' }}
                >
                  <CoverImage
                    src={game.cover_url}
                    alt={game.title}
                    gameId={game.id}
                    version={coverVersion}
                    year={game.release_date?.slice(0, 4)}
                    favorite={game.is_favorite}
                  />
                </div>
              ))}
            </div>
          </div>
          <p className="gallery-end">{games.length} of {total} games shown</p>
        </>
      )}

      {games.length === 0 && !loading && (
        <div className="state-msg">
          No games match your filters.{' '}
          <button className="empty-clear-link" onClick={() => setSearchParams({})}>
            Clear filters
          </button>
        </div>
      )}

      {selectedGameId && (
        <GameDetailModal gameId={selectedGameId} onClose={handleCloseModal} />
      )}
    </div>
  );
}
