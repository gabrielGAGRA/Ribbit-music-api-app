import { HttpClient, HttpParams } from '@angular/common/http';
import type { OnInit } from '@angular/core';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
} from '@angular/core';
import { Router } from '@angular/router';
import type { Subscription } from 'rxjs';
import { finalize, map } from 'rxjs/operators';
import type { CommunityReview, Song, TrackApiDto } from '@ribbit/shared-types';
import { toApiError } from '../../core/api-error';
import { mapTrackDtoToSong } from '../../core/api-mappers';
import { readAuthToken } from '../../core/auth-token.storage';
import { RibbitStateService } from '../../core/ribbit-state.service';
import { matchesGenreFilter } from '../../core/genre-catalog';
import { SongService } from '../../core/song.service';
import type { ReviewSortOption } from '../../core/song.service';
import { readInputValue, readSelectValue } from '../../shared/dom-event-values';
import { IconComponent } from '../../shared/icon.component';
import { ExploreFilterStateService } from './explore-filter-state.service';

function toSearchSortOption(value: string): 'default' | 'rating_desc' | 'rating_asc' {
  if (value === 'rating_desc' || value === 'rating_asc') {
    return value;
  }
  return 'default';
}

function toReviewSortOption(value: string): ReviewSortOption {
  if (value === 'rating_desc' || value === 'rating_asc' || value === 'recent') {
    return value;
  }
  return 'likes';
}

function compareByRating(a: CommunityReview, b: CommunityReview, asc: boolean): number {
  const diff = asc ? (a.rating ?? 0) - (b.rating ?? 0) : (b.rating ?? 0) - (a.rating ?? 0);
  return diff || b.likes - a.likes;
}

function compareReviews(
  a: CommunityReview,
  b: CommunityReview,
  sort: string,
  likes: Readonly<Record<number, boolean>>,
): number {
  if (sort === 'rating_desc' || sort === 'rating_asc') {
    return compareByRating(a, b, sort === 'rating_asc');
  }
  if (sort === 'likes') {
    const aLikes = a.likes + (likes[a.id] ? 1 : 0);
    const bLikes = b.likes + (likes[b.id] ? 1 : 0);
    return bLikes - aLikes;
  }
  return sort === 'oldest' ? a.date - b.date : b.date - a.date;
}

