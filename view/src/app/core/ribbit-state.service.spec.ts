import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import type {
  AuthApiResponse,
  JamApiDto,
  JamStateApiDto,
  PlanApiDto,
  PlaylistApiDto,
  SubscriptionPlan,
  TrackApiDto,
} from '@ribbit/shared-types';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { authInterceptor } from './auth.interceptor';
import { RibbitStateService } from './ribbit-state.service';

const SAMPLE_TRACK: TrackApiDto = {
  track_id: 101,
  title: 'Luzes da Avenida',
  artist: 'Terno Rei',
  album: 'Gêmeos',
  genre: 'Indie',
  duration_seconds: 215,
  release_year: 2022,
  cover_url: null,
  itunes_preview_url: 'https://cdn.ribbit.test/preview-101.mp3',
  country: 'BR',
  explicit: false,
  is_deleted: false,
};

const SAMPLE_PLANS: readonly PlanApiDto[] = [
  { plan_id: 1, name: 'Free', monthly_price: 0, max_profiles: 1 },
  { plan_id: 2, name: 'Individual', monthly_price: 14.9, max_profiles: 1 },
  { plan_id: 3, name: 'Família', monthly_price: 27.9, max_profiles: 6 },
];

const SAMPLE_AUTH: AuthApiResponse = {
  access_token: 'jwt-test-token',
  token_type: 'bearer',
  user: {
    user_id: 7,
    email: 'mateus@ribbit.app',
    display_name: 'Mateus',
    age: 26,
    spotify_id: null,
    plan_id: 1,
    blocked_genres: [],
    is_admin: false,
  },
};

function flushInitialHydration(httpMock: HttpTestingController): void {
  httpMock.expectOne('/api/plans').flush(SAMPLE_PLANS);
  httpMock.expectOne('/api/profile/me').flush({
    user: SAMPLE_AUTH.user,
    plan: SAMPLE_PLANS[0]!,
  });
  httpMock.expectOne('/api/profile/blocked-genres').flush([]);
  httpMock.expectOne('/api/profile/favorite-genres').flush(['Indie']);
  httpMock.expectOne('/api/profile/theme').flush('dark');
  httpMock.expectOne('/api/tracks/search?limit=50').flush([SAMPLE_TRACK]);
  httpMock.expectOne('/api/reviews/feed?limit=20&days=1&sort_by=likes').flush([]);
  httpMock.expectOne('/api/playlists').flush([]);
  httpMock.expectOne('/api/reviews/recent-interacted?limit=1000').flush([]);
  httpMock.expectOne('/api/profile/interactions').flush([]);
  httpMock.expectOne('/api/profile/access-history?limit=100&offset=0').flush({
    items: [],
    seen_track_ids: [],
  });
  httpMock.expectOne('/api/discovery/next').flush(SAMPLE_TRACK);
}

