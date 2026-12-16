import { api, json } from './client';

export type MatchState = 'new' | 'saved' | 'dismissed';
export type RemoteMode = 'remote' | 'hybrid' | 'onsite' | 'unknown';
export type RunStatus = 'searching' | 'ranking' | 'scoring' | 'done' | 'failed';

export interface Point {
  text: string;
  quote: string;
}

export interface Match {
  id: string;
  score: number;
  state: MatchState;
  explanation: {
    summary: string;
    strengths: Point[];
    gaps: Point[];
    location_compatible: boolean;
  };
  cv_id: string | null;
  scored_at: string;
  title: string;
  company: string;
  location: string;
  remote: RemoteMode;
  url: string;
  employment_type: string | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  salary_period: string | null;
  posted_at: string | null;
  closed: boolean;
  source: { name: string; label: string; homepage: string; attribution: string };
}

export interface MatchDetail extends Match {
  description: string;
  tags: string[];
}

export interface MatchPage {
  items: Match[];
  total: number;
}

export interface Run {
  id: string;
  status: RunStatus;
  total: number;
  scored: number;
  failed: number;
  failed_sources: string[];
  error: string | null;
  created_at: string;
  finished_at: string | null;
}

/** An empty string means "no filter", as in the <select> elements. */
export interface MatchFilters {
  state: '' | 'saved' | 'dismissed';
  min_score: string;
  source: string;
  remote: string;
  posted_within_days: string;
}

export const PAGE_SIZE = 20;

export const jobApi = {
  matches: (filters: MatchFilters, offset: number) => {
    const params = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(offset) });
    for (const [key, value] of Object.entries(filters)) if (value) params.set(key, value);
    return api<MatchPage>(`/jobs/matches?${params}`);
  },
  match: (id: string) => api<MatchDetail>(`/jobs/matches/${id}`),
  setState: (id: string, state: MatchState) =>
    api<Match>(`/jobs/matches/${id}`, { method: 'PATCH', ...json({ state }) }),
  latestRun: () => api<Run | null>('/jobs/runs/latest'),
  startRun: (consent: boolean) => api<Run>('/jobs/runs', { method: 'POST', ...json({ consent }) }),
};
