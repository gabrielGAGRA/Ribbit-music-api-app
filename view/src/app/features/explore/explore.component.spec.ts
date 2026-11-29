import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { beforeEach, describe, expect, it } from 'vitest';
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
});