/** Provides catalog search, recent interacted tracks history, and community review feed. */
@Component({
  selector: 'app-explore',
  standalone: true,
  imports: [IconComponent],
  templateUrl: './explore.component.html',
  styleUrl: './explore.component.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExploreComponent implements OnInit {
  protected readonly state = inject(RibbitStateService);
  protected readonly exploreFilters = inject(ExploreFilterStateService);
  private readonly http = inject(HttpClient);
  private readonly songService = inject(SongService);
  private readonly router = inject(Router, { optional: true });

  readonly query = this.state.searchQuery;
  protected readonly historyExpanded = signal<boolean>(false);
  protected readonly isSearching = signal<boolean>(false);
  protected readonly reviewSort = signal<string>('likes');
  protected readonly reviewLikes = signal<Record<number, boolean>>({});
  protected readonly starScale: readonly number[] = [1, 2, 3, 4, 5];
  private readonly serverSearchResults = signal<readonly Song[] | null>(null);
  private debounceTimer: ReturnType<typeof setTimeout> | null = null;
  private activeSearchSub: Subscription | null = null;

  protected getVisibleRating(item: Song): string | null {
    const rating = item.averageRating;
    return (item.reviewCount ?? 0) > 0 && rating !== null && rating !== undefined
      ? rating.toFixed(1)
      : null;
  }

  protected readonly hasActiveSearch = computed<boolean>(() =>
    [
      this.query().trim().length > 0,
      this.state.searchFilterGenre() !== 'Todos',
      this.state.searchFilterArtist().trim().length > 0,
      this.exploreFilters.album().trim().length > 0,
      this.exploreFilters.country().trim().length > 0,
      this.exploreFilters.minDuration() !== null,
      this.exploreFilters.maxDuration() !== null,
      this.state.searchFilterYear() !== undefined,
      this.state.searchFilterStartDate().trim().length > 0,
      this.state.searchFilterEndDate().trim().length > 0,
      this.state.searchFilterMinRating() !== null,
      this.state.searchSortBy() !== 'default',
    ].some(Boolean),
  );

  protected readonly filteredSongs = computed<readonly Song[]>(() => {
    if (!this.hasActiveSearch()) return [];
    const serverResults = this.serverSearchResults();
    if (serverResults !== null) {
      return serverResults;
    }
    const minRating = this.state.searchFilterMinRating();
    const sortBy = this.state.searchSortBy();
    const filtered = this.state
      .songs()
      .filter(
        (s) =>
          !s.isDeleted &&
          this.matchesLocalTextFilters(s) &&
          this.matchesLocalDateRange(s) &&
          this.matchesLocalDuration(s) &&
          (minRating === null || (s.averageRating ?? 0) >= minRating),
      );
    if (sortBy === 'rating_desc') {
      return [...filtered].sort((a, b) => (b.averageRating ?? -1) - (a.averageRating ?? -1));
    }
    if (sortBy === 'rating_asc') {
      return [...filtered].sort((a, b) => (a.averageRating ?? 6) - (b.averageRating ?? 6));
    }
    return filtered;
  });

  private matchesSubstring(haystack: string | undefined, needle: string): boolean {
    const trimmed = needle.toLowerCase().trim();
    return !trimmed || (haystack ?? '').toLowerCase().includes(trimmed);
  }

  private matchesLocalTextFilters(song: Song): boolean {
    const genre = this.state.searchFilterGenre();
    if (genre !== 'Todos' && !matchesGenreFilter(song.genre, genre)) {
      return false;
    }
    const searchable = `${song.title} ${song.artist} ${song.genre} ${song.album}`;
    return (
      this.matchesSubstring(searchable, this.query()) &&
      this.matchesSubstring(song.artist, this.state.searchFilterArtist()) &&
      this.matchesSubstring(song.album, this.exploreFilters.album()) &&
      this.matchesSubstring(song.country, this.exploreFilters.country())
    );
  }

  private parseSongDurationSeconds(song: Song): number | undefined {
    if (song.durationSeconds !== undefined && Number.isFinite(song.durationSeconds)) {
      return song.durationSeconds;
    }
    const parts = song.time.split(':').map(Number);
    if (parts.length === 2 && parts.every((n) => Number.isFinite(n))) {
      return (parts[0] ?? 0) * 60 + (parts[1] ?? 0);
    }
    return undefined;
  }

  private matchesLocalDuration(song: Song): boolean {
    const minDuration = this.exploreFilters.minDuration();
    const maxDuration = this.exploreFilters.maxDuration();
    if (minDuration === null && maxDuration === null) {
      return true;
    }
    const duration = this.parseSongDurationSeconds(song);
    if (duration === undefined) {
      return false;
    }
    if (minDuration !== null && duration < minDuration) {
      return false;
    }
    return maxDuration === null || duration <= maxDuration;
  }

  private matchesLocalDateRange(song: Song): boolean {
    const startYear = this.parseDateYear(this.state.searchFilterStartDate());
    const endYear = this.parseDateYear(this.state.searchFilterEndDate());
    if (startYear === undefined && endYear === undefined) {
      return true;
    }
    const trackYear = Number(song.year);
    if (Number.isNaN(trackYear)) {
      return false;
    }
    if (startYear !== undefined && trackYear < startYear) {
      return false;
    }
    return endYear === undefined || trackYear <= endYear;
  }

  private readonly sortedReviews = computed<readonly CommunityReview[]>(() => {
    const sort = this.reviewSort();
    const likes = this.reviewLikes();
    const reviews = this.songService.reviews();

    return [...reviews].sort((a, b) => compareReviews(a, b, sort, likes));
  });

  protected readonly displayedReviews = computed<readonly CommunityReview[]>(() =>
    this.sortedReviews().slice(0, 6),
  );

  constructor() {
    effect((onCleanup) => {
      this.query();
      this.state.searchFilterGenre();
      this.state.searchFilterArtist();
      this.exploreFilters.album();
      this.exploreFilters.country();
      this.exploreFilters.minDuration();
      this.exploreFilters.maxDuration();
      this.state.searchFilterYear();
      this.state.searchFilterStartDate();
      this.state.searchFilterEndDate();
      this.state.searchFilterMinRating();
      this.state.searchSortBy();

      if (!readAuthToken() || !this.hasActiveSearch()) {
        this.serverSearchResults.set(null);
        return;
      }

      this.clearPendingSearch();
      this.debounceTimer = setTimeout(() => {
        this.runServerSearch();
      }, 500);

      onCleanup(() => {
        this.clearPendingSearch();
      });
    });
  }

  private clearPendingSearch(): void {
    if (this.debounceTimer !== null) {
      clearTimeout(this.debounceTimer);
      this.debounceTimer = null;
    }
    if (this.activeSearchSub) {
      this.activeSearchSub.unsubscribe();
      this.activeSearchSub = null;
    }
    this.isSearching.set(false);
  }

  private buildSearchParams(): HttpParams {
    const genre = this.state.searchFilterGenre();
    const sortBy = this.state.searchSortBy();
    const entries: readonly [string, string | number | null | undefined][] = [
      ['query', this.query().trim()],
      ['genre', genre === 'Todos' ? undefined : genre],
      ['artist', this.state.searchFilterArtist().trim()],
      ['album', this.exploreFilters.album().trim()],
      ['country', this.exploreFilters.country().trim()],
      ['min_duration', this.exploreFilters.minDuration()],
      ['max_duration', this.exploreFilters.maxDuration()],
      ['year', this.state.searchFilterYear()],
      ['start_year', this.parseDateYear(this.state.searchFilterStartDate())],
      ['end_year', this.parseDateYear(this.state.searchFilterEndDate())],
      ['min_rating', this.state.searchFilterMinRating()],
      ['sort_by', sortBy === 'default' ? undefined : sortBy],
    ];
    let params = new HttpParams().set('limit', '30');
    for (const [key, raw] of entries) {
      if (raw !== undefined && raw !== null && raw !== '') {
        params = params.set(key, String(raw));
      }
    }
    return params;
  }

  private runServerSearch(): void {
    const params = this.buildSearchParams();
    this.isSearching.set(true);
    this.activeSearchSub = this.http
      .get<readonly TrackApiDto[]>('/api/tracks/search', { params })
      .pipe(
        map((dtos) => dtos.map((dto) => mapTrackDtoToSong(dto))),
        finalize(() => {
          this.isSearching.set(false);
        }),
      )
      .subscribe({
        next: (items) => {
          this.serverSearchResults.set(items);
        },
        error: () => {
          this.serverSearchResults.set(null);
        },
      });
  }

  protected submitSearch(event: Event): void {
    event.preventDefault();
    this.triggerSearch();
  }

  private triggerSearch(): void {
    this.clearPendingSearch();
    if (!this.hasActiveSearch()) {
      this.serverSearchResults.set(null);
      return;
    }
    if (readAuthToken()) {
      this.runServerSearch();
    }
  }

  ngOnInit(): void {
    if (!readAuthToken()) return;

    if (this.songService.reviews().length === 0) {
      this.state.refreshCatalogAndFeed();
    }
  }

  protected hasTrackRating(song: Song): boolean {
    return (song.reviewCount ?? 0) > 0 && song.averageRating != null;
  }

  protected updateSearchQuery(event: Event): void {
    this.query.set(readInputValue(event));
  }

  private parseDateYear(dateValue: string): number | undefined {
    const trimmed = dateValue.trim();
    if (!trimmed) return undefined;
    const parsed = Number(trimmed.split('-')[0]);
    return Number.isFinite(parsed) && parsed >= 1900 ? parsed : undefined;
  }

  protected clearQuery(): void {
    this.state.clearSearchFilters();
    this.exploreFilters.clear();
  }

  protected clearAlbumFilter(): void {
    this.exploreFilters.album.set('');
  }

  protected clearCountryFilter(): void {
    this.exploreFilters.country.set('');
  }

  protected clearDurationFilter(): void {
    this.exploreFilters.minDuration.set(null);
    this.exploreFilters.maxDuration.set(null);
  }

  protected clearMinRatingFilter(): void {
    this.state.searchFilterMinRating.set(null);
  }

  protected updateSearchSort(event: Event): void {
    this.state.searchSortBy.set(toSearchSortOption(readSelectValue(event)));
  }

  protected updateReviewSort(event: Event): void {
    const sort = toReviewSortOption(readSelectValue(event));
    this.reviewSort.set(sort);
    if (readAuthToken()) {
      this.state.loadCommunityFeed(sort);
    }
  }

  protected toggleReviewLike(id: number): void {
    const alreadyLiked = Boolean(this.reviewLikes()[id]);
    this.reviewLikes.update((cur) => ({
      ...cur,
      [id]: !alreadyLiked,
    }));

    if (!alreadyLiked && readAuthToken()) {
      this.songService.likeReview(id).subscribe({
        error: () => {
          // Keep optimistic UI state on transient error
        },
      });
    }
  }

  protected fallbackReviewSong(idx: number): Song | undefined {
    const list = this.state.songs();
    if (list.length === 0) return undefined;
    return list[idx % list.length] ?? list[0];
  }

  protected selectSong(song: Song): void {
    if (song.isDeleted) {
      this.state.openUnavailableTrackModal(song);
      return;
    }
    if (this.state.isSongRestrictedForMinor(song)) {
      this.state.notifyMinorSongRestriction(song);
      return;
    }
    this.state.recordTrackAccess(song, 'search');
    this.state.openTrackForCommunitySwipe(song);
    void this.router?.navigate(['/discover']).catch(() => false);
  }

  protected likeAndSaveTrack(song: Song): void {
    if (song.isDeleted) {
      this.state.openUnavailableTrackModal(song);
      return;
    }
    if (this.state.isSongRestrictedForMinor(song)) {
      this.state.notifyMinorSongRestriction(song);
      return;
    }
    if (song.trackId === undefined) return;
    this.songService.likeAndSaveSearchTrack(song.trackId).subscribe({
      next: () => {
        this.state.refreshInteractedCollections();
        this.state.refreshAccessHistory();
        this.state.notify(`"${song.title}" adicionada às suas curtidas!`);
      },
      error: (err: unknown) => {
        const apiErr = toApiError(err);
        if (apiErr.rawMessage === 'Track is restricted for minor users.') {
          this.state.notifyMinorSongRestriction(song);
        }
        this.state.notify(apiErr.message);
      },
    });
  }

  protected openSongDetails(song: Song): void {
    if (song.isDeleted) {
      this.state.openUnavailableTrackModal(song);
      return;
    }
    if (this.state.isSongRestrictedForMinor(song)) {
      this.state.notifyMinorSongRestriction(song);
      return;
    }
    this.state.openTrackDetailsModal(song);
  }

  protected openSearchFilters(): void {
    this.state.setModal('search-filters');
  }
}
