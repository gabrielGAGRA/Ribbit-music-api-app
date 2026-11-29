import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Song } from '@ribbit/shared-types';
import { ExploreComponent } from './explore.component';
import { ExploreFilterStateService } from './explore-filter-state.service';
import { authInterceptor } from '../../core/auth.interceptor';
import { writeAuthToken } from '../../core/auth-token.storage';
import { RibbitStateService } from '../../core/ribbit-state.service';
import { SongService } from '../../core/song.service';

const TEST_SONGS: readonly Song[] = [
  {
    trackId: 1,
    title: 'Bloom',
    artist: 'Odesza',
    genre: 'Electronic',
    time: '3:15',
    image: 'https://example.com/bloom.jpg',
    album: 'In Return',
    year: '2014',
    match: 95,
  },
];

describe('ExploreComponent', () => {
  let component: ExploreComponent;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    TestBed.inject(RibbitStateService).songs.set(TEST_SONGS);
    component = TestBed.runInInjectionContext(() => new ExploreComponent());
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('should filter songs based on search query', () => {
    component['query'].set('Bloom');
    expect(component['filteredSongs']().length).toBe(1);
    expect(component['filteredSongs']()[0]?.title).toBe('Bloom');

    component['query'].set('Inexistente123');
    expect(component['filteredSongs']().length).toBe(0);
  });

  it('should filter songs by artist filter and clear it via clearQuery', () => {
    const state = TestBed.inject(RibbitStateService);
    const firstSong = state.songs()[0]!;

    state.searchFilterArtist.set(firstSong.artist);
    expect(component['hasActiveSearch']()).toBe(true);
    expect(component['filteredSongs']().some((s) => s.artist === firstSong.artist)).toBe(true);

    component['clearQuery']();
    expect(state.searchFilterArtist()).toBe('');
    expect(component['hasActiveSearch']()).toBe(false);
  });

  it('should filter songs by start and end dates and clear them via clearQuery', () => {
    const state = TestBed.inject(RibbitStateService);
    const firstSong = state.songs()[0]!;
    const songYear = Number(firstSong.year);

    state.searchFilterStartDate.set(`${songYear}-01-01`);
    state.searchFilterEndDate.set(`${songYear}-12-31`);
    expect(component['hasActiveSearch']()).toBe(true);
    expect(component['filteredSongs']().every((s) => Number(s.year) === songYear)).toBe(true);

    component['clearQuery']();
    expect(state.searchFilterStartDate()).toBe('');
    expect(state.searchFilterEndDate()).toBe('');
    expect(component['hasActiveSearch']()).toBe(false);
  });

  it('should toggle review likes and sort reviews', () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const songService = TestBed.inject(SongService);
    songService.loadCommunityFeed({ sortBy: 'recent' }).subscribe();
    httpMock
      .expectOne((r) => r.url === '/api/reviews/feed')
      .flush([
        {
          review_id: 1,
          user_id: 1,
          track_id: 1,
          rating: 5,
          text: 'Great track',
          likes_count: 10,
          is_deleted: false,
          created_at: '2026-01-01T00:00:00Z',
          author_name: 'Ana',
        },
        {
          review_id: 2,
          user_id: 2,
          track_id: 1,
          rating: 4,
          text: 'Nice beat',
          likes_count: 2,
          is_deleted: false,
          created_at: '2026-01-02T00:00:00Z',
          author_name: 'Leo',
        },
      ]);

    const reviewId = 1;
    expect(component['reviewLikes']()[reviewId]).toBeFalsy();
    component['toggleReviewLike'](reviewId);
    expect(component['reviewLikes']()[reviewId]).toBe(true);

    component['reviewSort'].set('likes');
    const sorted = component['sortedReviews']();
    expect(sorted[0]?.id).toBe(reviewId);
  });

  it('should open track details modal via RibbitStateService', () => {
    const state = TestBed.inject(RibbitStateService);
    const firstSong = state.songs()[0]!;
    component['openSongDetails'](firstSong);
    expect(state.activeModal()).toBe('details');
    expect(state.detailsTargetSong().title).toBe(firstSong.title);
  });

  it('should collapse community reviews grid on tablet and mobile viewports', () => {
    const globalStyles = readFileSync(resolve(__dirname, '../../../styles.css'), 'utf8');

    expect(globalStyles).toMatch(
      /@media\s*\(max-width:\s*900px\)[\s\S]*\.community-reviews\s*\{[^}]*repeat\(2,\s*minmax\(0,\s*1fr\)\)/,
    );
    expect(globalStyles).toMatch(
      /@media\s*\(max-width:\s*600px\)[\s\S]*\.community-reviews\s*\{[^}]*minmax\(0,\s*1fr\)/,
    );
  });

  it('should call songService.likeAndSaveSearchTrack when likeAndSaveTrack is triggered', () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const state = TestBed.inject(RibbitStateService);
    const song = {
      trackId: 42,
      title: 'Solar Power',
      artist: 'Lorde',
      genre: 'Indie',
      time: '3:12',
      image: 'https://example.com/solar.jpg',
      album: 'Solar Power',
      year: '2021',
      match: 95,
    };

    component['likeAndSaveTrack'](song);
    const req = httpMock.expectOne('/api/reviews/42/like-and-save');
    expect(req.request.method).toBe('POST');
    req.flush({ success: true });

    expect(state.toast()).toContain('adicionada às suas curtidas');
  });

  it('should immediately execute server search on form submit / search button click', () => {
    writeAuthToken('jwt-search-token');
    const httpMock = TestBed.inject(HttpTestingController);
    component['query'].set('Bloom');

    component['submitSearch'](new Event('submit'));
    expect(component['isSearching']()).toBe(true);

    const req = httpMock.expectOne(
      (r) =>
        r.url === '/api/tracks/search' &&
        r.params.get('query') === 'Bloom' &&
        r.params.get('include_deleted') === null,
    );
    expect(req.request.method).toBe('GET');
    req.flush([
      {
        track_id: 99,
        title: 'Bloom',
        artist: 'The Paper Kites',
        genre: 'Indie',
        duration_seconds: 210,
      },
    ]);

    expect(component['isSearching']()).toBe(false);
    expect(component['filteredSongs']().length).toBe(1);
    expect(component['filteredSongs']()[0]?.title).toBe('Bloom');
  });

  it('should render star ratings on community review cards', () => {
    const template = readFileSync(resolve(__dirname, './explore.component.html'), 'utf8');

    expect(template).toContain('class="review-stars"');
    expect(template).toContain('review.rating');
    expect(component['displayedReviews']().every((r) => typeof r.rating === 'number')).toBe(true);
  });

  it('should send minRating and sortBy on server search and support rating sort in community feed', () => {
    writeAuthToken('jwt-search-token');
    const httpMock = TestBed.inject(HttpTestingController);
    const state = TestBed.inject(RibbitStateService);
    state.searchFilterMinRating.set(4);
    state.searchSortBy.set('rating_desc');

    component['triggerSearch']();

    const req = httpMock.expectOne(
      (r) =>
        r.url === '/api/tracks/search' &&
        r.params.get('min_rating') === '4' &&
        r.params.get('sort_by') === 'rating_desc',
    );
    req.flush([
      {
        track_id: 10,
        title: 'Rated Hit',
        artist: 'Artist',
        genre: 'Pop',
        duration_seconds: 200,
        explicit: false,
        is_deleted: false,
        average_rating: 4.8,
        review_count: 5,
      },
    ]);

    expect(component['filteredSongs']()[0]?.averageRating).toBe(4.8);
    expect(component['filteredSongs']()[0]?.reviewCount).toBe(5);

    component['updateReviewSort']({ target: { value: 'rating_asc' } } as unknown as Event);
    const feedReq = httpMock.expectOne(
      (r) => r.url === '/api/reviews/feed' && r.params.get('sort_by') === 'rating_asc',
    );
    feedReq.flush([]);
  });

  it('records search access on selectSong and renders Ouvido badge in search results', () => {
    const state = TestBed.inject(RibbitStateService);

    const song = state.songs()[0];
    expect(song).toBeDefined();
    if (song && song.trackId !== undefined) {
      component['selectSong'](song);
      expect(state.isTrackSeen(song.trackId)).toBe(true);
    }

    const template = readFileSync(resolve(__dirname, './explore.component.html'), 'utf8');
    expect(template).not.toContain('Nenhuma faixa ouvida recentemente');
    expect(template).toContain('Ouvido');
  });

  it('remembers community track on selectSong for return to reviews after swipe', () => {
    const state = TestBed.inject(RibbitStateService);
    const activeSong = state.songs()[0];
    expect(activeSong).toBeDefined();
    if (!activeSong) return;

    component['selectSong'](activeSong);

    expect(state.pendingCommunityReturnSong()).toEqual(activeSong);
    expect(state.discoverySong()).toEqual(activeSong);
    expect(state.activePage()).toBe('discover');
  });

  it('shows track-unavailable modal without swiping, logging access, or liking when track is deleted', () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const state = TestBed.inject(RibbitStateService);
    state.setPage('explore');
    const deletedSong: Song = {
      trackId: 999,
      title: 'Faixa Removida',
      artist: 'Artista Oculto',
      genre: 'Rock',
      time: '3:10',
      image: 'https://example.com/removed.jpg',
      album: 'Single',
      year: '2022',
      match: 90,
      isDeleted: true,
    };

    component['selectSong'](deletedSong);
    expect(state.activeModal()).toBe('track-unavailable');
    expect(state.detailsTargetSong()).toEqual(deletedSong);
    expect(state.activePage()).toBe('explore');
    expect(state.pendingCommunityReturnSong()).toBeNull();
    expect(state.isTrackSeen(999)).toBe(false);

    state.setModal(null);
    component['openSongDetails'](deletedSong);
    expect(state.activeModal()).toBe('track-unavailable');
    expect(state.detailsTargetSong()).toEqual(deletedSong);

    state.setModal(null);
    component['likeAndSaveTrack'](deletedSong);
    expect(state.activeModal()).toBe('track-unavailable');
    httpMock.expectNone('/api/reviews/999/like-and-save');
  });

  it('clears query and rating filters, updates sort options, and opens search filters', () => {
    const state = TestBed.inject(RibbitStateService);
    const input = document.createElement('input');
    input.value = 'indie';
    component['updateSearchQuery']({ target: input } as unknown as Event);
    expect(state.searchQuery()).toBe('indie');

    component['clearQuery']();
    expect(state.searchQuery()).toBe('');

    const select = document.createElement('select');
    select.innerHTML =
      '<option value="rating">rating</option><option value="recent">recent</option>';
    select.value = 'rating';
    component['updateSearchSort']({ target: select } as unknown as Event);
    component['updateReviewSort']({ target: select } as unknown as Event);

    component['clearMinRatingFilter']();
    component['openSearchFilters']();
    expect(state.activeModal()).toBe('search-filters');

    const ratedSong: Song = {
      trackId: 12,
      title: 'Rated',
      artist: 'Artist',
      genre: 'Pop',
      time: '3:00',
      image: '',
      album: 'Album',
      year: '2024',
      match: 90,
      averageRating: 4.5,
      reviewCount: 2,
    };
    expect(component['hasTrackRating'](ratedSong)).toBe(true);
    expect(component['getVisibleRating'](ratedSong)).toBe('4.5');
    component['fallbackReviewSong'](0);
    component['submitSearch'](new Event('submit'));
  });

  it('filters locally by album, country, and duration and sends them in server search', () => {
    const state = TestBed.inject(RibbitStateService);
    const filters = TestBed.inject(ExploreFilterStateService);
    state.songs.set([
      {
        trackId: 1,
        title: 'Bloom',
        artist: 'Odesza',
        genre: 'Electronic',
        time: '3:15',
        durationSeconds: 195,
        country: 'US',
        image: 'https://example.com/bloom.jpg',
        album: 'In Return',
        year: '2014',
        match: 95,
      },
      {
        trackId: 2,
        title: 'Garota de Ipanema',
        artist: 'Tom Jobim',
        genre: 'MPB',
        time: '5:20',
        durationSeconds: 320,
        country: 'BR',
        image: 'https://example.com/tom.jpg',
        album: 'Getz/Gilberto',
        year: '1964',
        match: 92,
      },
    ]);

    filters.album.set('Getz');
    filters.country.set('BR');
    filters.minDuration.set(300);
    filters.maxDuration.set(360);
    expect(component['hasActiveSearch']()).toBe(true);
    expect(component['filteredSongs']().map((s) => s.title)).toEqual(['Garota de Ipanema']);

    writeAuthToken('jwt-search-token');
    const httpMock = TestBed.inject(HttpTestingController);
    component['triggerSearch']();

    const req = httpMock.expectOne(
      (r) =>
        r.url === '/api/tracks/search' &&
        r.params.get('album') === 'Getz' &&
        r.params.get('country') === 'BR' &&
        r.params.get('min_duration') === '300' &&
        r.params.get('max_duration') === '360',
    );
    expect(req.request.method).toBe('GET');
    req.flush([]);

    component['clearAlbumFilter']();
    component['clearCountryFilter']();
    component['clearDurationFilter']();
    expect(filters.album()).toBe('');
    expect(filters.country()).toBe('');
    expect(filters.minDuration()).toBeNull();
    expect(filters.maxDuration()).toBeNull();
  });

  it('parses string duration when durationSeconds is absent and handles search error fallback', () => {
    const state = TestBed.inject(RibbitStateService);
    const filters = TestBed.inject(ExploreFilterStateService);
    state.songs.set([
      {
        trackId: 3,
        title: 'String Time',
        artist: 'Artist',
        genre: 'Pop',
        time: '2:00',
        image: '',
        album: 'Single',
        year: '2023',
        match: 80,
      },
    ]);
    filters.minDuration.set(100);
    filters.maxDuration.set(150);
    expect(component['filteredSongs']().map((s) => s.title)).toEqual(['String Time']);

    writeAuthToken('jwt-search-token');
    const httpMock = TestBed.inject(HttpTestingController);
    component['triggerSearch']();
    const req = httpMock.expectOne((r) => r.url === '/api/tracks/search');
    req.flush({ detail: 'Server Error' }, { status: 500, statusText: 'Server Error' });
    expect(component['isSearching']()).toBe(false);
    expect(component['filteredSongs']().map((s) => s.title)).toEqual(['String Time']);

    component.ngOnInit();
    httpMock.match('/api/reviews/feed').forEach((r) => {
      r.flush([]);
    });
  });

  it('debounces search effect by 500ms, cancels pending/in-flight requests, and clears results', () => {
    vi.useFakeTimers();
    writeAuthToken('jwt-search-token');
    const httpMock = TestBed.inject(HttpTestingController);

    component['query'].set('Blo');
    TestBed.flushEffects();
    vi.advanceTimersByTime(300);
    httpMock.expectNone((r) => r.url === '/api/tracks/search');

    // Changing query before 500ms triggers onCleanup and cancels the previous timer
    component['query'].set('Bloom');
    TestBed.flushEffects();
    vi.advanceTimersByTime(499);
    httpMock.expectNone((r) => r.url === '/api/tracks/search');

    vi.advanceTimersByTime(1);
    const req1 = httpMock.expectOne(
      (r) => r.url === '/api/tracks/search' && r.params.get('query') === 'Bloom',
    );
    expect(component['isSearching']()).toBe(true);

    // Calling triggerSearch while req1 is in-flight cancels req1
    component['query'].set('Odesza');
    component['triggerSearch']();
    expect(req1.cancelled).toBe(true);

    const req2 = httpMock.expectOne(
      (r) => r.url === '/api/tracks/search' && r.params.get('query') === 'Odesza',
    );
    req2.flush([
      {
        track_id: 55,
        title: 'Odesza Track',
        artist: 'Odesza',
        genre: 'Electronic',
        duration_seconds: 180,
      },
    ]);
    expect(component['isSearching']()).toBe(false);
    expect(component['filteredSongs']().map((s) => s.title)).toEqual(['Odesza Track']);

    // Clearing search resets serverSearchResults to null
    component['clearQuery']();
    TestBed.flushEffects();
    expect(component['hasActiveSearch']()).toBe(false);
    expect(component['filteredSongs']()).toEqual([]);
  });

  it('sorts locally by rating_desc/rating_asc and excludes by genre, duration, and year', () => {
    const state = TestBed.inject(RibbitStateService);
    const filters = TestBed.inject(ExploreFilterStateService);
    state.songs.set([
      {
        trackId: 1,
        title: 'Low Rated',
        artist: 'A',
        genre: 'Pop',
        time: '3:00',
        durationSeconds: 180,
        image: '',
        album: 'Alb',
        year: '2020',
        match: 80,
        averageRating: 2.5,
      },
      {
        trackId: 2,
        title: 'High Rated',
        artist: 'B',
        genre: 'Pop',
        time: '3:00',
        durationSeconds: 180,
        image: '',
        album: 'Alb',
        year: '2020',
        match: 90,
        averageRating: 4.9,
      },
      {
        trackId: 3,
        title: 'Unrated',
        artist: 'C',
        genre: 'Pop',
        time: '3:00',
        durationSeconds: 180,
        image: '',
        album: 'Alb',
        year: '2020',
        match: 70,
      },
      {
        trackId: 4,
        title: 'Wrong Genre',
        artist: 'D',
        genre: 'Rock',
        time: '3:00',
        durationSeconds: 180,
        image: '',
        album: 'Alb',
        year: '2020',
        match: 70,
      },
      {
        trackId: 5,
        title: 'Invalid Duration',
        artist: 'E',
        genre: 'Pop',
        time: 'invalid',
        image: '',
        album: 'Alb',
        year: '2020',
        match: 70,
      },
      {
        trackId: 6,
        title: 'Too Short',
        artist: 'F',
        genre: 'Pop',
        time: '0:30',
        durationSeconds: 30,
        image: '',
        album: 'Alb',
        year: '2020',
        match: 70,
      },
      {
        trackId: 7,
        title: 'Too Long',
        artist: 'G',
        genre: 'Pop',
        time: '8:00',
        durationSeconds: 480,
        image: '',
        album: 'Alb',
        year: '2020',
        match: 70,
      },
      {
        trackId: 8,
        title: 'NaN Year',
        artist: 'H',
        genre: 'Pop',
        time: '3:00',
        durationSeconds: 180,
        image: '',
        album: 'Alb',
        year: 'unknown',
        match: 70,
      },
      {
        trackId: 9,
        title: 'Too Old',
        artist: 'I',
        genre: 'Pop',
        time: '3:00',
        durationSeconds: 180,
        image: '',
        album: 'Alb',
        year: '1999',
        match: 70,
      },
      {
        trackId: 10,
        title: 'Too New',
        artist: 'J',
        genre: 'Pop',
        time: '3:00',
        durationSeconds: 180,
        image: '',
        album: 'Alb',
        year: '2025',
        match: 70,
      },
    ]);

    state.searchFilterGenre.set('Pop');
    filters.minDuration.set(60);
    filters.maxDuration.set(300);
    state.searchFilterStartDate.set('2010-01-01');
    state.searchFilterEndDate.set('2022-12-31');

    const descSelect = document.createElement('select');
    descSelect.innerHTML =
      '<option value="rating_desc">rating_desc</option><option value="rating_asc">rating_asc</option>';
    descSelect.value = 'rating_desc';
    component['updateSearchSort']({ target: descSelect } as unknown as Event);
    expect(component['filteredSongs']().map((s) => s.title)).toEqual([
      'High Rated',
      'Low Rated',
      'Unrated',
    ]);

    descSelect.value = 'rating_asc';
    component['updateSearchSort']({ target: descSelect } as unknown as Event);
    expect(component['filteredSongs']().map((s) => s.title)).toEqual([
      'Low Rated',
      'High Rated',
      'Unrated',
    ]);
  });

  it('sorts community reviews by rating_desc, rating_asc, oldest, recent, and likes', () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const songService = TestBed.inject(SongService);
    songService.loadCommunityFeed({ sortBy: 'recent' }).subscribe();
    httpMock
      .expectOne((r) => r.url === '/api/reviews/feed')
      .flush([
        {
          review_id: 1,
          user_id: 1,
          track_id: 1,
          rating: 4,
          text: 'Tie low likes',
          likes_count: 1,
          is_deleted: false,
          created_at: '2026-01-03T00:00:00Z',
          author_name: 'A',
        },
        {
          review_id: 2,
          user_id: 2,
          track_id: 1,
          rating: 4,
          text: 'Tie high likes',
          likes_count: 10,
          is_deleted: false,
          created_at: '2026-01-01T00:00:00Z',
          author_name: 'B',
        },
        {
          review_id: 3,
          user_id: 3,
          track_id: 1,
          rating: 5,
          text: 'Top rated',
          likes_count: 3,
          is_deleted: false,
          created_at: '2026-01-02T00:00:00Z',
          author_name: 'C',
        },
      ]);

    component['reviewSort'].set('rating_desc');
    expect(component['displayedReviews']().map((r) => r.id)).toEqual([3, 2, 1]);

    component['reviewSort'].set('rating_asc');
    expect(component['displayedReviews']().map((r) => r.id)).toEqual([2, 1, 3]);

    component['reviewSort'].set('oldest');
    expect(component['displayedReviews']().map((r) => r.id)).toEqual([2, 3, 1]);

    component['reviewSort'].set('recent');
    expect(component['displayedReviews']().map((r) => r.id)).toEqual([1, 3, 2]);
  });

  it('sends authenticated likeReview request and keeps optimistic state on transient error', () => {
    writeAuthToken('jwt-token');
    const httpMock = TestBed.inject(HttpTestingController);

    component['toggleReviewLike'](77);
    expect(component['reviewLikes']()[77]).toBe(true);

    const req = httpMock.expectOne('/api/reviews/77/like');
    expect(req.request.method).toBe('POST');
    req.flush({ detail: 'Transient error' }, { status: 500, statusText: 'Server Error' });
    expect(component['reviewLikes']()[77]).toBe(true);

    // Second toggle unlikes locally without an HTTP call
    component['toggleReviewLike'](77);
    expect(component['reviewLikes']()[77]).toBe(false);
    httpMock.expectNone('/api/reviews/77/like');
  });

  it('blocks selectSong, likeAndSaveTrack, and openSongDetails for minor-restricted tracks', () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const state = TestBed.inject(RibbitStateService);
    vi.spyOn(state, 'isSongRestrictedForMinor').mockReturnValue(true);
    const notifySpy = vi.spyOn(state, 'notifyMinorSongRestriction');

    const explicitSong: Song = {
      trackId: 88,
      title: 'Explicit Track',
      artist: 'Artist',
      genre: 'Trap',
      time: '3:00',
      image: '',
      album: 'Album',
      year: '2024',
      match: 90,
      explicit: true,
    };

    component['selectSong'](explicitSong);
    component['likeAndSaveTrack'](explicitSong);
    component['openSongDetails'](explicitSong);

    expect(notifySpy).toHaveBeenCalledTimes(3);
    httpMock.expectNone('/api/reviews/88/like-and-save');
    expect(state.activeModal()).toBeNull();
  });

  it('handles 403 minor restriction and 500 errors in likeAndSaveTrack', () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const state = TestBed.inject(RibbitStateService);
    const restrictionSpy = vi.spyOn(state, 'notifyMinorSongRestriction');
    const notifySpy = vi.spyOn(state, 'notify');

    const song: Song = {
      trackId: 42,
      title: 'Restricted Track',
      artist: 'Artist',
      genre: 'Pop',
      time: '3:12',
      image: '',
      album: 'Album',
      year: '2024',
      match: 95,
    };

    component['likeAndSaveTrack'](song);
    const req403 = httpMock.expectOne('/api/reviews/42/like-and-save');
    req403.flush(
      { detail: 'Track is restricted for minor users.' },
      { status: 403, statusText: 'Forbidden' },
    );
    expect(restrictionSpy).toHaveBeenCalledWith(song);
    expect(notifySpy).toHaveBeenCalled();

    restrictionSpy.mockClear();
    notifySpy.mockClear();

    component['likeAndSaveTrack'](song);
    const req500 = httpMock.expectOne('/api/reviews/42/like-and-save');
    req500.flush({ detail: 'Server failed' }, { status: 500, statusText: 'Server Error' });
    expect(restrictionSpy).not.toHaveBeenCalled();
    expect(notifySpy).toHaveBeenCalled();
  });
});
