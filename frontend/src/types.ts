export interface GameListItem {
  id: string;
  title: string;
  developer: string | null;
  publisher: string | null;
  genre: string | null;
  release_date: string | null;
  community_rating: number | null;
  community_votes: number | null;
  play_mode: string | null;
  is_favorite: boolean;
  play_count: number;
  cover_url: string | null;
}

export interface GameDetail extends GameListItem {
  database_id: number | null;
  sort_title: string | null;
  platform: string | null;
  series: string | null;
  source: string | null;
  release_type: string | null;
  rating: string | null;
  max_players: number | null;
  description: string | null;
  video_url: string | null;
  wikipedia_url: string | null;
  manual_path: string | null;
  application_path: string | null;
  root_folder: string | null;
  status: string | null;
  clone_of: string | null;
  region: string | null;
  version: string | null;
  is_broken: boolean;
  is_hidden: boolean;
  is_completed: boolean;
  play_time: number;
  game_zip_path: string | null;
  cover_url: string | null;
  extras: ExtraItem[];
  playlist_ids: string[];
}

export interface ExtraItem {
  type: string;
  path: string;
}

export interface GameListResponse {
  games: GameListItem[];
  total: number;
  page: number;
  limit: number;
  total_pages: number;
}
