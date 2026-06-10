import { useState, useEffect, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { fetchGenres, fetchYears, fetchDevelopers, fetchPublishers, fetchRatings, fetchSeries, fetchPlaylists, fetchUserPlaylists } from '../api';

export interface FilterState {
  search: string;
  genre: string;
  year_from: string;
  year_to: string;
  favorite: string;
  developer: string;
  publisher: string;
  rating: string;
  series: string;
  playlist: string;
  playlist_id: string;
  sort: string;
  order: string;
}

export function filtersFromParams(sp: URLSearchParams): FilterState {
  return {
    search: sp.get('search') ?? '',
    genre: sp.get('genre') ?? '',
    year_from: sp.get('year_from') ?? '',
    year_to: sp.get('year_to') ?? '',
    favorite: sp.get('favorite') ?? '',
    developer: sp.get('developer') ?? '',
    publisher: sp.get('publisher') ?? '',
    rating: sp.get('rating') ?? '',
    series: sp.get('series') ?? '',
    playlist: sp.get('playlist') ?? '',
    playlist_id: sp.get('playlist_id') ?? '',
    sort: sp.get('sort') ?? 'title',
    order: sp.get('order') ?? 'asc',
  };
}

export function paramsFromFilters(f: FilterState): Record<string, string> {
  const p: Record<string, string> = {};
  if (f.search) p.search = f.search;
  if (f.genre) p.genre = f.genre;
  if (f.year_from) p.year_from = f.year_from;
  if (f.year_to) p.year_to = f.year_to;
  if (f.favorite) p.favorite = f.favorite;
  if (f.developer) p.developer = f.developer;
  if (f.publisher) p.publisher = f.publisher;
  if (f.rating) p.rating = f.rating;
  if (f.series) p.series = f.series;
  if (f.playlist) p.playlist = f.playlist;
  if (f.playlist_id) p.playlist_id = f.playlist_id;
  if (f.sort && f.sort !== 'title') p.sort = f.sort;
  if (f.order && f.order !== 'asc') p.order = f.order;
  return p;
}

interface Props {
  total: number;
}

export default function FilterBar({ total }: Props) {
  const [searchParams, setSearchParams] = useSearchParams();
  const filters = filtersFromParams(searchParams);

  const [genres, setGenres] = useState<string[]>([]);
  const [years, setYears] = useState<string[]>([]);
  const [developers, setDevelopers] = useState<string[]>([]);
  const [publishers, setPublishers] = useState<string[]>([]);
  const [ratings, setRatings] = useState<string[]>([]);
  const [seriesList, setSeriesList] = useState<string[]>([]);
  const [playlists, setPlaylists] = useState<string[]>([]);
  const [userPlaylists, setUserPlaylists] = useState<{id: string; name: string; game_count: number}[]>([]);
  const [searchInput, setSearchInput] = useState(filters.search);

  useEffect(() => {
    fetchGenres().then(setGenres).catch(() => {});
    fetchYears().then(setYears).catch(() => {});
    fetchDevelopers().then(setDevelopers).catch(() => {});
    fetchPublishers().then(setPublishers).catch(() => {});
    fetchRatings().then(setRatings).catch(() => {});
    fetchSeries().then(setSeriesList).catch(() => {});
    fetchPlaylists().then(setPlaylists).catch(() => {});
    fetchUserPlaylists().then(setUserPlaylists).catch(() => {});
  }, []);

  // Debounced search
  useEffect(() => {
    const timer = setTimeout(() => {
      if (searchInput !== filters.search) {
        update({ search: searchInput });
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const update = useCallback(
    (patch: Partial<FilterState>) => {
      const next = { ...filters, ...patch };
      setSearchParams(paramsFromFilters(next) as unknown as URLSearchParams);
    },
    [filters, setSearchParams],
  );

  // Merged playlist value: "tag:<name>" or "user:<id>"
  const mergedPlaylistValue = filters.playlist_id
    ? `user:${filters.playlist_id}`
    : filters.playlist
      ? `tag:${filters.playlist}`
      : '';

  const handlePlaylistChange = (val: string) => {
    if (val.startsWith('user:')) {
      update({ playlist_id: val.slice(5), playlist: '' });
    } else if (val.startsWith('tag:')) {
      update({ playlist: val.slice(4), playlist_id: '' });
    } else {
      update({ playlist: '', playlist_id: '' });
    }
  };

  const clear = () => {
    setSearchInput('');
    setSearchParams({});
  };

  const hasFilters = filters.search || filters.genre || filters.year_from || filters.year_to || filters.favorite
    || filters.developer || filters.publisher || filters.rating || filters.series || filters.playlist
    || filters.playlist_id;

  return (
    <div className="filter-bar">
      <div className="filter-controls">
        <input
          type="text"
          className="filter-input"
          placeholder="Search games…"
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
        />
        <select
          className="filter-select"
          value={filters.genre}
          onChange={(e) => update({ genre: e.target.value })}
        >
          <option value="">All genres</option>
          {genres.map((g) => (
            <option key={g} value={g}>{g}</option>
          ))}
        </select>
        <select
          className="filter-select"
          value={filters.year_from}
          onChange={(e) => update({ year_from: e.target.value })}
        >
          <option value="">Year from</option>
          {years.map((y) => (
            <option key={y} value={y}>{y}</option>
          ))}
        </select>
        <select
          className="filter-select"
          value={filters.year_to}
          onChange={(e) => update({ year_to: e.target.value })}
        >
          <option value="">Year to</option>
          {years.map((y) => (
            <option key={y} value={y}>{y}</option>
          ))}
        </select>
        <select
          className="filter-select"
          value={filters.developer}
          onChange={(e) => update({ developer: e.target.value })}
        >
          <option value="">All developers</option>
          {developers.map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>
        <select
          className="filter-select"
          value={filters.publisher}
          onChange={(e) => update({ publisher: e.target.value })}
        >
          <option value="">All publishers</option>
          {publishers.map((p) => (
            <option key={p} value={p}>{p}</option>
          ))}
        </select>
        <select
          className="filter-select"
          value={filters.rating}
          onChange={(e) => update({ rating: e.target.value })}
        >
          <option value="">All ratings</option>
          {ratings.map((r) => (
            <option key={r} value={r}>{r}</option>
          ))}
        </select>
        <select
          className="filter-select"
          value={filters.series}
          onChange={(e) => update({ series: e.target.value })}
        >
          <option value="">All series</option>
          {seriesList.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <select
          className="filter-select"
          value={mergedPlaylistValue}
          onChange={(e) => handlePlaylistChange(e.target.value)}
        >
          <option value="">All playlists</option>
          {playlists.length > 0 && (
            <optgroup label="Library Playlists">
              {playlists.map((p) => (
                <option key={`tag:${p}`} value={`tag:${p}`}>{p}</option>
              ))}
            </optgroup>
          )}
          {userPlaylists.length > 0 && (
            <optgroup label="My Playlists">
              {userPlaylists.map((pl) => (
                <option key={`user:${pl.id}`} value={`user:${pl.id}`}>
                  {pl.name} ({pl.game_count})
                </option>
              ))}
            </optgroup>
          )}
        </select>
        <label className="filter-fav">
          <input
            type="checkbox"
            checked={filters.favorite === 'true'}
            onChange={(e) => update({ favorite: e.target.checked ? 'true' : '' })}
          />
          Show only Favorites
        </label>
        {hasFilters && (
          <button className="filter-clear" onClick={clear}>
            Clear
          </button>
        )}
      </div>
      <div className="filter-count">
        <select
          className="filter-select"
          value={filters.sort}
          onChange={(e) => update({ sort: e.target.value })}
          style={{ width: 'auto' }}
        >
          <option value="title">Name</option>
          <option value="year">Year</option>
          <option value="rating">Rating</option>
        </select>
        <button
          className="sort-order-btn"
          onClick={() => update({ order: filters.order === 'asc' ? 'desc' : 'asc' })}
          title={filters.order === 'asc' ? 'Ascending' : 'Descending'}
        >
          {filters.order === 'asc' ? '↑' : '↓'}
        </button>
        Showing {total} games
      </div>
    </div>
  );
}
