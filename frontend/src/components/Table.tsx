import { useState, useEffect } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { fetchGames, patchFavorite, launchGame } from '../api';
import { useToast } from './Toast';
import FilterBar, { filtersFromParams, paramsFromFilters } from './FilterBar';
import type { GameListItem } from '../types';

const PAGE_SIZE = 50;

const SORT_COLUMNS: { key: string; label: string; sortKey: string }[] = [
  { key: 'title', label: 'Title', sortKey: 'title' },
  { key: 'year', label: 'Year', sortKey: 'year' },
  { key: 'genre', label: 'Genre', sortKey: '' },
  { key: 'developer', label: 'Developer', sortKey: '' },
  { key: 'rating', label: 'Rating', sortKey: 'rating' },
  { key: 'favorite', label: 'Favorite', sortKey: '' },
];

export default function TableView() {
  const [searchParams, setSearchParams] = useSearchParams();
  const filters = filtersFromParams(searchParams);
  const [sort, setSort] = useState(searchParams.get('sort') ?? 'title');
  const [order, setOrder] = useState(searchParams.get('order') ?? 'asc');
  const [page, setPage] = useState(parseInt(searchParams.get('page') ?? '1'));
  const [games, setGames] = useState<GameListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const { addToast } = useToast();

  // Set document title
  useEffect(() => { document.title = 'eXoDOS'; }, []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    const params: Record<string, string> = {
      ...paramsFromFilters(filters),
      sort,
      order,
      page: String(page),
      limit: String(PAGE_SIZE),
    };

    fetchGames(params)
      .then((data) => {
        if (!cancelled) {
          setGames(data.games);
          setTotal(data.total);
          setTotalPages(data.total_pages);
        }
        // scroll to top
        window.scrollTo({ top: 0, behavior: 'smooth' });
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [page, sort, order, searchParams]);

  const handleSort = (colKey: string) => {
    const col = SORT_COLUMNS.find((c) => c.key === colKey);
    if (!col?.sortKey) return;

    if (sort === col.sortKey) {
      setOrder((o) => (o === 'asc' ? 'desc' : 'asc'));
    } else {
      setSort(col.sortKey);
      setOrder('asc');
    }
    setPage(1);
  };

  const handleFavorite = async (gameId: string, currentFav: boolean) => {
    const newFav = !currentFav;
    // Optimistic update
    setGames((prev) =>
      prev.map((g) => (g.id === gameId ? { ...g, is_favorite: newFav } : g)),
    );
    try {
      await patchFavorite(gameId, newFav);
    } catch {
      // Revert
      setGames((prev) =>
        prev.map((g) => (g.id === gameId ? { ...g, is_favorite: currentFav } : g)),
      );
    }
  };

  const handlePlay = async (game: GameListItem) => {
    try {
      await launchGame(game.id);
      addToast({ type: 'success', message: `Launching ${game.title}…` });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Unknown error';
      addToast({ type: 'error', message: `Failed to launch ${game.title}: ${msg}`, autoDismiss: false });
    }
  };

  const sortArrow = (colSortKey: string) => {
    if (sort !== colSortKey) return '';
    return order === 'asc' ? ' ▲' : ' ▼';
  };

  if (error) return <div className="state-msg state-error">Error: {error}</div>;

  return (
    <div className="gallery-container">
      <h1 className="app-title">eXoDOS</h1>
      <FilterBar total={total} />

      {loading && <div className="state-msg">Loading…</div>}

      {!loading && (
        <>
          <div className="table-wrap">
            <table className="game-table">
              <thead>
                <tr>
                  <th style={{ width: 40 }}></th>
                  {SORT_COLUMNS.map((col) => (
                    <th
                      key={col.key}
                      className={col.sortKey ? 'sortable' : ''}
                      onClick={() => handleSort(col.key)}
                    >
                      {col.label}
                      {col.sortKey && (
                        <span className="sort-arrow">{sortArrow(col.sortKey)}</span>
                      )}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {games.map((game) => (
                  <tr key={game.id}>
                    <td>
                      <button
                        className="table-play-btn"
                        onClick={(e) => { e.stopPropagation(); handlePlay(game); }}
                        title={`Launch ${game.title}`}
                      >
                        ▶
                      </button>
                    </td>
                    <td>
                      <Link to={`/games/${game.id}`} className="table-title-link">
                        {game.title}
                      </Link>
                    </td>
                    <td className="cell-muted">{game.release_date?.slice(0, 4) ?? '—'}</td>
                    <td className="cell-muted">{game.genre ?? '—'}</td>
                    <td className="cell-muted">{game.developer ?? '—'}</td>
                    <td className="cell-muted">
                      {game.community_rating != null ? `${game.community_rating.toFixed(1)} ★` : '—'}
                    </td>
                    <td>
                      <button
                        className="table-fav-btn"
                        onClick={(e) => { e.stopPropagation(); handleFavorite(game.id, game.is_favorite); }}
                        title={game.is_favorite ? 'Remove from favorites' : 'Add to favorites'}
                      >
                        {game.is_favorite ? '❤️' : '🤍'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {games.length === 0 && (
            <div className="state-msg">
              No games match your filters. <button className="empty-clear-link" onClick={() => setSearchParams({})}>Clear filters</button>
            </div>
          )}

          <div className="pagination">
            <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
              ← Prev
            </button>
            <span>Page {page} / {totalPages}</span>
            <button disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
              Next →
            </button>
          </div>
        </>
      )}
    </div>
  );
}