describe('RibbitStateService', () => {
  let service: RibbitStateService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    service = TestBed.inject(RibbitStateService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    service.ngOnDestroy();
    httpMock.verify();
    localStorage.clear();
  });

  it('starts on login view when no token is stored in localStorage', () => {
    expect(service.authView()).toBe('login');
    expect(service.songs()).toEqual([]);
    expect(service.currentPlan()).toBe('Free');
  });

  it('hydrates authenticated session after completeAuthentication and loads discovery track', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    expect(service.authView()).toBe('app');
    expect(service.userName()).toBe('Mateus');

    flushInitialHydration(httpMock);
    expect(service.discoverySong()?.title).toBe('Luzes da Avenida');
    expect(service.isDeckEmpty()).toBe(false);
  });

  it('records swipe decisions via /api/discovery/interact and supports undo()', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    service.decide('love');
    expect(service.toast()).toContain('favorita');
    expect(service.lovedSongs().length).toBe(1);

    const interactReq = httpMock.expectOne('/api/discovery/interact');
    expect(interactReq.request.method).toBe('POST');
    expect(interactReq.request.body).toEqual({ track_id: 101, action: 'superlike' });
    interactReq.flush({
      interaction_id: 1,
      user_id: 7,
      track_id: 101,
      action: 'superlike',
      created_at: '2026-01-01T12:00:00Z',
    });

    httpMock.expectOne('/api/discovery/next').flush(null);
    httpMock.expectOne('/api/reviews/recent-interacted?limit=1000').flush([
      {
        interaction: {
          interaction_id: 1,
          user_id: 7,
          track_id: 101,
          action: 'superlike',
          created_at: '2026-01-01T12:00:00Z',
        },
        track: SAMPLE_TRACK,
      },
    ]);
    httpMock.expectOne('/api/profile/interactions').flush([]);
    expect(service.isLoadingDiscovery()).toBe(false);
    httpMock.expectOne('/api/profile/access-history?limit=100&offset=0').flush({
      items: [],
      seen_track_ids: [101],
    });
    expect(service.isDeckEmpty()).toBe(true);

    service.undo();
    const undoReq = httpMock.expectOne('/api/discovery/undo');
    expect(undoReq.request.method).toBe('POST');
    undoReq.flush({
      interaction_id: 1,
      track_id: 101,
      action: 'superlike',
      created_at: '2026-01-01T12:00:00Z',
    });
    httpMock.expectOne('/api/reviews/recent-interacted?limit=1000').flush([]);
    httpMock.expectOne('/api/profile/interactions').flush([]);

    expect(service.isDeckEmpty()).toBe(false);
    expect(service.discoverySong()?.trackId).toBe(101);
    expect(service.toast()).toContain('desfeito');
  });

  it('opens upgrade modal when undo returns 403 on Free plan', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    service.decide('love');
    expect(service.isLoadingDiscovery()).toBe(true);
    const interactReq = httpMock.expectOne('/api/discovery/interact');
    interactReq.flush({
      interaction_id: 1,
      user_id: 7,
      track_id: 101,
      action: 'superlike',
      created_at: '2026-01-01T12:00:00Z',
    });
    httpMock.expectOne('/api/discovery/next').flush(null);
    httpMock.expectOne('/api/reviews/recent-interacted?limit=1000').flush([]);
    httpMock.expectOne('/api/profile/interactions').flush([]);
    httpMock.expectOne('/api/profile/access-history?limit=100&offset=0').flush({
      items: [],
      seen_track_ids: [101],
    });

    service.undo();
    const undoReq = httpMock.expectOne('/api/discovery/undo');
    undoReq.flush(
      { detail: 'Feature exclusive to Premium subscribers.' },
      { status: 403, statusText: 'Forbidden' },
    );

    expect(service.activeModal()).toBe('upgrade');
    expect(service.upgradePromptReason()).toContain('Desfazer');
  });

  it('opens upgrade modal when updating blocked genres returns 403 on Free plan', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    service.setBlockedGenres(['Funk']);
    const req = httpMock.expectOne('/api/profile/blocked-genres');
    expect(req.request.method).toBe('PUT');
    req.flush(
      { detail: 'Blocking genres requires a paid subscription plan.' },
      { status: 403, statusText: 'Forbidden' },
    );

    expect(service.blockedGenres()).toEqual([]);
    expect(service.activeModal()).toBe('upgrade');
  });

  it('opens mock checkout modal for paid plans and calls PUT /api/profile/plan on confirmation', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    const proPlan: SubscriptionPlan = {
      planId: 2,
      name: 'Individual',
      displayName: 'Ribbit Pro',
      price: 'R$ 14,90',
      copy: 'Sua experiência completa.',
      featured: true,
      features: ['Swipes ilimitados'],
    };

    service.initiatePlanSelection(proPlan);
    expect(service.activeModal()).toBe('checkout');
    expect(service.pendingCheckoutPlan()?.name).toBe('Individual');

    service.confirmMockPlanCheckout('pix');
    const req = httpMock.expectOne('/api/profile/plan');
    expect(req.request.method).toBe('PUT');
    expect(req.request.body).toEqual({ new_plan_id: 2 });
    req.flush({ ...SAMPLE_AUTH.user, plan_id: 2 });

    expect(service.currentPlan()).toBe('Individual');
    expect(service.activeModal()).toBeNull();
    expect(service.toast()).toContain('PIX');
  });

  it('creates playlists, manages temporary queue, handles jam skip votes, and deletes account', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    service.createPlaylist('Noite Indie', 45, {
      reference_playlist_id: 12,
      source_playlist_id: 12,
    });
    const playlistReq = httpMock.expectOne('/api/playlists/deck');
    expect(playlistReq.request.method).toBe('POST');
    expect(playlistReq.request.body).toEqual({
      name: 'Noite Indie',
      duration_minutes: 45,
      source_playlist_id: 12,
    });
    const createdPlaylist: PlaylistApiDto = {
      playlist_id: 50,
      user_id: 7,
      name: 'Noite Indie',
      description: null,
      max_duration_seconds: 2700,
      is_exported: false,
      spotify_playlist_id: null,
      total_duration_seconds: 0,
      tracks: [],
    };
    playlistReq.flush(createdPlaylist);
    expect(service.playlists().some((p) => p.name === 'Noite Indie')).toBe(true);

    service.createPlaylist('Sem Limite Padrão', null, { reference_source: 'amadas' });
    const noDurationReq = httpMock.expectOne('/api/playlists/deck');
    expect(noDurationReq.request.body).toEqual({
      name: 'Sem Limite Padrão',
      reference_source: 'amadas',
    });
    noDurationReq.flush({
      playlist_id: 51,
      user_id: 7,
      name: 'Sem Limite Padrão',
      description: null,
      max_duration_seconds: null,
      is_exported: false,
      spotify_playlist_id: null,
      total_duration_seconds: 0,
      deck_filters: '{"reference_source":"amadas"}',
      tracks: [],
    });
    const createdNoLimit = service.playlists().find((p) => p.playlistId === 51);
    expect(createdNoLimit?.duration).toBe('0 min');
    expect(createdNoLimit?.maxDurationSeconds).toBeUndefined();
    expect(createdNoLimit?.referenceSource).toBe('amadas');

    service.decideQueue(true);
    expect(service.queue().length).toBe(1);

    service.voteSkipJam();
    expect(service.jamVotes()).toBe(1);

    service.deleteAccount();
    const deleteReq = httpMock.expectOne('/api/profile/account');
    expect(deleteReq.request.method).toBe('DELETE');
    deleteReq.flush(null, { status: 204, statusText: 'No Content' });
    expect(service.authView()).toBe('register');

    service.setAuthView('forgot-password');
    expect(service.authView()).toBe('forgot-password');
    service.setAuthView('login');
    expect(service.authView()).toBe('login');
  });

  it('initializes and toggles theme, persisting to localStorage and applying data-theme attribute', () => {
    service.setTheme('light');
    expect(service.preferredTheme()).toBe('light');
    expect(localStorage.getItem('ribbit-theme')).toBe('light');
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');

    service.setTheme('dark');
    expect(service.preferredTheme()).toBe('dark');
    expect(localStorage.getItem('ribbit-theme')).toBe('dark');
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');

    // Clean up lifecycle
    service.ngOnDestroy();
  });

  it('records track access optimistically, deduplicates within 5s, and exposes isTrackSeen()', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    const song = {
      trackId: 101,
      title: 'Luzes da Avenida',
      artist: 'Terno Rei',
      genre: 'Indie',
      time: '3:35',
      image: '',
      album: 'Gêmeos',
      year: '2022',
      match: 95,
    };

    expect(service.isTrackSeen(101)).toBe(false);
    service.recordTrackAccess(song, 'play');
    expect(service.isTrackSeen(101)).toBe(true);

    // Second call with same (trackId, source) within 5s should be deduplicated
    service.recordTrackAccess(song, 'play');

    const accessReq = httpMock.expectOne('/api/tracks/101/access');
    expect(accessReq.request.method).toBe('POST');
    expect(accessReq.request.body).toEqual({ source: 'play' });
    accessReq.flush({ access_id: 1, user_id: 7, track_id: 101, source: 'play' });

    httpMock.expectOne('/api/profile/access-history?limit=100&offset=0').flush({
      items: [],
      seen_track_ids: [101],
    });
  });

  it('restores undone track from POST /api/discovery/undo even when local undo stack is empty', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    service.undo();

    const undoReq = httpMock.expectOne('/api/discovery/undo');
    expect(undoReq.request.method).toBe('POST');
    undoReq.flush({
      success: true,
      interaction_id: 99,
      track_id: 101,
      action: 'like',
      created_at: '2026-01-01T12:00:00Z',
      track: {
        track_id: 101,
        title: 'Luzes da Avenida',
        artist: 'Terno Rei',
        album: 'Gêmeos',
        duration_seconds: 215,
        genre: 'Indie',
        release_year: 2022,
        explicit: false,
      },
    });
    httpMock.expectOne('/api/reviews/recent-interacted?limit=1000').flush([]);
    httpMock.expectOne('/api/profile/interactions').flush([]);

    expect(service.discoverySong()?.trackId).toBe(101);
    expect(service.discoverySong()?.title).toBe('Luzes da Avenida');
    expect(service.isDeckEmpty()).toBe(false);
  });

  it('triggers upgrade modal when Free user calls undo() before any local swipe', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    service.undo();

    const undoReq = httpMock.expectOne('/api/discovery/undo');
    undoReq.flush({ detail: 'Premium required' }, { status: 403, statusText: 'Forbidden' });

    expect(service.activeModal()).toBe('upgrade');
  });

  it('blocks paid and Free plan selection and subscription cancellation for minor users', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);
    service.applyUserDto({
      ...SAMPLE_AUTH.user,
      age: 15,
      plan_id: 3,
      primary_account_id: 1,
    });
    service.setPlan('Família');
    service.setModal(null);

    service.initiatePlanSelection({
      planId: 3,
      name: 'Família',
      displayName: 'Ribbit Família',
      price: 'R$ 27,90',
      maxProfiles: 4,
      copy: '',
      features: [],
    });
    expect(service.toast()).toContain('já está no plano');

    service.initiatePlanSelection({
      planId: 2,
      name: 'Individual',
      displayName: 'Ribbit Pro',
      price: 'R$ 14,90',
      maxProfiles: 1,
      copy: '',
      features: [],
    });
    expect(service.activeModal()).toBeNull();
    expect(service.toast()).toContain('Somente usuários maiores de 18 anos');

    service.initiatePlanSelection({
      planId: 1,
      name: 'Free',
      displayName: 'Ribbit Free',
      price: 'R$ 0,00',
      maxProfiles: 1,
      copy: '',
      features: [],
    });
    expect(service.activeModal()).toBeNull();
    expect(service.toast()).toContain('não podem usar o plano Free');
    expect(service.currentPlan()).toBe('Família');

    service.cancelSubscription();
    expect(service.toast()).toContain('não podem usar o plano Free');
    expect(service.currentPlan()).toBe('Família');
    httpMock.expectNone('/api/profile/plan');
  });

  it('handles UI navigation, modals, filters, theme, toast, and logout state transitions', () => {
    service.setPage('explore');
    expect(service.activePage()).toBe('explore');

    service.setModal('upgrade');
    expect(service.activeModal()).toBe('upgrade');
    service.setModal(null);

    service.setTheme('light', false);
    expect(service.preferredTheme()).toBe('light');
    service.setTheme('dark', false);
    expect(service.preferredTheme()).toBe('dark');

    service.notify('Olá Ribbit');
    expect(service.toast()).toBe('Olá Ribbit');

    service.logout();
    expect(service.authView()).toBe('login');
    expect(service.userId()).toBeNull();
  });

  it('manages selected/blocked genres, community return song, unavailable modal, and jam active state', () => {
    const song = {
      trackId: 202,
      title: 'Test',
      artist: 'Artist',
      genre: 'Pop',
      time: '3:00',
      image: '',
      album: 'Album',
      year: '2024',
      match: 90,
    };

    service.setSelectedGenres(['Pop', 'Indie']);
    expect(service.selectedGenres()).toEqual(['Pop', 'Indie']);

    service.setBlockedGenres(['Metal']);
    expect(service.blockedGenres()).toEqual(['Metal']);

    service.openUnavailableTrackModal(song);
    expect(service.activeModal()).toBe('track-unavailable');
    service.setModal(null);

    service.openTrackDetailsModal(song);
    httpMock.expectOne('/api/reviews/track/202?sort_by=recent').flush([]);
    expect(service.activeModal()).toBe('details');
    service.setModal(null);

    expect(service.openTrackForCommunitySwipe(song)).toBe(true);
    expect(service.consumeCommunityReturnSong(song)).toEqual(song);

    service.setJamActive(true);
    expect(service.jamState().active).toBe(true);
    service.setJamActive(false);

    service.clearSearchFilters();
    service.resetPlaylistsView();
    service.clearToast();
    expect(service.toast()).toBe('');
  });

  it('handles plan/spotify prompts, favorite genres, profile name, and playlist/review mutations', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    service.promptPlanUpgrade('Recurso Pro');
    expect(service.activeModal()).toBe('upgrade');
    service.setModal(null);

    service.promptSpotifyConnection('Conecte');
    expect(service.activeModal()).toBe('spotify-connect');
    service.setModal(null);

    service.setPlan('Individual');
    expect(service.currentPlan()).toBe('Individual');

    service.setUserName('Mateus Silva');
    httpMock
      .expectOne('/api/profile/me')
      .flush({ ...SAMPLE_AUTH.user, display_name: 'Mateus Silva' });
    expect(service.userName()).toBe('Mateus Silva');

    service.saveFavoriteGenres(['Rock', 'Jazz']);
    httpMock.expectOne('/api/profile/favorite-genres').flush({
      ...SAMPLE_AUTH.user,
      favorite_genres: ['Rock', 'Jazz'],
    });
    httpMock.expectOne('/api/discovery/next').flush(SAMPLE_TRACK);
    expect(service.favoriteGenres()).toEqual(['Rock', 'Jazz']);

    service.loadCommunityFeed('recent');
    httpMock.expectOne('/api/reviews/feed?limit=20&days=1&sort_by=recent').flush([]);

    service.publishTrackReview(5, 'Ótima faixa');
    httpMock.expectOne('/api/reviews').flush({
      review_id: 300,
      user_id: 7,
      track_id: 101,
      rating: 5,
      text: 'Ótima faixa',
      likes_count: 0,
      is_deleted: false,
    });
    httpMock
      .match(() => true)
      .forEach((r) => {
        r.flush([]);
      });

    service.deleteTrackReview(300);
    httpMock.expectOne('/api/reviews/300').flush({ success: true });
    httpMock
      .match(() => true)
      .forEach((r) => {
        r.flush([]);
      });

    service.unlinkSpotifyAccount();
    httpMock.expectOne('/api/spotify/connection').flush({ ...SAMPLE_AUTH.user, spotify_id: null });
    httpMock
      .match(() => true)
      .forEach((r) => {
        r.flush([]);
      });
  });

  it('revises collection items, manages playlists/queue, and toggles spotify link', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    const song = {
      trackId: 101,
      title: 'Luzes da Avenida',
      artist: 'Terno Rei',
      genre: 'Indie',
      time: '3:35',
      image: '',
      album: 'Gêmeos',
      year: '2022',
      match: 95,
    };

    service.likedSongs.set([song]);
    service.reviseCollectionItem(song, 'like');
    httpMock.expectOne('/api/profile/interaction').flush({
      interaction_id: 1,
      user_id: 7,
      track_id: 101,
      action: 'dislike',
    });
    httpMock
      .match(() => true)
      .forEach((r) => {
        r.flush([]);
      });

    service.lovedSongs.set([song]);
    service.reviseCollectionItem(song, 'love');
    httpMock.expectOne('/api/profile/interaction').flush({
      interaction_id: 1,
      user_id: 7,
      track_id: 101,
      action: 'like',
    });
    httpMock
      .match(() => true)
      .forEach((r) => {
        r.flush([]);
      });

    service.rejectedSongs.set([song]);
    service.reviseCollectionItem(song, 'reject');
    const deleteReq = httpMock.expectOne('/api/profile/interaction/101');
    expect(deleteReq.request.method).toBe('DELETE');
    deleteReq.flush({ success: true });
    expect(service.likedSongs().some((s) => s.trackId === 101)).toBe(false);
    httpMock
      .match(() => true)
      .forEach((r) => {
        r.flush([]);
      });

    const pl = {
      id: '10',
      playlistId: 10,
      name: 'Mix',
      count: 1,
      duration: '3 min',
      isExported: false,
      songs: [song],
    };
    service.playlists.set([pl]);
    service.addSongToPlaylist(0, song);
    httpMock.expectOne('/api/playlists/10/swipe-add').flush({ success: true, message: 'ok' });
    httpMock
      .match(() => true)
      .forEach((r) => {
        r.flush([]);
      });

    service.removeTrackFromPlaylist(10, 101, 'Mix');
    httpMock.expectOne('/api/playlists/10/tracks/101').flush({ success: true, message: 'ok' });
    httpMock
      .match(() => true)
      .forEach((r) => {
        r.flush([]);
      });

    service.deletePlaylist(pl);
    httpMock.expectOne('/api/playlists/10').flush({ success: true, message: 'ok' });
    httpMock
      .match(() => true)
      .forEach((r) => {
        r.flush([]);
      });

    service.toggleSpotifyLink();
    httpMock.expectOne('/api/profile/link-spotify').flush({
      ...SAMPLE_AUTH.user,
      spotify_id: 'sp-1',
    });
    expect(service.spotifyId()).toBe('sp-1');
  });

  it('creates, joins, votes, advances, saves queue, and closes a Jam room', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    const jamStatePayload = {
      jam: {
        jam_id: 50,
        host_user_id: 7,
        room_name: 'My Jam',
        room_code: 'MYJAM50',
        is_active: true,
        duration_minutes: 60,
        max_superlikes: 2,
        superlikes_used: 0,
        skip_votes_threshold: 2,
        accumulated_duration_seconds: 0,
        deck_source: 'livre',
      },
      current_track: null,
      queue: [],
      skip_votes: 0,
    };

    service.createJamRoom({ room_name: 'My Jam', duration_minutes: 60, skip_votes_threshold: 2 });
    httpMock.expectOne('/api/jams').flush(jamStatePayload.jam);
    httpMock.match('/api/jams/50/state').forEach((r) => {
      r.flush(jamStatePayload);
    });
    httpMock.match('/api/jams/50/deck?limit=30').forEach((r) => {
      r.flush({ items: [], next_cursor: null, has_more: false });
    });

    service.advanceJam();
    httpMock.expectOne('/api/jams/50/advance').flush(jamStatePayload);

    const qSong = {
      trackId: 101,
      title: 'Luzes da Avenida',
      artist: 'Terno Rei',
      genre: 'Indie',
      time: '3:35',
      image: '',
      album: 'Gêmeos',
      year: '2022',
      match: 95,
    };
    service.saveJamQueueSong(qSong);
    httpMock.expectOne('/api/jams/50/save-queue-track').flush({ success: true, message: 'ok' });
    httpMock
      .match((req) => req.url.includes('/state'))
      .forEach((r) => {
        r.flush(jamStatePayload);
      });
    httpMock
      .match(() => true)
      .forEach((r) => {
        r.flush([]);
      });

    service.closeOrLeaveJam();
    httpMock.expectOne('/api/jams/50/close').flush({
      ...jamStatePayload.jam,
      is_active: false,
    });
    httpMock
      .match((req) => req.url.includes('/state'))
      .forEach((r) => {
        r.flush(jamStatePayload);
      });
    httpMock
      .match(() => true)
      .forEach((r) => {
        r.flush([]);
      });
    expect(service.jamState().active).toBe(false);

    service.joinJamRoom('MYJAM50');
    httpMock.expectOne('/api/jams/join').flush(jamStatePayload.jam);
    httpMock
      .match((req) => req.url.includes('/state'))
      .forEach((r) => {
        r.flush(jamStatePayload);
      });
    httpMock.match('/api/jams/50/deck?limit=30').forEach((r) => {
      r.flush({ items: [], next_cursor: null, has_more: false });
    });

    service.cancelSubscription();
    httpMock.expectOne('/api/profile/plan').flush({ ...SAMPLE_AUTH.user, plan_id: 1 });
    expect(service.currentPlan()).toBe('Free');

    service.decideQueue(true);
    service.decideQueue(false);

    service.loadNextDiscoveryTrack(true, true);
    httpMock.expectOne('/api/discovery/next').flush(SAMPLE_TRACK);

    expect(service.consumePendingGoogleOAuthParams()).toBeNull();
    expect(service.openTrackForCommunitySwipe({ ...qSong, isDeleted: true })).toBe(false);

    service.applyUserDto({
      ...SAMPLE_AUTH.user,
      age: 14,
      is_admin: true,
      preferred_theme: 'light',
    });
    expect(service.isAdmin()).toBe(true);
    expect(service.preferredTheme()).toBe('light');

    service.jamState.set({ ...service.jamState(), jamId: 50, active: true });
    service.voteJamTrack(qSong, 'like');
    httpMock.expectOne('/api/jams/50/deck-vote').flush({ track_id: 101, score: 1 });
    httpMock
      .match((req) => req.url.includes('/state'))
      .forEach((r) => {
        r.flush(jamStatePayload);
      });

    service.voteJamTrack(qSong, 'reject');
    service.voteSkipJam();
    httpMock.expectOne('/api/jams/50/skip-vote').flush({ skipped: false, votes: 1, threshold: 2 });
    httpMock
      .match((req) => req.url.includes('/state'))
      .forEach((r) => {
        r.flush(jamStatePayload);
      });
  });

  it('handles backend errors gracefully on preferences, playlists, collections, and discovery', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    service.refreshUserPreferences();
    httpMock.expectOne('/api/profile/blocked-genres').flush({}, { status: 500, statusText: 'Err' });
    httpMock
      .expectOne('/api/profile/favorite-genres')
      .flush({}, { status: 500, statusText: 'Err' });
    httpMock.expectOne('/api/profile/theme').flush({}, { status: 500, statusText: 'Err' });

    service.refreshPlaylists();
    httpMock.expectOne('/api/playlists').flush({}, { status: 500, statusText: 'Err' });

    service.refreshInteractedCollections();
    httpMock
      .expectOne('/api/reviews/recent-interacted?limit=1000')
      .flush({}, { status: 500, statusText: 'Err' });
    httpMock.expectOne('/api/profile/interactions').flush({}, { status: 500, statusText: 'Err' });

    service.loadNextDiscoveryTrack(true, false);
    httpMock.expectOne('/api/discovery/next').flush({}, { status: 500, statusText: 'Err' });

    service.setUserName('A');
    httpMock
      .expectOne('/api/profile/me')
      .flush({ detail: 'Invalid' }, { status: 400, statusText: 'Bad' });

    service.saveFavoriteGenres(['Pop']);
    httpMock
      .expectOne('/api/profile/favorite-genres')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.cancelSubscription();
    httpMock
      .expectOne('/api/profile/plan')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.unlinkSpotifyAccount();
    httpMock
      .expectOne('/api/spotify/connection')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.createPlaylist('Fail');
    httpMock
      .expectOne('/api/playlists/deck')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.deletePlaylist({
      id: '99',
      playlistId: 99,
      name: 'Fail',
      count: 0,
      duration: '0 min',
      isExported: false,
      songs: [],
    });
    httpMock
      .expectOne('/api/playlists/99')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.createJamRoom({ room_name: 'Fail', duration_minutes: 30, skip_votes_threshold: 2 });
    httpMock.expectOne('/api/jams').flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.joinJamRoom('BAD');
    httpMock
      .expectOne('/api/jams/join')
      .flush({ detail: 'Err' }, { status: 404, statusText: 'Not Found' });

    service.publishTrackReview(5, 'Fail');
    httpMock.expectOne('/api/reviews').flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.deleteTrackReview(999);
    httpMock
      .expectOne('/api/reviews/999')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    const plErr = {
      id: '88',
      playlistId: 88,
      name: 'ErrPl',
      count: 0,
      duration: '0 min',
      isExported: false,
      songs: [],
    };
    const songErr = {
      trackId: 101,
      title: 'T',
      artist: 'A',
      genre: 'Pop',
      time: '3:00',
      image: '',
      album: 'Al',
      year: '2024',
      match: 90,
    };
    service.playlists.set([plErr]);
    service.addSongToPlaylist(0, songErr);
    httpMock
      .expectOne('/api/playlists/88/swipe-add')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.removeTrackFromPlaylist(88, 101, 'ErrPl');
    httpMock
      .expectOne('/api/playlists/88/tracks/101')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.jamState.set({
      ...service.jamState(),
      jamId: 70,
      hostUserId: 7,
      active: true,
    });
    service.advanceJam();
    httpMock
      .expectOne('/api/jams/70/advance')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.saveJamQueueSong(songErr);
    httpMock
      .expectOne('/api/jams/70/save-queue-track')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.voteJamTrack(songErr, 'superlike');
    httpMock
      .expectOne('/api/jams/70/deck-vote')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.voteSkipJam();
    httpMock
      .expectOne('/api/jams/70/skip-vote')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.loadJamDeck(70);
    httpMock
      .expectOne('/api/jams/70/deck?limit=30')
      .flush({ detail: 'Err' }, { status: 500, statusText: 'Err' });

    service.closeOrLeaveJam();
    httpMock
      .expectOne('/api/jams/70/close')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });
    httpMock.match('/api/jams/70/state').forEach((r) => {
      if (!r.cancelled) r.flush({ detail: 'Err' }, { status: 500, statusText: 'Err' });
    });

    service.refreshCatalogAndFeed();
    httpMock.expectOne('/api/tracks/search?limit=50').flush({}, { status: 500, statusText: 'Err' });
    httpMock
      .match((r) => r.url.startsWith('/api/reviews/feed'))
      .forEach((r) => {
        r.flush({}, { status: 500, statusText: 'Err' });
      });

    service.loadReviewsForTrack(songErr, 'likes');
    httpMock
      .expectOne('/api/reviews/track/101?sort_by=likes')
      .flush({}, { status: 500, statusText: 'Err' });
    httpMock.match('/api/playlists').forEach((r) => {
      if (!r.cancelled) r.flush([]);
    });
  });

  it('does not open onboarding modal on login by default', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    expect(service.activeModal()).toBeNull();
  });

  it('opens onboarding modal when showTutorial is true (registration flow)', () => {
    service.completeAuthentication(SAMPLE_AUTH, 'Free', true);
    flushInitialHydration(httpMock);

    expect(service.activeModal()).toBe('onboarding');
  });

  it('clears previous account state and ribbit-genres from localStorage on logout and account switch', () => {
    service.completeAuthentication({
      ...SAMPLE_AUTH,
      user: {
        ...SAMPLE_AUTH.user,
        primary_account_id: 99,
        spotify_id: 'sp-1',
        spotify_premium: true,
      },
    });
    flushInitialHydration(httpMock);
    service.setPage('settings');
    service.saveFavoriteGenres(['Rock']);
    httpMock.expectOne('/api/profile/favorite-genres').flush(SAMPLE_AUTH.user);
    httpMock.expectOne('/api/discovery/next').flush(SAMPLE_TRACK);

    service.logout();

    expect(localStorage.getItem('ribbit-genres')).toBeNull();
    expect(service.primaryAccountId()).toBeNull();
    expect(service.spotifyPremium()).toBe(false);
    expect(service.favoriteGenres()).toEqual([]);
    expect(service.activePage()).toBe('discover');
  });

  it('triggers Ribby restriction alerts for minor restricted tracks and paid plans', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);
    service.applyUserDto({ ...SAMPLE_AUTH.user, age: 15 });

    const baseSong = {
      trackId: 200,
      title: 'Base Song',
      artist: 'Artist',
      genre: 'Indie',
      time: '3:20',
      image: '',
      album: 'Album',
      year: '2024',
      match: 90,
    };
    const explicitTrack = { ...baseSong, trackId: 201, title: 'Explicit Song', explicit: true };
    const trapTrack = { ...baseSong, trackId: 202, title: 'Trap Beat', genre: 'Trap' };
    const hipHopTrack = { ...baseSong, trackId: 203, title: 'Boom Bap', genre: 'Hip-Hop' };
    const indieTrack = { ...baseSong, trackId: 204, title: 'Clean Indie', genre: 'Indie' };

    expect(service.isSongRestrictedForMinor(explicitTrack)).toBe(true);
    expect(service.isSongRestrictedForMinor(trapTrack)).toBe(true);
    expect(service.isSongRestrictedForMinor(hipHopTrack)).toBe(true);
    expect(service.isSongRestrictedForMinor(indieTrack)).toBe(false);

    service.openTrackDetailsModal(trapTrack);
    expect(service.activeModal()).toBeNull();
    expect(service.ribbyAlert()?.tone).toBe('restriction');
    expect(service.ribbyAlert()?.message).toContain('Trap Beat');

    expect(service.openTrackForCommunitySwipe(explicitTrack)).toBe(false);
    expect(service.ribbyAlert()?.message).toContain('Explicit Song');

    service.initiatePlanSelection({
      planId: 2,
      name: 'Individual',
      displayName: 'Ribbit Individual',
      price: 'R$ 14,90',
      maxProfiles: 1,
      copy: '',
      features: [],
    });
    expect(service.ribbyAlert()?.title).toContain('maiores de 18 anos');
  });

  it('triggers Ribby guidance alert when attempting to duplicate or edit an existing review', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    service.selectedDetailsSong.set({
      trackId: 101,
      title: 'Luzes da Avenida',
      artist: 'Terno Rei',
      genre: 'Indie',
      time: '3:35',
      image: '',
      album: 'Gêmeos',
      year: '2022',
      match: 92,
    });
    service.activeTrackReviews.set([
      {
        id: 10,
        userId: 7,
        author: 'Mateus',
        initials: 'MA',
        text: 'Já avaliei',
        likes: 0,
        age: 'agora',
        date: 1,
        rating: 5,
      },
    ]);

    service.publishTrackReview(4, 'Nova nota');
    expect(service.ribbyAlert()?.tone).toBe('review');
    expect(service.ribbyAlert()?.title).toContain('já avaliou');

    service.activeTrackReviews.set([]);
    service.publishTrackReview(4, 'Conflito servidor');
    httpMock
      .expectOne('/api/reviews')
      .flush(
        { error: 'DuplicateEntityError', message: 'You have already reviewed this track.' },
        { status: 409, statusText: 'Conflict' },
      );
    expect(service.ribbyAlert()?.tone).toBe('review');
  });

  it('canonicalizes lowercase genre DTOs, clears empty favorites, preserves drafts during filters modal, resets discovery queue on block, and rolls back failed favorite saves', () => {
    service.completeAuthentication({
      ...SAMPLE_AUTH,
      user: {
        ...SAMPLE_AUTH.user,
        plan_id: 2,
        favorite_genres: ['hip hop', 'mpb', 'r&b'],
        blocked_genres: ['forro'],
      },
    });
    httpMock.expectOne('/api/plans').flush(SAMPLE_PLANS);
    httpMock.expectOne('/api/profile/me').flush({
      user: {
        ...SAMPLE_AUTH.user,
        plan_id: 2,
        favorite_genres: ['hip hop', 'mpb', 'r&b'],
        blocked_genres: ['forro'],
      },
      plan: SAMPLE_PLANS[1]!,
    });
    httpMock.expectOne('/api/profile/blocked-genres').flush(['forro']);
    httpMock.expectOne('/api/profile/favorite-genres').flush(['hip hop', 'mpb', 'r&b']);
    httpMock.expectOne('/api/profile/theme').flush('dark');
    httpMock.expectOne('/api/tracks/search?limit=50').flush([SAMPLE_TRACK]);
    httpMock.expectOne('/api/reviews/feed?limit=20&days=1&sort_by=likes').flush([]);
    httpMock.expectOne('/api/playlists').flush([]);
    httpMock.expectOne('/api/reviews/recent-interacted?limit=1000').flush([]);
    httpMock.expectOne('/api/profile/interactions').flush([]);
    httpMock.expectOne('/api/profile/access-history?limit=100&offset=0').flush({
      items: [],
      seen_track_ids: [],
    });
    httpMock.expectOne('/api/discovery/next').flush(SAMPLE_TRACK);

    expect(service.favoriteGenres()).toEqual(['Hip Hop', 'MPB', 'R&B']);
    expect(service.blockedGenres()).toEqual(['Forró']);

    // Simulate open filters modal with unsaved favorite edit while toggling a blocked genre
    service.setModal('filters');
    service.setSelectedGenres(['Rock', 'Jazz']);
    service.setBlockedGenres(['Metal']);

    const blockedReq = httpMock.expectOne('/api/profile/blocked-genres');
    expect(blockedReq.request.method).toBe('PUT');
    expect(blockedReq.request.body).toEqual({ blocked_genres: ['Metal'] });
    blockedReq.flush({
      ...SAMPLE_AUTH.user,
      plan_id: 2,
      favorite_genres: ['hip hop', 'mpb', 'r&b'],
      blocked_genres: ['metal'],
    });

    // Queue reset triggers a fresh /api/discovery/next fetch
    const nextAfterBlock = httpMock.expectOne('/api/discovery/next');
    nextAfterBlock.flush({ ...SAMPLE_TRACK, track_id: 999, title: 'Fresh Discovery' });
    expect(service.discoverySong()?.trackId).toBe(999);
    expect(service.blockedGenres()).toEqual(['Metal']);
    expect(service.selectedGenres()).toEqual(['Rock', 'Jazz']);

    // Clearing all favorite genres updates state even when returned list is empty
    service.saveFavoriteGenres([]);
    httpMock.expectOne('/api/profile/favorite-genres').flush({
      ...SAMPLE_AUTH.user,
      plan_id: 2,
      favorite_genres: [],
      blocked_genres: ['metal'],
    });
    httpMock.expectOne('/api/discovery/next').flush(SAMPLE_TRACK);
    expect(service.favoriteGenres()).toEqual([]);
    expect(service.selectedGenres()).toEqual([]);

    // Rollback on saveFavoriteGenres error
    service.saveFavoriteGenres(['Rock']);
    httpMock
      .expectOne('/api/profile/favorite-genres')
      .flush({ message: 'Server failure' }, { status: 500, statusText: 'Server Error' });
    expect(service.favoriteGenres()).toEqual([]);
    expect(service.selectedGenres()).toEqual([]);
    expect(service.toast()).toContain('Server failure');
  });

  it('handles storage fallbacks, constructor boot hydration, non-OAuth query params, and hydration errors', () => {
    // 1. Pre-seeded ribbit-genres filtering non-strings + ribbit-theme getItem throwing + non-OAuth query
    localStorage.setItem('ribbit-genres', JSON.stringify(['Rock', 123, null, 'Jazz']));
    const originalGetItem = Object.getOwnPropertyDescriptor(Storage.prototype, 'getItem')
      ?.value as (this: Storage, key: string) => string | null;
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(function (
      this: Storage,
      key: string,
    ): string | null {
      if (key === 'ribbit-theme') {
        throw new Error('storage blocked');
      }
      return originalGetItem.call(this, key);
    });
    window.history.replaceState({}, '', '/?foo=bar');

    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    const fallbackBoot = TestBed.inject(RibbitStateService);
    const fallbackHttp = TestBed.inject(HttpTestingController);
    expect(fallbackBoot.selectedGenres()).toEqual(['Rock', 'Jazz']);
    expect(fallbackBoot.preferredTheme()).toBe('dark');
    expect(fallbackBoot['pendingGoogleOAuthParams']).toBeNull();
    fallbackBoot.ngOnDestroy();
    fallbackHttp.verify();

    // 2. Malformed ribbit-genres JSON + pre-seeded ribbit-auth-token boot hydration + hydration errors
    vi.restoreAllMocks();
    window.history.replaceState({}, '', '/');
    localStorage.clear();
    localStorage.setItem('ribbit-genres', '{not-json');
    localStorage.setItem('ribbit-auth-token', 'boot-jwt');

    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    const authBoot = TestBed.inject(RibbitStateService);
    const authHttp = TestBed.inject(HttpTestingController);
    expect(authBoot.selectedGenres()).toEqual(['Rock', 'Pop', 'Indie']);
    expect(authBoot.authView()).toBe('app');

    authHttp
      .expectOne('/api/plans')
      .flush({ message: 'plans down' }, { status: 500, statusText: 'Err' });
    authHttp
      .expectOne('/api/profile/me')
      .flush(
        { detail: 'Minor users cannot use the Free plan.' },
        { status: 403, statusText: 'Forbidden' },
      );
    authHttp.expectOne('/api/profile/blocked-genres').flush([]);
    authHttp.expectOne('/api/profile/favorite-genres').flush([]);
    authHttp.expectOne('/api/profile/theme').flush('dark');
    authHttp.expectOne('/api/tracks/search?limit=50').flush([]);
    authHttp.expectOne('/api/reviews/feed?limit=20&days=1&sort_by=likes').flush([]);
    authHttp.expectOne('/api/playlists').flush([]);
    authHttp.expectOne('/api/reviews/recent-interacted?limit=1000').flush([]);
    authHttp.expectOne('/api/profile/interactions').flush([]);
    authHttp
      .expectOne('/api/profile/access-history?limit=100&offset=0')
      .flush({ message: 'history down' }, { status: 500, statusText: 'Err' });
    authHttp.expectOne('/api/discovery/next').flush(null);

    expect(authBoot.authView()).toBe('login');
    expect(localStorage.getItem('ribbit-auth-token')).toBeNull();
    expect(authBoot.seenTrackIds().size).toBe(0);
    authBoot.ngOnDestroy();
    authHttp.verify();
    TestBed.resetTestingModule();
  });

  it('ignores malformed or non-object jam_deck localStorage entries', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    const jamDto: JamApiDto = {
      jam_id: 42,
      host_user_id: 7,
      room_code: 'JAM42',
      room_name: 'Sala 42',
      is_active: true,
      skip_votes_threshold: 3,
      duration_minutes: 30,
      max_superlikes: 5,
      superlikes_used: 0,
      accumulated_duration_seconds: 0,
      current_track_id: null,
      deck_source: 'discovery',
    };

    localStorage.setItem('ribbit:jam_deck:7:42', 'null');
    service.joinJamRoom('JAM42');
    httpMock.expectOne('/api/jams/join').flush(jamDto);
    httpMock.expectOne('/api/jams/42/deck?limit=30').flush({ items: [], next_cursor: null });
    httpMock.expectOne('/api/jams/42/state').flush({
      jam: jamDto,
      queue: [],
      skip_votes: 0,
    } satisfies JamStateApiDto);
    expect(service.jamSeenTrackIds().size).toBe(0);

    localStorage.setItem('ribbit:jam_deck:7:42', '{bad-json');
    service.joinJamRoom('JAM42');
    httpMock.expectOne('/api/jams/join').flush(jamDto);
    httpMock.expectOne('/api/jams/42/deck?limit=30').flush({ items: [], next_cursor: null });
    httpMock.expectOne('/api/jams/42/state').flush({
      jam: jamDto,
      queue: [],
      skip_votes: 0,
    } satisfies JamStateApiDto);
    expect(service.jamSeenTrackIds().size).toBe(0);
  });

  it('evaluates lastSwiped, hasFamilyAccess, hasReachedSuperlikeGoal, and minor genre edge cases', () => {
    expect(service.lastSwiped()).toBeNull();
    expect(service.hasFamilyAccess()).toBe(false);
    expect(service.hasReachedSuperlikeGoal()).toBe(false);

    service.songs.set([
      {
        trackId: 1,
        title: 'S1',
        artist: 'A1',
        genre: 'Indie',
        time: '3:00',
        image: '',
        album: '',
        year: '2024',
        match: 90,
      },
      {
        trackId: 2,
        title: 'S2',
        artist: 'A2',
        genre: 'Indie',
        time: '3:00',
        image: '',
        album: '',
        year: '2024',
        match: 90,
      },
    ]);
    service.decide('like');
    expect(service.lastSwiped()?.kind).toBe('like');
    expect(service.lastSwiped()?.song.title).toBe('S1');
    service.undo();
    expect(service.lastSwiped()).toBeNull();

    service.setPlan('Família');
    expect(service.hasFamilyAccess()).toBe(true);
    service.setPlan('Free');
    expect(service.hasFamilyAccess()).toBe(false);
    service.isAdmin.set(true);
    expect(service.hasFamilyAccess()).toBe(true);

    service.lovedSongs.set([
      {
        title: '1',
        artist: 'A',
        genre: 'Pop',
        time: '3:00',
        image: '',
        album: '',
        year: '2024',
        match: 80,
      },
      {
        title: '2',
        artist: 'A',
        genre: 'Pop',
        time: '3:00',
        image: '',
        album: '',
        year: '2024',
        match: 80,
      },
      {
        title: '3',
        artist: 'A',
        genre: 'Pop',
        time: '3:00',
        image: '',
        album: '',
        year: '2024',
        match: 80,
      },
    ]);
    expect(service.hasReachedSuperlikeGoal()).toBe(true);

    service.userAge.set(15);
    expect(
      service.isSongRestrictedForMinor({
        title: 'Clean',
        artist: 'A',
        genre: '---',
        explicit: false,
        time: '3:00',
        image: '',
        album: '',
        year: '2024',
        match: 80,
      }),
    ).toBe(false);
    expect(
      service.isSongRestrictedForMinor({
        title: 'Empty',
        artist: 'A',
        genre: '',
        explicit: false,
        time: '3:00',
        image: '',
        album: '',
        year: '2024',
        match: 80,
      }),
    ).toBe(false);
  });

  it('manages fake timers for toast, Ribby alert pause/resume, and Jam polling', () => {
    vi.useFakeTimers();
    try {
      service.notify('First');
      vi.advanceTimersByTime(2000);
      service.notify('Second');
      vi.advanceTimersByTime(1300);
      expect(service.toast()).toBe('Second');
      vi.advanceTimersByTime(2000);
      expect(service.toast()).toBe('');

      service.showRibbyAlert({ title: 'Auto', message: 'Dismiss', durationMs: 1000 });
      expect(service.ribbyAlert()?.title).toBe('Auto');
      vi.advanceTimersByTime(1000);
      expect(service.ribbyAlert()).toBeNull();

      service.showRibbyAlert({ title: 'Hover', message: 'Pause', durationMs: 1000 });
      service.pauseRibbyAlert();
      vi.advanceTimersByTime(5000);
      expect(service.ribbyAlert()?.title).toBe('Hover');
      service.resumeRibbyAlert();
      vi.advanceTimersByTime(3499);
      expect(service.ribbyAlert()?.title).toBe('Hover');
      vi.advanceTimersByTime(1);
      expect(service.ribbyAlert()).toBeNull();

      // Jam polling fires every 4000ms only when activePage === 'jams'
      service.completeAuthentication(SAMPLE_AUTH);
      flushInitialHydration(httpMock);
      const jamDto: JamApiDto = {
        jam_id: 99,
        host_user_id: 7,
        room_code: 'POLL99',
        room_name: 'Poll Room',
        is_active: true,
        skip_votes_threshold: 3,
        duration_minutes: 30,
        max_superlikes: 5,
        superlikes_used: 0,
        accumulated_duration_seconds: 0,
        current_track_id: null,
        deck_source: 'discovery',
      };
      service.joinJamRoom('POLL99');
      httpMock.expectOne('/api/jams/join').flush(jamDto);
      httpMock.expectOne('/api/jams/99/deck?limit=30').flush({ items: [], next_cursor: null });
      httpMock.expectOne('/api/jams/99/state').flush({ jam: jamDto, queue: [], skip_votes: 0 });

      service.setPage('discover');
      vi.advanceTimersByTime(4000);
      httpMock.expectOne('/api/discovery/next').flush(null);
      httpMock.expectNone('/api/jams/99/state');

      service.setPage('jams');
      vi.advanceTimersByTime(4000);
      httpMock.expectOne('/api/jams/99/state').flush({ jam: jamDto, queue: [], skip_votes: 0 });
    } finally {
      vi.useRealTimers();
    }
  });

  it('exercises discovery prefetch queue, swipe error, authenticated/unauthenticated undo, blocked genre skip, and interacted collections', () => {
    vi.useFakeTimers();
    try {
      service.completeAuthentication(SAMPLE_AUTH);
      flushInitialHydration(httpMock);

      const track102: TrackApiDto = { ...SAMPLE_TRACK, track_id: 102, title: 'Track 102' };
      const track103: TrackApiDto = { ...SAMPLE_TRACK, track_id: 103, title: 'Track 103' };
      const track104: TrackApiDto = { ...SAMPLE_TRACK, track_id: 104, title: 'Track 104' };

      // Trigger prefetch queue via decide('like', true) -> loadNextDiscoveryTrack sets setTimeout(..., 0)
      service.decide('like', true);
      httpMock
        .expectOne('/api/discovery/interact')
        .flush({ interaction_id: 2, user_id: 7, track_id: 101, action: 'like', created_at: '' });
      httpMock.expectOne('/api/discovery/next').flush(track102);
      httpMock.expectOne('/api/reviews/recent-interacted?limit=1000').flush([
        {
          interaction: {
            interaction_id: 2,
            user_id: 7,
            track_id: 101,
            action: 'like',
            created_at: '',
          },
          track: SAMPLE_TRACK,
        },
        {
          interaction: {
            interaction_id: 3,
            user_id: 7,
            track_id: 102,
            action: 'dislike',
            created_at: '',
          },
          track: track102,
        },
      ]);
      httpMock.expectOne('/api/profile/interactions').flush([]);
      httpMock.expectOne('/api/profile/access-history?limit=100&offset=0').flush({
        items: [],
        seen_track_ids: [101],
      });
      expect(service.likedSongs().map((s) => s.trackId)).toEqual([101]);
      expect(service.rejectedSongs().map((s) => s.trackId)).toEqual([102]);

      // Flush setTimeout(0) to refillDiscoveryQueue: duplicate current (102), then 103, then 104, then error resetting inFlight
      vi.runOnlyPendingTimers();
      httpMock.expectOne('/api/discovery/next').flush(track102); // skipped as currentId
      vi.runOnlyPendingTimers();
      httpMock.expectOne('/api/discovery/next').flush(track103);
      vi.runOnlyPendingTimers();
      httpMock.expectOne('/api/discovery/next').flush(track103); // deduplicated
      vi.runOnlyPendingTimers();
      httpMock.expectOne('/api/discovery/next').flush(track104);
      vi.runOnlyPendingTimers();
      httpMock
        .expectOne('/api/discovery/next')
        .flush({ message: 'prefetch err' }, { status: 500, statusText: 'Err' });

      // Consume queued 103 via loadNextDiscoveryTrack(false, true)
      service.loadNextDiscoveryTrack(false, true);
      expect(service.discoverySong()?.trackId).toBe(103);

      // Consume queued 104 via decide('like', true) and simulate POST /api/discovery/interact error
      service.decide('like', true);
      expect(service.discoverySong()?.trackId).toBe(104);
      httpMock
        .expectOne('/api/discovery/interact')
        .flush({ message: 'Interact failed' }, { status: 500, statusText: 'Err' });
      expect(service.isLoadingDiscovery()).toBe(false);
      expect(service.toast()).toContain('Interact failed');

      // Authenticated undo without track in response (uses popped song), 404, and 500
      service.undo();
      httpMock.expectOne('/api/discovery/undo').flush({ track_id: 103, track: null });
      httpMock.expectOne('/api/reviews/recent-interacted?limit=1000').flush([]);
      httpMock.expectOne('/api/profile/interactions').flush([]);
      expect(service.discoverySong()?.trackId).toBe(103);

      service.undo();
      httpMock
        .expectOne('/api/discovery/undo')
        .flush({ message: 'No swipe' }, { status: 404, statusText: 'Not Found' });
      expect(service.toast()).toBe('Você ainda não fez nenhum swipe.');

      service.undo();
      httpMock
        .expectOne('/api/discovery/undo')
        .flush({ message: 'Undo 500' }, { status: 500, statusText: 'Err' });
      expect(service.toast()).toContain('Undo 500');
    } finally {
      vi.useRealTimers();
    }

    // Unauthenticated undo (empty, like, reject) and advanceLocalFallbackIndex skipping blockedGenres
    service.logout();
    service.undo();
    expect(service.toast()).toBe('Você ainda não fez nenhum swipe.');

    service.discoverySong.set(null);
    service.blockedGenres.set(['Metal']);
    service.songs.set([
      {
        title: 'One',
        artist: 'A',
        genre: 'Rock',
        time: '3:00',
        image: '',
        album: '',
        year: '2024',
        match: 80,
      },
      {
        title: 'Blocked',
        artist: 'B',
        genre: 'Metal',
        time: '3:00',
        image: '',
        album: '',
        year: '2024',
        match: 80,
      },
      {
        title: 'Three',
        artist: 'C',
        genre: 'Pop',
        time: '3:00',
        image: '',
        album: '',
        year: '2024',
        match: 80,
      },
    ]);
    service.currentIndex.set(0);
    service.decide('like');
    expect(service.currentIndex()).toBe(2); // skipped index 1 ('Metal')
    service.undo();
    expect(service.currentIndex()).toBe(0);
    expect(service.likedSongs().length).toBe(0);

    service.decide('reject');
    expect(service.rejectedSongs().length).toBe(1);
    service.undo();
    expect(service.rejectedSongs().length).toBe(0);
  });

  it('handles track-unavailable, community return match, theme/plan/spotify/collection/review/account/feed errors', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    // openTrackDetailsModal deleted track
    service.openTrackDetailsModal({
      trackId: 500,
      title: 'Deleted',
      artist: 'A',
      genre: 'Pop',
      time: '3:00',
      image: '',
      album: '',
      year: '2024',
      match: 80,
      isDeleted: true,
    });
    expect(service.activeModal()).toBe('track-unavailable');

    // consumeCommunityReturnSong title+artist match without trackId
    const communitySong = {
      title: 'Same Title',
      artist: 'Same Artist',
      genre: 'Pop',
      time: '3:00',
      image: '',
      album: '',
      year: '2024',
      match: 80,
    };
    service.openTrackForCommunitySwipe(communitySong);
    expect(service.consumeCommunityReturnSong({ ...communitySong })).toEqual(communitySong);

    // setTheme('light', true) -> PUT /api/profile/theme
    service.setTheme('light', true);
    const themeReq = httpMock.expectOne('/api/profile/theme');
    expect(themeReq.request.method).toBe('PUT');
    themeReq.flush({ ...SAMPLE_AUTH.user, preferred_theme: 'light' });

    // initiatePlanSelection(freePlan) -> DELETE /api/profile/plan
    service.setPlan('Individual');
    service.initiatePlanSelection({
      planId: 1,
      name: 'Free',
      displayName: 'Ribbit Free',
      price: 'R$ 0,00',
      maxProfiles: 1,
      copy: '',
      features: [],
    });
    const delPlanReq = httpMock.expectOne('/api/profile/plan');
    expect(delPlanReq.request.method).toBe('DELETE');
    delPlanReq.flush({ ...SAMPLE_AUTH.user, plan_id: 1 });

    // confirmMockPlanCheckout error
    service.pendingCheckoutPlan.set({
      planId: 2,
      name: 'Individual',
      displayName: 'Ribbit Individual',
      price: 'R$ 14,90',
      maxProfiles: 1,
      copy: '',
      features: [],
    });
    service.confirmMockPlanCheckout('pix');
    httpMock
      .expectOne('/api/profile/plan')
      .flush({ message: 'Checkout err' }, { status: 400, statusText: 'Bad Request' });
    expect(service.toast()).toContain('Checkout err');

    // toggleSpotifyLink error
    service.toggleSpotifyLink();
    httpMock
      .expectOne('/api/profile/link-spotify')
      .flush({ message: 'Spotify link err' }, { status: 500, statusText: 'Err' });
    expect(service.toast()).toContain('Spotify link err');

    // reviseCollectionItem 403, minor restriction, 500
    const colSong = {
      trackId: 101,
      title: 'Luzes da Avenida',
      artist: 'Terno Rei',
      genre: 'Indie',
      time: '3:35',
      image: '',
      album: 'Gêmeos',
      year: '2022',
      match: 92,
    };
    service.reviseCollectionItem(colSong, 'reject');
    httpMock
      .expectOne({ method: 'DELETE', url: '/api/profile/interaction/101' })
      .flush({ detail: 'Premium subscription required' }, { status: 403, statusText: 'Forbidden' });
    expect(service.activeModal()).toBe('upgrade');

    service.reviseCollectionItem(colSong, 'like');
    httpMock
      .expectOne('/api/profile/interaction')
      .flush(
        { detail: 'Track is restricted for minor users.' },
        { status: 400, statusText: 'Bad Request' },
      );
    expect(service.ribbyAlert()?.tone).toBe('restriction');

    service.reviseCollectionItem(colSong, 'like');
    httpMock
      .expectOne('/api/profile/interaction')
      .flush({ message: 'Revise 500' }, { status: 500, statusText: 'Err' });
    expect(service.toast()).toContain('Revise 500');

    // publishTrackReview minor restriction
    service.selectedDetailsSong.set(colSong);
    service.activeTrackReviews.set([]);
    service.publishTrackReview(5, 'Review');
    httpMock
      .expectOne('/api/reviews')
      .flush(
        { detail: 'Track is restricted for minor users.' },
        { status: 400, statusText: 'Bad Request' },
      );
    expect(service.ribbyAlert()?.tone).toBe('restriction');

    // setBlockedGenres non-403 error
    service.blockedGenres.set(['Jazz']);
    service.setBlockedGenres(['Rock']);
    httpMock
      .expectOne('/api/profile/blocked-genres')
      .flush({ message: 'Block 500' }, { status: 500, statusText: 'Err' });
    expect(service.blockedGenres()).toEqual(['Jazz']);
    expect(service.toast()).toContain('Block 500');

    // loadCommunityFeed error
    service.loadCommunityFeed('recent');
    httpMock
      .expectOne('/api/reviews/feed?limit=20&days=1&sort_by=recent')
      .flush({ message: 'Feed down' }, { status: 500, statusText: 'Err' });

    // deleteAccount error
    service.deleteAccount();
    httpMock
      .expectOne('/api/profile/account')
      .flush({ message: 'Delete account err' }, { status: 500, statusText: 'Err' });
    expect(service.toast()).toContain('Delete account err');
  });

  it('covers playlists seed failures/cap/offline/delete and Jam 403/superlike/epoch/deck/sync flows', () => {
    service.completeAuthentication(SAMPLE_AUTH);
    flushInitialHydration(httpMock);

    // createPlaylist with initial songs (one failing /tracks, one missing trackId)
    const playlistDto: PlaylistApiDto = {
      playlist_id: 55,
      user_id: 7,
      name: 'Mix',
      description: '',
      is_exported: false,
      total_duration_seconds: 0,
      tracks: [],
    };
    service.createPlaylist('Mix', null, {}, [
      {
        trackId: 101,
        title: 'Luzes',
        artist: 'Terno Rei',
        genre: 'Indie',
        time: '3:35',
        image: '',
        album: '',
        year: '2022',
        match: 90,
      },
      {
        title: 'No ID',
        artist: 'Anon',
        genre: 'Pop',
        time: '3:00',
        image: '',
        album: '',
        year: '2022',
        match: 80,
      },
    ]);
    httpMock.expectOne('/api/playlists/deck').flush(playlistDto);
    httpMock
      .expectOne('/api/playlists/55/swipe-add')
      .flush({ message: 'Add seed fail' }, { status: 500, statusText: 'Err' });
    httpMock.expectOne('/api/playlists/55').flush(playlistDto);

    // deletePlaylist('Mix') clearing selection
    service.selectedPlaylistName.set('Mix');
    service.deletePlaylist('Mix');
    httpMock.expectOne('/api/playlists/55').flush({});
    expect(service.selectedPlaylistName()).toBeNull();

    // addSongToPlaylist duration cap
    service.playlists.set([
      {
        id: '56',
        playlistId: 56,
        name: 'Full Mix',
        count: 0,
        duration: '0 min',
        description: '',
        maxDurationSeconds: 3600,
        totalDurationSeconds: 3600,
        songs: [],
      },
    ]);
    service.addSongToPlaylist(0, {
      trackId: 101,
      title: 'Too Long',
      artist: 'A',
      genre: 'Pop',
      time: '3:00',
      image: '',
      album: '',
      year: '2024',
      match: 80,
    });
    expect(service.toast()).toContain('limite de duração');

    // createJamRoom / joinJamRoom 403 branches
    service.spotifyId.set(null);
    service.createJamRoom({ room_name: 'Sala', duration_minutes: 30, skip_votes_threshold: 2 });
    httpMock.expectOne('/api/jams').flush(
      {
        message: 'Connect Spotify',
        details: { rule_name: 'spotify_connection_required' },
      },
      { status: 403, statusText: 'Forbidden' },
    );
    expect(service.activeModal()).toBe('spotify-connect');

    service.spotifyId.set('sp-1');
    service.joinJamRoom('CODE1');
    httpMock.expectOne('/api/jams/join').flush(
      {
        message: 'Need Spotify Premium',
        details: { rule_name: 'spotify_premium_required' },
      },
      { status: 403, statusText: 'Forbidden' },
    );
    expect(service.ribbyAlert()?.title).toBe('Spotify Premium necessário');

    service.createJamRoom({ room_name: 'Sala', duration_minutes: 30, skip_votes_threshold: 2 });
    httpMock
      .expectOne('/api/jams')
      .flush({ message: 'Generic forbidden' }, { status: 403, statusText: 'Forbidden' });
    expect(service.activeModal()).toBe('upgrade');
    expect(service.upgradePromptReason()).toContain('Generic forbidden');

    // Join active Jam and test superlike limit, advanceJam duration accounting, deck cursor fallback, loadJamDeck guards, and syncJamState
    const jamDto: JamApiDto = {
      jam_id: 77,
      host_user_id: 7,
      room_code: 'JAM77',
      room_name: 'Sala 77',
      is_active: true,
      skip_votes_threshold: 3,
      duration_minutes: 30,
      max_superlikes: 5,
      superlikes_used: 0,
      accumulated_duration_seconds: 60,
      current_track_id: 101,
      deck_source: 'discovery',
    };
    service.joinJamRoom('JAM77');
    httpMock.expectOne('/api/jams/join').flush(jamDto);
    // loadJamDeck recursive cursor: first page empty after filter (or empty items) with next_cursor: 10
    httpMock.expectOne('/api/jams/77/deck?limit=30').flush({ items: [], next_cursor: 10 });
    httpMock.expectOne('/api/jams/77/state').flush({
      jam: jamDto,
      queue: [],
      skip_votes: 0,
    } satisfies JamStateApiDto);
    httpMock
      .expectOne('/api/jams/77/deck?limit=30&cursor_id=10')
      .flush({ items: [SAMPLE_TRACK], next_cursor: 20 });

    // Concurrent guard on loadJamDeck(77, 20, true) when jamDeckLoading is true
    service.jamDeckLoading.set(true);
    service.loadJamDeck(77, 20, true);
    httpMock.expectNone('/api/jams/77/deck?limit=30&cursor_id=20');
    service.jamDeckLoading.set(false);

    // tryConsumeJamSuperlike at limit
    service.jamState.update((s) => ({ ...s, superlikesCount: 5, superlikesLimit: 5 }));
    expect(service.tryConsumeJamSuperlike()).toBe(false);
    expect(service.toast()).toContain('Limite de superlikes');

    // advanceJam duration accounting
    service.advanceJam();
    httpMock.expectOne('/api/jams/77/advance').flush({});
    httpMock.expectOne('/api/jams/77/state').flush({
      jam: jamDto,
      queue: [],
      skip_votes: 0,
    } satisfies JamStateApiDto);
    // 60s + 215s (SAMPLE_TRACK) = 275s -> Math.round(275/60) = 5 minutes
    expect(service.jamState().accumulatedMinutes).toBe(5);

    // advanceJamDeckCursor fallback key (song without trackId)
    service.advanceJamDeckCursor({
      title: 'Fallback Song',
      artist: 'A',
      genre: 'Pop',
      time: '2:00',
      image: '',
      album: '',
      year: '2024',
      match: 80,
    });
    expect(service.jamSeenFallbackKeys().has('Fallback Song')).toBe(true);

    // voteJamTrack stale epoch (leave jam before vote response returns)
    service.voteJamTrack(
      {
        trackId: 101,
        title: 'Luzes da Avenida',
        artist: 'Terno Rei',
        genre: 'Indie',
        time: '3:35',
        image: '',
        album: '',
        year: '2022',
        match: 92,
      },
      'like',
    );
    const voteReq = httpMock.expectOne('/api/jams/77/deck-vote');
    service.jamState.set({ ...service.jamState(), jamId: 88 });
    voteReq.flush({});
    httpMock.expectNone('/api/jams/77/state');

    // syncJamState with is_active: false stops polling
    service.jamState.update((s) => ({ ...s, jamId: 77 }));
    service['syncJamState'](77);
    httpMock.expectOne('/api/jams/77/state').flush({
      jam: { ...jamDto, is_active: false },
      queue: [],
      skip_votes: 0,
    } satisfies JamStateApiDto);
    expect(service.jamState().active).toBe(false);

    // Offline addSongToPlaylist
    service.logout();
    service.playlists.set([
      { id: '1', name: 'Offline Mix', count: 0, duration: '0 min', description: '', songs: [] },
    ]);
    service.addSongToPlaylist(0, {
      title: 'Offline Song',
      artist: 'A',
      genre: 'Pop',
      time: '3:00',
      image: '',
      album: '',
      year: '2024',
      match: 80,
    });
    expect(service.playlists()[0]?.songs?.length).toBe(1);
    expect(service.toast()).toContain('adicionada a Offline Mix');
  });
});
