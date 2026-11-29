import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ProfileComponent } from './profile.component';
import { authInterceptor } from '../../core/auth.interceptor';
import { writeAuthToken } from '../../core/auth-token.storage';
import { RibbitStateService } from '../../core/ribbit-state.service';
import { SongService } from '../../core/song.service';

describe('ProfileComponent', () => {
  let component: ProfileComponent;
  let state: RibbitStateService;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    state = TestBed.inject(RibbitStateService);
    component = TestBed.runInInjectionContext(() => new ProfileComponent());
  });

  it('should switch between like, love, reject, and history tabs', () => {
    expect(component['selectedTab']()).toBe('like');
    component['selectTab']('love');
    expect(component['selectedTab']()).toBe('love');
    component['selectTab']('history');
    expect(component['selectedTab']()).toBe('history');
    expect(component['activeTabLabel']()).toBe('Histórico de acessos');
  });

  it('should calculate real counts from state collections', () => {
    expect(component['likeCount']()).toBe(0);
    state.decide('love');
    expect(component['likeCount']()).toBe(1);
    expect(component['loveCount']()).toBe(1);
    state.decide('reject');
    expect(component['rejectCount']()).toBe(1);
  });

  it('should cancel subscription to free plan', () => {
    state.setPlan('Individual');
    expect(state.currentPlan()).toBe('Individual');

    component['cancelSubscription']();
    expect(state.currentPlan()).toBe('Free');
    expect(state.toast()).toContain('cancelada');
  });

  it('should set page to settings on goToSettings', () => {
    component['goToSettings']();
    expect(state.activePage()).toBe('settings');
  });

  it('should stack profile account management, collections toolbar, and dashboard columns on mobile', () => {
    const globalStyles = readFileSync(resolve(__dirname, '../../../styles.css'), 'utf8');

    expect(globalStyles).toMatch(
      /@media\s*\(max-width:\s*768px\)[\s\S]*\.account-management\s*\{[^}]*flex-direction:\s*column/,
    );
    expect(globalStyles).toMatch(
      /@media\s*\(max-width:\s*768px\)[\s\S]*\.collection-toolbar\s*\{[^}]*flex-direction:\s*column/,
    );
    expect(globalStyles).toMatch(
      /@media\s*\(max-width:\s*768px\)[\s\S]*\.dashboard-columns\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)/,
    );
  });

  it('should render profile quick-link pills without trailing icons', () => {
    const template = readFileSync(resolve(__dirname, './profile.component.html'), 'utf8');
    const tagsSection = template.match(/<div class="preferences-tags">[\s\S]*?<\/div>/)?.[0] ?? '';

    expect(tagsSection).toContain('Dashboard anual');
    expect(tagsSection).not.toContain('<app-icon');
  });

  it('should list only the authenticated user reviews in userReviews()', () => {
    const songService = TestBed.inject(SongService);
    const reviewsSignal = (
      songService as unknown as {
        reviewsSignal: { set: (items: readonly Record<string, unknown>[]) => void };
      }
    ).reviewsSignal;
    state.userId.set(7);
    reviewsSignal.set([
      {
        id: 1,
        userId: 7,
        author: 'Meu Usuário',
        initials: 'MU',
        text: 'Excelente faixa!',
        likes: 3,
        rating: 5,
        age: 'agora',
        date: 100,
      },
      {
        id: 2,
        userId: 99,
        author: 'Outro Usuário',
        initials: 'OU',
        text: 'Curti bastante.',
        likes: 1,
        rating: 4,
        age: 'ontem',
        date: 90,
      },
    ]);

    expect(component['userReviews']().length).toBe(1);
    expect(component['userReviews']()[0]?.id).toBe(1);
    expect(component['userReviews']()[0]?.rating).toBe(5);
  });

  it('reloads user reviews immediately when deleteReview succeeds', () => {
    writeAuthToken('jwt-profile-token');
    const httpMock = TestBed.inject(HttpTestingController);
    const state = TestBed.inject(RibbitStateService);
    const refreshSpy = vi.spyOn(state, 'refreshCatalogAndFeed').mockImplementation(() => undefined);

    component['deleteReview']({
      id: 77,
      author: 'Eu',
      initials: 'EU',
      text: 'Teste',
      likes: 0,
      age: 'agora',
      date: 100,
    });

    const delReq = httpMock.expectOne('/api/reviews/77');
    expect(delReq.request.method).toBe('DELETE');
    delReq.flush({ success: true });

    const meReq = httpMock.expectOne('/api/reviews/me?limit=50');
    expect(meReq.request.method).toBe('GET');
    meReq.flush([]);

    expect(refreshSpy).toHaveBeenCalledOnce();
    localStorage.clear();
  });

  it('derives deduplicated historySongs from state.accessHistory and toggles historyExpanded', () => {
    state.accessHistory.set(
      Array.from({ length: 8 }, (_, idx) => ({
        access_id: idx + 1,
        user_id: 1,
        track_id: idx === 7 ? 1 : idx + 1,
        track_title: `Faixa ${idx + 1}`,
        track_artist: 'Artista Teste',
        track_genre: 'Pop',
        track_album: 'Álbum',
        track_duration_seconds: 180,
        track_cover_url: null,
        track_preview_url: null,
        track_explicit: false,
        track_is_deleted: false,
        source: 'play',
        accessed_at: '2026-11-21T12:00:00Z',
      })),
    );

    component['selectTab']('history');
    expect(component['historyCount']()).toBe(7);
    expect(component['activeTabItems']().length).toBe(6);

    component['toggleHistory']();
    expect(component['historyExpanded']()).toBe(true);
    expect(component['activeTabItems']().length).toBe(7);

    const template = readFileSync(resolve(__dirname, './profile.component.html'), 'utf8');
    expect(template).toContain('Histórico');
    expect(template).toContain('Ouvido');
  });

  it('navigates across profile subpages, plays songs, opens modals, and logs out', () => {
    const song = {
      trackId: 5,
      title: 'Neon',
      artist: 'Lumen',
      genre: 'Synth',
      time: '3:10',
      image: '',
      album: 'Glow',
      year: '2024',
      match: 91,
      previewUrl: 'https://example.com/neon.mp3',
    };

    expect(component['formatCappedCount'](10)).toBe('10');
    component['openSongDetails'](song);
    expect(state.activeModal()).toBe('details');
    state.setModal(null);

    component['playSong'](song);
    expect(component['isSongPlaying'](song)).toBe(true);
    component['playSong'](song);
    expect(component['isSongPlaying'](song)).toBe(false);

    component['goToPlans']();
    expect(state.activePage()).toBe('plans');
    component['goToDashboard']();
    expect(state.activePage()).toBe('dashboard');
    component['goToSettings']();
    expect(state.activePage()).toBe('settings');
    component['goToFamily']();
    expect(state.activePage()).toBe('family');
    component['openTutorial']();
    expect(state.activeModal()).toBe('onboarding');
    component['openDeleteModal']();
    expect(state.activeModal()).toBe('delete');
    component['viewFullCollection']();
    component['logout']();
    expect(state.authView()).toBe('login');
  });

  it('caps activeTabItems() at 6 items for like, love, and reject tabs', () => {
    const makeSongs = (prefix: string) =>
      Array.from({ length: 8 }, (_, idx) => ({
        trackId: idx + 1,
        title: `${prefix} ${idx + 1}`,
        artist: 'Artista',
        genre: 'Pop',
        time: '3:00',
        image: '',
        album: 'Álbum',
        year: '2025',
        match: 80,
      }));

    state.likedSongs.set(makeSongs('Like'));
    state.lovedSongs.set(makeSongs('Love'));
    state.rejectedSongs.set(makeSongs('Reject'));

    component['selectTab']('like');
    expect(component['activeTabItems']().length).toBe(6);

    component['selectTab']('love');
    expect(component['activeTabItems']().length).toBe(6);

    component['selectTab']('reject');
    expect(component['activeTabItems']().length).toBe(6);
  });

  it('returns primary userReviews() when populated and falls back to author name match when empty', () => {
    const songService = TestBed.inject(SongService);
    const userReviewsSignal = (
      songService as unknown as {
        userReviewsSignal: { set: (items: readonly Record<string, unknown>[]) => void };
      }
    ).userReviewsSignal;
    const reviewsSignal = (
      songService as unknown as {
        reviewsSignal: { set: (items: readonly Record<string, unknown>[]) => void };
      }
    ).reviewsSignal;

    userReviewsSignal.set([
      {
        id: 10,
        author: 'Primary Author',
        initials: 'PA',
        text: 'Minha review direta',
        likes: 2,
        age: 'agora',
        date: 200,
      },
    ]);
    expect(component['userReviews']().length).toBe(1);
    expect(component['userReviews']()[0]?.id).toBe(10);

    userReviewsSignal.set([]);
    state.userId.set(null);
    state.setUserName('  Maria Clara  ');
    reviewsSignal.set([
      {
        id: 11,
        author: 'maria clara',
        initials: 'MC',
        text: 'Fallback por nome',
        likes: 1,
        age: 'hoje',
        date: 150,
      },
      {
        id: 12,
        author: 'Outra Pessoa',
        initials: 'OP',
        text: 'Não deve aparecer',
        likes: 0,
        age: 'hoje',
        date: 140,
      },
    ]);

    expect(component['userReviews']().length).toBe(1);
    expect(component['userReviews']()[0]?.id).toBe(11);
  });

  it('skips hydration when unauthenticated and handles loadUserReviews error on authenticated ngOnInit()', () => {
    const httpMock = TestBed.inject(HttpTestingController);
    const refreshCatalogSpy = vi
      .spyOn(state, 'refreshCatalogAndFeed')
      .mockImplementation(() => undefined);
    const refreshHistorySpy = vi
      .spyOn(state, 'refreshAccessHistory')
      .mockImplementation(() => undefined);

    localStorage.clear();
    component.ngOnInit();
    expect(refreshCatalogSpy).not.toHaveBeenCalled();
    expect(refreshHistorySpy).not.toHaveBeenCalled();
    httpMock.expectNone('/api/reviews/me?limit=50');

    writeAuthToken('jwt-profile-token');
    component.ngOnInit();
    expect(refreshCatalogSpy).toHaveBeenCalledOnce();
    expect(refreshHistorySpy).toHaveBeenCalledOnce();

    const meReq = httpMock.expectOne('/api/reviews/me?limit=50');
    expect(meReq.request.method).toBe('GET');
    meReq.flush({ detail: 'Server Error' }, { status: 500, statusText: 'Server Error' });
    httpMock.verify();
  });

  it('notifies translated error when deleteReview() fails with HTTP 500', () => {
    writeAuthToken('jwt-profile-token');
    const httpMock = TestBed.inject(HttpTestingController);

    component['deleteReview']({
      id: 77,
      author: 'Eu',
      initials: 'EU',
      text: 'Teste',
      likes: 0,
      age: 'agora',
      date: 100,
    });

    const delReq = httpMock.expectOne('/api/reviews/77');
    expect(delReq.request.method).toBe('DELETE');
    delReq.flush({ detail: 'Internal Server Error' }, { status: 500, statusText: 'Server Error' });

    expect(state.toast()).toBeTruthy();
    httpMock.verify();
  });
});
