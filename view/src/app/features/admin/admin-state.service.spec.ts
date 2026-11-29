import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AuthSessionNotifier } from '../../core/auth-session.notifier';
import { readAdminAuthToken, writeAdminAuthToken } from '../../core/auth-token.storage';
import { AdminDomainError } from './admin-domain-error';
import { AdminStateService } from './admin-state.service';

describe('AdminStateService', () => {
  let service: AdminStateService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(AdminStateService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
    service.ngOnDestroy();
  });

  function flushHydration(overrides?: {
    activeTracks?: unknown[];
    blockedTracks?: unknown[];
    reviews?: unknown[];
  }): void {
    httpMock.expectOne('/api/admin/plans').flush([
      { plan_id: 1, name: 'Free', monthly_price: 0, max_profiles: 1 },
      { plan_id: 2, name: 'Individual', monthly_price: 19.9, max_profiles: 1 },
      { plan_id: 3, name: 'Família', monthly_price: 29.9, max_profiles: 6 },
    ]);
    httpMock.expectOne('/api/admin/dashboard').flush({
      total_users: 42,
      estimated_net_revenue: 228.9,
      users_by_plan: { Free: 31, Individual: 10, Família: 1 },
      revenue_by_plan: { Free: 0, Individual: 199.0, Família: 29.9 },
    });
    httpMock.expectOne('/api/admin/audience').flush({
      total_users: 42,
      total_tracks: 120,
      active_tracks: 115,
      blocked_genres: { Sertanejo: 7, Funk: 3 },
    });
    httpMock.expectOne('/api/admin/users').flush([
      {
        user_id: 1,
        email: 'admin@ribbit.app',
        display_name: 'Admin Real',
        age: 30,
        plan_name: 'Free',
        is_admin: true,
      },
      {
        user_id: 2,
        email: 'listener@ribbit.app',
        display_name: 'Ouvinte Pro',
        age: 24,
        plan_name: 'Individual',
        is_admin: false,
      },
    ]);
    httpMock.expectOne('/api/admin/administrators').flush([
      {
        user_id: 1,
        email: 'admin@ribbit.app',
        display_name: 'Admin Real',
        age: 30,
        plan_id: 1,
        is_admin: true,
      },
    ]);
    httpMock.expectOne('/api/admin/tracks?limit=100').flush(
      overrides?.activeTracks ?? [
        {
          track_id: 500,
          title: 'Evidências',
          artist: 'Chitãozinho & Xororó',
          duration_seconds: 280,
          genre: 'Sertanejo',
          explicit: false,
          is_deleted: false,
        },
      ],
    );
    httpMock.expectOne('/api/admin/blocked-tracks').flush(
      overrides?.blockedTracks ?? [
        {
          track_id: 501,
          title: 'Faixa Bloqueada',
          artist: 'Artista X',
          duration_seconds: 180,
          genre: 'Pop',
          explicit: true,
          is_deleted: true,
        },
      ],
    );
    httpMock.expectOne('/api/admin/reviews').flush(
      overrides?.reviews ?? [
        {
          review_id: 900,
          user_id: 2,
          track_id: 500,
          rating: 5,
          text: 'Clássico absoluto!',
          likes_count: 15,
          is_deleted: false,
          author_name: 'Ouvinte Pro',
          track_title: 'Evidências',
          track_artist: 'Chitãozinho & Xororó',
        },
      ],
    );
  }

  it('starts unauthenticated without mock data and authenticates via POST /api/admin/login', () => {
    expect(service.isAuthenticated()).toBe(false);
    expect(service.plans().length).toBe(0);
    expect(service.usersWithPlans().length).toBe(0);
    expect(service.activeTracks().length).toBe(0);

    let authenticatedEmail = '';
    service.loginAdmin('admin@ribbit.app', 'secret123').subscribe((session) => {
      authenticatedEmail = session.email;
    });

    const loginReq = httpMock.expectOne('/api/admin/login');
    expect(loginReq.request.method).toBe('POST');
    loginReq.flush({
      access_token: 'admin-jwt-token',
      token_type: 'bearer',
      user: {
        user_id: 1,
        email: 'admin@ribbit.app',
        display_name: 'Admin Real',
        age: 30,
        plan_id: 1,
        is_admin: true,
      },
    });

    expect(authenticatedEmail).toBe('admin@ribbit.app');
    expect(service.isAuthenticated()).toBe(true);
    expect(readAdminAuthToken()).toBe('admin-jwt-token');

    flushHydration();

    expect(service.hasHydrated()).toBe(true);
    expect(service.executiveDashboard().totalUsers).toBe(42);
    expect(service.executiveDashboard().estimatedNetRevenue).toBe(228.9);
    expect(service.audienceReport().totalTracks).toBe(120);
    expect(service.blockedGenreRanking()[0]?.genre).toBe('Sertanejo');
    expect(service.usersWithPlans().length).toBe(2);
    expect(service.activeTracks().length).toBe(1);
    expect(service.blockedTracks().length).toBe(1);
    expect(service.topModerationReviews()[0]?.authorName).toBe('Ouvinte Pro');
  });

  it('surfaces backend authentication errors without falling back to local mocks', () => {
    let capturedError: unknown;
    service.loginAdmin('admin@ribbit.app', 'wrong-pass').subscribe({
      error: (err: unknown) => {
        capturedError = err;
      },
    });

    const loginReq = httpMock.expectOne('/api/admin/login');
    loginReq.flush(
      { error: 'AuthenticationRequiredError', message: 'Invalid credentials.' },
      { status: 401, statusText: 'Unauthorized' },
    );

    expect(service.isAuthenticated()).toBe(false);
    expect(capturedError).toBeInstanceOf(AdminDomainError);
    expect((capturedError as AdminDomainError).message).toBe('E-mail ou senha inválidos.');
  });

  it('drops restored session if admin JWT token is missing and clears session on 401 notification', () => {
    localStorage.setItem(
      'ribbit-admin-session',
      JSON.stringify({
        user_id: 1,
        email: 'admin@ribbit.app',
        display_name: 'Admin Local',
        is_admin: true,
      }),
    );

    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const restoredWithoutToken = TestBed.inject(AdminStateService);
    expect(restoredWithoutToken.isAuthenticated()).toBe(false);
    restoredWithoutToken.ngOnDestroy();

    writeAdminAuthToken('valid-token');
    localStorage.setItem(
      'ribbit-admin-session',
      JSON.stringify({
        user_id: 1,
        email: 'admin@ribbit.app',
        display_name: 'Admin Local',
        is_admin: true,
      }),
    );

    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const restoredWithToken = TestBed.inject(AdminStateService);
    const activeNotifier = TestBed.inject(AuthSessionNotifier);
    expect(restoredWithToken.isAuthenticated()).toBe(true);

    activeNotifier.notifyAdminUnauthorized();
    expect(restoredWithToken.isAuthenticated()).toBe(false);
    expect(localStorage.getItem('ribbit-admin-session')).toBeNull();
    restoredWithToken.ngOnDestroy();
  });

  it('registers new administrator via POST /api/admin/administrators and refreshes metrics', () => {
    service.hydrateFromBackend();
    flushHydration();

    let createdEmail = '';
    service
      .registerAdministrator({
        email: 'novo@usp.br',
        password: 'password123',
        display_name: 'Novo Admin',
        age: 29,
      })
      .subscribe((user) => {
        createdEmail = user.email;
      });

    const postReq = httpMock.expectOne('/api/admin/administrators');
    expect(postReq.request.method).toBe('POST');
    expect(postReq.request.body).toEqual({
      email: 'novo@usp.br',
      password: 'password123',
      display_name: 'Novo Admin',
      age: 29,
    });
    postReq.flush({
      user_id: 9,
      email: 'novo@usp.br',
      display_name: 'Novo Admin',
      age: 29,
      plan_id: 1,
      is_admin: true,
    });

    expect(createdEmail).toBe('novo@usp.br');
    expect(service.administrators().some((a) => a.userId === 9)).toBe(true);

    httpMock.expectOne('/api/admin/users').flush([]);
    httpMock.expectOne('/api/admin/dashboard').flush({
      total_users: 43,
      estimated_net_revenue: 228.9,
      users_by_plan: { Free: 32, Individual: 10, Família: 1 },
      revenue_by_plan: { Free: 0, Individual: 199.0, Família: 29.9 },
    });
    httpMock.expectOne('/api/admin/audience').flush({
      total_users: 43,
      total_tracks: 120,
      active_tracks: 115,
      blocked_genres: {},
    });
  });

  it('updates admin role via PUT /api/admin/administrators/{id} and prevents self-demotion', () => {
    service.loginAdmin('admin@ribbit.app', 'secret123').subscribe();
    httpMock.expectOne('/api/admin/login').flush({
      access_token: 'admin-jwt-token',
      token_type: 'bearer',
      user: {
        user_id: 1,
        email: 'admin@ribbit.app',
        display_name: 'Admin Real',
        age: 30,
        plan_id: 1,
        is_admin: true,
      },
    });
    flushHydration();

    let selfErr: unknown;
    service.updateAdminRole(1, false).subscribe({
      error: (err: unknown) => {
        selfErr = err;
      },
    });
    expect(selfErr).toBeInstanceOf(AdminDomainError);
    expect((selfErr as AdminDomainError).message).toContain('revogar o próprio acesso');

    service.promoteUserToAdmin(2).subscribe();
    const promoteReq = httpMock.expectOne('/api/admin/administrators/2');
    expect(promoteReq.request.method).toBe('PUT');
    expect(promoteReq.request.body).toEqual({ is_admin: true });
    promoteReq.flush({
      user_id: 2,
      email: 'listener@ribbit.app',
      display_name: 'Ouvinte Pro',
      age: 24,
      plan_id: 2,
      is_admin: true,
    });
    expect(service.administrators().some((a) => a.userId === 2)).toBe(true);
    expect(service.usersWithPlans().find((u) => u.userId === 2)?.isAdmin).toBe(true);
  });

  it('updates plans via PUT /api/admin/plans/{id} and refreshes dashboard metrics', () => {
    service.hydrateFromBackend();
    flushHydration();

    service
      .updatePlan(2, { new_name: 'Ribbit Pro+', new_price: 21.9, max_profiles: 2 })
      .subscribe();

    const planReq = httpMock.expectOne('/api/admin/plans/2');
    expect(planReq.request.method).toBe('PUT');
    expect(planReq.request.body).toEqual({
      new_name: 'Ribbit Pro+',
      new_price: 21.9,
      max_profiles: 2,
    });
    planReq.flush({ plan_id: 2, name: 'Ribbit Pro+', monthly_price: 21.9, max_profiles: 2 });

    httpMock.expectOne('/api/admin/dashboard').flush({
      total_users: 42,
      estimated_net_revenue: 248.9,
      users_by_plan: { Free: 31, 'Ribbit Pro+': 10, Família: 1 },
      revenue_by_plan: { Free: 0, 'Ribbit Pro+': 219.0, Família: 29.9 },
    });
    httpMock.expectOne('/api/admin/users').flush([]);

    expect(service.plans().find((p) => p.planId === 2)?.name).toBe('Ribbit Pro+');
    expect(service.executiveDashboard().estimatedNetRevenue).toBe(248.9);
  });

  it('handles track search, block/restore, explicit, genre, compact, sync, and review delete errors', () => {
    service.hydrateFromBackend();
    flushHydration();

    service.fetchCatalogTracksFromBackend('no-match').subscribe();
    const searchReq = httpMock.expectOne('/api/admin/tracks?limit=100&query=no-match');
    searchReq.flush([]);
    expect(service.activeTracks().length).toBe(0);

    service.fetchCatalogTracksFromBackend('').subscribe();
    httpMock.expectOne('/api/admin/tracks?limit=100').flush([
      {
        track_id: 500,
        title: 'Evidências',
        artist: 'Chitãozinho & Xororó',
        duration_seconds: 280,
        genre: 'Sertanejo',
        explicit: false,
        is_deleted: false,
      },
    ]);
    expect(service.activeTracks().length).toBe(1);

    service.setTrackBlocked(500, true).subscribe();
    const blockReq = httpMock.expectOne('/api/admin/tracks/500/block');
    expect(blockReq.request.method).toBe('PUT');
    blockReq.flush({ track_id: 500, blocked: true });
    httpMock.expectOne('/api/admin/audience').flush({
      total_users: 42,
      total_tracks: 120,
      active_tracks: 114,
      blocked_genres: {},
    });
    httpMock.expectOne('/api/admin/dashboard').flush({
      total_users: 42,
      estimated_net_revenue: 500,
      users_by_plan: {},
      revenue_by_plan: {},
    });
    expect(service.activeTracks().length).toBe(0);
    expect(service.blockedTracks().some((t) => t.trackId === 500)).toBe(true);

    let compactError: unknown;
    service.compactCatalog().subscribe({
      error: (err: unknown) => {
        compactError = err;
      },
    });
    httpMock
      .expectOne('/api/admin/catalog/compact')
      .flush(
        { error: 'ExternalServiceError', message: 'Catalog file storage is not configured.' },
        { status: 503, statusText: 'Service Unavailable' },
      );
    expect(compactError).toBeInstanceOf(AdminDomainError);
    expect((compactError as AdminDomainError).message).toBe(
      'Armazenamento do catálogo não configurado.',
    );

    let deleteReviewError: unknown;
    service.deleteReview(900).subscribe({
      error: (err: unknown) => {
        deleteReviewError = err;
      },
    });
    httpMock
      .expectOne('/api/admin/reviews/900')
      .flush(
        { error: 'EntityNotFoundError', message: 'Review with ID 900 not found.' },
        { status: 404, statusText: 'Not Found' },
      );
    expect(deleteReviewError).toBeInstanceOf(AdminDomainError);
    expect((deleteReviewError as AdminDomainError).message).toBe('Avaliação não encontrada.');
  });

  it('cancels in-flight hydration when logoutAdmin is called before requests settle', () => {
    service.loginAdmin('admin@ribbit.app', 'secret123').subscribe();
    httpMock.expectOne('/api/admin/login').flush({
      access_token: 'admin-jwt-token',
      token_type: 'bearer',
      user: {
        user_id: 1,
        email: 'admin@ribbit.app',
        display_name: 'Admin Real',
        age: 30,
        plan_id: 1,
        is_admin: true,
      },
    });

    const pendingPlans = httpMock.expectOne('/api/admin/plans');
    const pendingDashboard = httpMock.expectOne('/api/admin/dashboard');
    const pendingAudience = httpMock.expectOne('/api/admin/audience');
    const pendingUsers = httpMock.expectOne('/api/admin/users');
    const pendingAdmins = httpMock.expectOne('/api/admin/administrators');
    const pendingTracks = httpMock.expectOne('/api/admin/tracks?limit=100');
    const pendingBlocked = httpMock.expectOne('/api/admin/blocked-tracks');
    const pendingReviews = httpMock.expectOne('/api/admin/reviews');

    service.logoutAdmin();

    expect(pendingPlans.cancelled).toBe(true);
    expect(pendingDashboard.cancelled).toBe(true);
    expect(pendingAudience.cancelled).toBe(true);
    expect(pendingUsers.cancelled).toBe(true);
    expect(pendingAdmins.cancelled).toBe(true);
    expect(pendingTracks.cancelled).toBe(true);
    expect(pendingBlocked.cancelled).toBe(true);
    expect(pendingReviews.cancelled).toBe(true);
    expect(service.isAuthenticated()).toBe(false);
    expect(service.hasHydrated()).toBe(false);
    expect(service.isLoading()).toBe(false);
  });

  it('loads admin catalog with sortBy/minDislikes and normalizes track metrics', () => {
    service
      .loadAdminCatalog({
        query: 'Rock',
        sortBy: 'dislikes_desc',
        minDislikes: 2,
      })
      .subscribe((tracks) => {
        expect(tracks.length).toBe(1);
        expect(tracks[0]?.dislikesCount).toBe(5);
        expect(tracks[0]?.likesCount).toBe(0);
      });

    const req = httpMock.expectOne(
      '/api/admin/tracks?limit=100&query=Rock&sort_by=dislikes_desc&min_dislikes=2',
    );
    expect(req.request.method).toBe('GET');
    req.flush([
      {
        track_id: 12,
        title: 'Heavy Riff',
        artist: 'Band',
        duration_seconds: 220,
        genre: 'Rock',
        explicit: false,
        is_deleted: false,
        dislikes_count: 5,
      },
    ]);
  });

  it('loads global admin access history with optional userId and onlyDeleted filters', () => {
    service.loadAccessHistory({ userId: 4, onlyDeleted: true, limit: 50 });

    const req = httpMock.expectOne(
      (r) =>
        r.url === '/api/admin/access-history' &&
        r.params.get('user_id') === '4' &&
        r.params.get('only_deleted') === 'true' &&
        r.params.get('limit') === '50',
    );
    expect(req.request.method).toBe('GET');
    req.flush([
      {
        access_id: 9,
        user_id: 4,
        user_display_name: 'Usuário Demo',
        user_email: 'usuario@ribbit.example.com',
        track_id: 593,
        track_title: 'Faixa Removida',
        track_artist: 'Ribbit Archive',
        track_genre: 'Pop',
        track_is_deleted: true,
        source: 'play',
        accessed_at: '2026-02-01T10:12:00+00:00',
      },
    ]);

    expect(service.accessHistory().length).toBe(1);
    expect(service.accessHistory()[0]?.trackIsDeleted).toBe(true);
  });

  it('computes plan revenuePercent against gross_revenue even when net revenue is negative, and updates costs', () => {
    service.hydrateFromBackend();
    httpMock.expectOne('/api/admin/plans').flush([
      { plan_id: 1, name: 'Free', monthly_price: 0, max_profiles: 1 },
      { plan_id: 2, name: 'Individual', monthly_price: 20, max_profiles: 1 },
      { plan_id: 3, name: 'Família', monthly_price: 30, max_profiles: 6 },
    ]);
    httpMock.expectOne('/api/admin/dashboard').flush({
      total_users: 4,
      estimated_net_revenue: -50.0,
      gross_revenue: 50.0,
      content_cost: 40.0,
      infrastructure_cost: 60.0,
      total_costs: 100.0,
      users_by_plan: { Free: 2, Individual: 1, Família: 1 },
      revenue_by_plan: { Free: 0, Individual: 20, Família: 30 },
    });
    httpMock.expectOne('/api/admin/audience').flush({
      total_users: 4,
      total_tracks: 10,
      active_tracks: 9,
      blocked_genres: {},
      total_accesses: 12,
      accesses_by_track: [
        { track_id: 1, title: 'Hit', artist: 'A', is_deleted: false, access_count: 8 },
      ],
      accesses_by_genre: [
        { genre: 'Pop', access_count: 8 },
        { genre: 'Rock', access_count: 4 },
      ],
    });
    httpMock.expectOne('/api/admin/users').flush([]);
    httpMock.expectOne('/api/admin/administrators').flush([]);
    httpMock.expectOne('/api/admin/tracks?limit=100').flush([]);
    httpMock.expectOne('/api/admin/blocked-tracks').flush([]);
    httpMock.expectOne('/api/admin/reviews').flush([]);

    const breakdown = service.planBreakdown();
    const indiv = breakdown.find((p) => p.planName === 'Individual');
    const fam = breakdown.find((p) => p.planName === 'Família');
    expect(indiv?.revenuePercent).toBe(40);
    expect(fam?.revenuePercent).toBe(60);
    expect(service.topAccessedTracks()[0]?.percent).toBe(100);
    expect(service.accessesByGenreRanking()[1]?.percent).toBe(50);

    service
      .updatePlatformCosts({
        content_cost_per_track: 0.05,
        infrastructure_fixed_cost: 12,
        infrastructure_cost_per_user: 0.5,
      })
      .subscribe();

    const putReq = httpMock.expectOne('/api/admin/costs');
    expect(putReq.request.method).toBe('PUT');
    putReq.flush({
      content_cost_per_track: 0.05,
      infrastructure_fixed_cost: 12,
      infrastructure_cost_per_user: 0.5,
    });
    httpMock.expectOne('/api/admin/dashboard').flush({
      total_users: 4,
      estimated_net_revenue: 35.5,
      gross_revenue: 50.0,
      users_by_plan: { Free: 2, Individual: 1, Família: 1 },
      revenue_by_plan: { Free: 0, Individual: 20, Família: 30 },
    });
    expect(service.executiveDashboard().estimatedNetRevenue).toBe(35.5);
  });

  it('manages toast notifications, logout, and catalog sync/compact/track mutations', () => {
    service.notify('Alerta Admin');
    expect(service.toastMessage()).toBe('Alerta Admin');
    service.clearToast();
    expect(service.toastMessage()).toBe('');

    service.compactCatalog().subscribe();
    httpMock.expectOne('/api/admin/catalog/compact').flush({ message: 'Compacted' });

    service.syncCatalog(true).subscribe();
    httpMock
      .expectOne('/api/admin/catalog/sync?force=true')
      .flush({ version: 2, tracks_synced: 10 });

    service
      .createTrack({
        title: 'New Track',
        artist: 'New Artist',
        genre: 'Pop',
        duration_seconds: 180,
        explicit: false,
      })
      .subscribe();
    httpMock.expectOne('/api/admin/tracks').flush({
      track_id: 500,
      title: 'New Track',
      artist: 'New Artist',
      genre: 'Pop',
      duration_seconds: 180,
      explicit: false,
      is_deleted: false,
    });
    httpMock
      .match((r) => r.url === '/api/admin/audience')
      .forEach((r) => {
        r.flush({ total_users: 1, total_tracks: 1, active_tracks: 1, blocked_genres: {} });
      });
    httpMock
      .match((r) => r.url === '/api/admin/dashboard')
      .forEach((r) => {
        r.flush({
          total_users: 1,
          estimated_net_revenue: 0,
          users_by_plan: {},
          revenue_by_plan: {},
        });
      });

    service.setTrackExplicit(500, true).subscribe();
    httpMock.expectOne('/api/admin/tracks/500/explicit').flush({ track_id: 500, explicit: true });

    service.updateTrackGenre(500, 'Indie').subscribe();
    httpMock.expectOne('/api/admin/tracks/500/genre').flush({ track_id: 500, genre: 'Indie' });

    service.setTrackBlocked(500, true).subscribe();
    httpMock.expectOne('/api/admin/tracks/500/block').flush({ track_id: 500, blocked: true });
    httpMock
      .match((r) => r.url === '/api/admin/audience')
      .forEach((r) => {
        r.flush({ total_users: 1, total_tracks: 1, active_tracks: 0, blocked_genres: {} });
      });
    httpMock
      .match((r) => r.url === '/api/admin/dashboard')
      .forEach((r) => {
        r.flush({
          total_users: 1,
          estimated_net_revenue: 0,
          users_by_plan: {},
          revenue_by_plan: {},
        });
      });

    service.deleteReview(1).subscribe();
    httpMock.expectOne('/api/admin/reviews/1').flush({ success: true, message: 'ok' });

    service.promoteUserToAdmin(20).subscribe();
    httpMock.expectOne('/api/admin/administrators/20').flush({
      user_id: 20,
      email: 'p@ribbit.app',
      display_name: 'Promoted',
      plan_id: 1,
      is_admin: true,
    });

    service.loadAccessHistory();
    httpMock
      .expectOne('/api/admin/access-history?limit=100')
      .flush({ detail: 'Err' }, { status: 500, statusText: 'Err' });

    service
      .updatePlatformCosts({
        content_cost_per_track: 0.1,
        infrastructure_fixed_cost: 10,
        infrastructure_cost_per_user: 1,
      })
      .subscribe({ error: () => undefined });
    httpMock
      .expectOne('/api/admin/costs')
      .flush({ detail: 'Err' }, { status: 400, statusText: 'Bad' });

    service.logoutAdmin();
    expect(service.isAuthenticated()).toBe(false);
  });

  it('restores camelCase sessions and rejects invalid legacy or malformed JSON sessions', () => {
    writeAdminAuthToken('valid-token');
    localStorage.setItem(
      'ribbit-admin-session',
      JSON.stringify({
        userId: 7,
        email: 'camel@ribbit.app',
        displayName: 'Camel Admin',
        isAdmin: true,
      }),
    );
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const camelService = TestBed.inject(AdminStateService);
    expect(camelService.isAuthenticated()).toBe(true);
    expect(camelService.currentAdmin()?.userId).toBe(7);
    camelService.ngOnDestroy();

    localStorage.setItem(
      'ribbit-admin-session',
      JSON.stringify({
        user_id: 7,
        email: 'legacy@ribbit.app',
        display_name: 'Legacy',
        is_admin: false,
      }),
    );
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const invalidLegacyService = TestBed.inject(AdminStateService);
    expect(invalidLegacyService.isAuthenticated()).toBe(false);
    invalidLegacyService.ngOnDestroy();

    localStorage.setItem('ribbit-admin-session', '{broken-json');
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const malformedService = TestBed.inject(AdminStateService);
    expect(malformedService.isAuthenticated()).toBe(false);
    malformedService.ngOnDestroy();
  });

  it('rejects non-admin login responses and maps 403/409 errors to AdminDomainError', () => {
    let nonAdminErr: unknown;
    service.loginAdmin('user@ribbit.app', 'secret123').subscribe({
      error: (err: unknown) => {
        nonAdminErr = err;
      },
    });
    httpMock.expectOne('/api/admin/login').flush({
      access_token: 'user-jwt',
      token_type: 'bearer',
      user: {
        user_id: 2,
        email: 'user@ribbit.app',
        display_name: 'Listener',
        age: 22,
        plan_id: 1,
        is_admin: false,
      },
    });
    expect(nonAdminErr).toBeInstanceOf(AdminDomainError);
    expect((nonAdminErr as AdminDomainError).code).toBe('FORBIDDEN');

    let forbiddenErr: unknown;
    service.loginAdmin('user@ribbit.app', 'secret123').subscribe({
      error: (err: unknown) => {
        forbiddenErr = err;
      },
    });
    httpMock
      .expectOne('/api/admin/login')
      .flush({ detail: 'Forbidden' }, { status: 403, statusText: 'Forbidden' });
    expect(forbiddenErr).toBeInstanceOf(AdminDomainError);
    expect((forbiddenErr as AdminDomainError).code).toBe('FORBIDDEN');

    let conflictErr: unknown;
    service
      .registerAdministrator({
        email: 'dup@ribbit.app',
        password: 'password123',
        display_name: 'Dup Admin',
        age: 30,
      })
      .subscribe({
        error: (err: unknown) => {
          conflictErr = err;
        },
      });
    httpMock
      .expectOne('/api/admin/administrators')
      .flush({ detail: 'Conflict' }, { status: 409, statusText: 'Conflict' });
    expect(conflictErr).toBeInstanceOf(AdminDomainError);
    expect((conflictErr as AdminDomainError).code).toBe('DUPLICATE');
  });

  it('validates administrator, plan, genre, and platform cost inputs on the client', () => {
    const captureError = (
      obs: ReturnType<AdminStateService['updateTrackGenre']>,
    ): AdminDomainError => {
      let captured: unknown;
      obs.subscribe({
        error: (err: unknown) => {
          captured = err;
        },
      });
      expect(captured).toBeInstanceOf(AdminDomainError);
      return captured as AdminDomainError;
    };

    let regErr: unknown;
    service
      .registerAdministrator({ email: 'bad', password: 'password123', display_name: 'Ab', age: 25 })
      .subscribe({ error: (err: unknown) => (regErr = err) });
    expect((regErr as AdminDomainError).message).toContain('e-mail válido');

    service
      .registerAdministrator({
        email: 'ok@ribbit.app',
        password: 'password123',
        display_name: 'A',
        age: 25,
      })
      .subscribe({ error: (err: unknown) => (regErr = err) });
    expect((regErr as AdminDomainError).message).toContain('entre 2 e 50');

    service
      .registerAdministrator({
        email: 'ok@ribbit.app',
        password: '123',
        display_name: 'Valid Name',
        age: 25,
      })
      .subscribe({ error: (err: unknown) => (regErr = err) });
    expect((regErr as AdminDomainError).message).toContain('ao menos 6 caracteres');

    service
      .registerAdministrator({
        email: 'ok@ribbit.app',
        password: 'password123',
        display_name: 'Valid Name',
        age: 17,
      })
      .subscribe({ error: (err: unknown) => (regErr = err) });
    expect((regErr as AdminDomainError).message).toContain('18 anos');

    service.hydrateFromBackend();
    flushHydration();

    let planErr: unknown;
    service.updatePlan(999, { new_name: 'Ghost' }).subscribe({
      error: (err: unknown) => (planErr = err),
    });
    expect((planErr as AdminDomainError).code).toBe('NOT_FOUND');

    service.updatePlan(2, { new_name: '   ' }).subscribe({
      error: (err: unknown) => (planErr = err),
    });
    expect((planErr as AdminDomainError).message).toContain('obrigatório');

    service.updatePlan(2, { new_name: 'Família' }).subscribe({
      error: (err: unknown) => (planErr = err),
    });
    expect((planErr as AdminDomainError).code).toBe('DUPLICATE');

    service.updatePlan(2, { new_price: -5 }).subscribe({
      error: (err: unknown) => (planErr = err),
    });
    expect((planErr as AdminDomainError).message).toContain('negativo');

    service.updatePlan(2, { max_profiles: 0 }).subscribe({
      error: (err: unknown) => (planErr = err),
    });
    expect((planErr as AdminDomainError).message).toContain('pelo menos 1');

    expect(captureError(service.updateTrackGenre(500, '   ')).message).toContain('obrigatório');

    let costErr: unknown;
    service
      .updatePlatformCosts({
        content_cost_per_track: -1,
        infrastructure_fixed_cost: 0,
        infrastructure_cost_per_user: 0,
      })
      .subscribe({ error: (err: unknown) => (costErr = err) });
    expect((costErr as AdminDomainError).message).toContain('negativos');
  });

  it('maps HTTP errors across catalog, external search, track creation, genre update, and sync', () => {
    const captureHttpError = (
      obs: { subscribe: (handlers: { error: (err: unknown) => void }) => void },
      url: string,
      status: number,
    ): AdminDomainError => {
      let captured: unknown;
      obs.subscribe({ error: (err: unknown) => (captured = err) });
      httpMock.expectOne(url).flush({ detail: 'Err' }, { status, statusText: 'Err' });
      expect(captured).toBeInstanceOf(AdminDomainError);
      return captured as AdminDomainError;
    };

    captureHttpError(
      service.loadAdminCatalog({ query: 'err' }),
      '/api/admin/tracks?limit=100&query=err',
      500,
    );
    captureHttpError(
      service.searchExternalTracks('t', 'a'),
      '/api/admin/tracks/external-search?limit=10&title=t&artist=a',
      502,
    );
    captureHttpError(
      service.createTrack({
        title: 'Fail',
        artist: 'Artist',
        genre: 'Pop',
        duration_seconds: 120,
        explicit: false,
      }),
      '/api/admin/tracks',
      400,
    );
    captureHttpError(service.updateTrackGenre(500, 'Jazz'), '/api/admin/tracks/500/genre', 404);
    captureHttpError(service.syncCatalog(), '/api/admin/catalog/sync?force=false', 503);
  });

  it('sorts topModerationReviews, refreshes tracks on syncCatalog(synced:true), restores blocked tracks, and auto-clears toast after 3400ms', () => {
    vi.useFakeTimers();
    try {
      service.hydrateFromBackend();
      flushHydration({
        reviews: [
          {
            review_id: 1,
            user_id: 2,
            track_id: 500,
            rating: 4,
            text: 'Low likes',
            likes_count: 5,
            is_deleted: false,
            author_name: 'A',
            track_title: 'T',
            track_artist: 'X',
          },
          {
            review_id: 2,
            user_id: 2,
            track_id: 500,
            rating: 5,
            text: 'High likes',
            likes_count: 30,
            is_deleted: false,
            author_name: 'B',
            track_title: 'T',
            track_artist: 'X',
          },
          {
            review_id: 3,
            user_id: 2,
            track_id: 500,
            rating: 1,
            text: 'Deleted',
            likes_count: 99,
            is_deleted: true,
            author_name: 'C',
            track_title: 'T',
            track_artist: 'X',
          },
        ],
      });

      const top = service.topModerationReviews();
      expect(top.map((r) => r.reviewId)).toEqual([2, 1]);

      service.setTrackBlocked(501, false).subscribe();
      httpMock.expectOne('/api/admin/tracks/501/block').flush({ track_id: 501, blocked: false });
      httpMock.expectOne('/api/admin/audience').flush({
        total_users: 42,
        total_tracks: 120,
        active_tracks: 116,
        blocked_genres: {},
      });
      httpMock.expectOne('/api/admin/dashboard').flush({
        total_users: 42,
        estimated_net_revenue: 228.9,
        users_by_plan: {},
        revenue_by_plan: {},
      });
      expect(service.blockedTracks().some((t) => t.trackId === 501)).toBe(false);
      expect(service.activeTracks().find((t) => t.trackId === 501)?.isDeleted).toBe(false);

      service.syncCatalog(false).subscribe();
      httpMock.expectOne('/api/admin/catalog/sync?force=false').flush({
        synced: true,
        version: 12,
        message: 'Sincronizado',
      });
      httpMock.expectOne('/api/admin/tracks?limit=100').flush([]);
      httpMock.expectOne('/api/admin/blocked-tracks').flush([]);
      httpMock.expectOne('/api/admin/audience').flush({
        total_users: 42,
        total_tracks: 0,
        active_tracks: 0,
        blocked_genres: {},
      });
      expect(service.activeTracks().length).toBe(0);
      expect(service.lastCatalogQuery()).toBe('');

      service.notify('Temporário');
      expect(service.toastMessage()).toBe('Temporário');
      vi.advanceTimersByTime(3400);
      expect(service.toastMessage()).toBe('');
    } finally {
      vi.useRealTimers();
    }
  });
});
