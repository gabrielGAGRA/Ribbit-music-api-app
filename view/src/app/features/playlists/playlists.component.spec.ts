import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { NO_ERRORS_SCHEMA } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { PlaylistsComponent } from './playlists.component';
import { AudioPlayerService } from '../../core/audio-player.service';
import { authInterceptor } from '../../core/auth.interceptor';
import { writeAuthToken } from '../../core/auth-token.storage';
import { RibbitStateService } from '../../core/ribbit-state.service';

describe('PlaylistsComponent', () => {
  let component: PlaylistsComponent;
  let state: RibbitStateService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    state = TestBed.inject(RibbitStateService);
    httpMock = TestBed.inject(HttpTestingController);
    component = TestBed.runInInjectionContext(() => new PlaylistsComponent());
  });

  it('should trigger modal to create playlist', () => {
    component['openCreateModal']();
    expect(state.activeModal()).toBe('playlist');
  });

  it('should toggle swipe mode and handle deck candidates', () => {
    state.songs.set([
      {
        trackId: 1,
        title: 'Bloom',
        artist: 'Odesza',
        genre: 'Electronic',
        time: '3:15',
        image: '',
        album: 'In Return',
        year: '2014',
        match: 95,
      },
    ]);
    expect(component['isSwipeMode']()).toBe(false);
    component['toggleSwipeMode']();
    expect(component['isSwipeMode']()).toBe(true);
    expect(component['deckCandidates']().length).toBeGreaterThan(0);
  });

  it('should open and close dedicated playlist view', () => {
    expect(component['selectedPlaylist']()).toBeNull();
    component['openPlaylistView']('Dias de sol');
    expect(component['selectedPlaylist']()?.name).toBe('Dias de sol');

    component['closePlaylistView']();
    expect(component['selectedPlaylist']()).toBeNull();
  });

  it('should trigger spotify export via POST /api/playlists/{id}/export-spotify', () => {
    writeAuthToken('jwt-token');
    state.spotifyId.set('spotify_user_test');
    component['openPlaylistView']({
      id: '10',
      playlistId: 10,
      name: 'Dias de sol',
      count: 1,
      duration: '4 min',
      songs: [],
    });
    const fetchReq = httpMock.expectOne('/api/playlists/10');
    fetchReq.flush({
      playlist_id: 10,
      user_id: 1,
      name: 'Dias de sol',
      description: null,
      max_duration_seconds: 1800,
      is_exported: false,
      spotify_playlist_id: null,
      total_duration_seconds: 0,
      tracks: [],
    });

    component['exportCurrentToSpotify']();
    expect(component['isExportingSpotify']()).toBe(true);

    const exportReq = httpMock.expectOne('/api/playlists/10/export-spotify');
    expect(exportReq.request.method).toBe('POST');
    exportReq.flush({
      playlist_id: 10,
      user_id: 1,
      name: 'Dias de sol',
      description: null,
      max_duration_seconds: 1800,
      is_exported: true,
      spotify_playlist_id: 'sp_10',
      total_duration_seconds: 0,
      tracks: [],
    });
    expect(component['isExportingSpotify']()).toBe(false);
    expect(state.toast()).toContain('Spotify');
  });

  it('prompts spotify connection modal when unlinked user tries to export playlist', () => {
    writeAuthToken('jwt-token');
    state.spotifyId.set(null);
    component['openPlaylistView']({
      id: '10',
      playlistId: 10,
      name: 'Dias de sol',
      count: 1,
      duration: '4 min',
      songs: [],
    });
    httpMock.expectOne('/api/playlists/10').flush({
      playlist_id: 10,
      user_id: 1,
      name: 'Dias de sol',
      description: null,
      max_duration_seconds: 1800,
      is_exported: false,
      spotify_playlist_id: null,
      total_duration_seconds: 0,
      tracks: [],
    });

    component['exportCurrentToSpotify']();
    expect(component['isExportingSpotify']()).toBe(false);
    expect(state.activeModal()).toBe('spotify-connect');
    expect(state.spotifyPromptReason()).toContain('Conecte sua conta do Spotify');
    httpMock.expectNone('/api/playlists/10/export-spotify');
  });

  it('allows non-premium spotify users to export playlist without error', () => {
    writeAuthToken('jwt-token');
    state.spotifyId.set('spotify_free_user');
    state.spotifyPremium.set(false);
    component['openPlaylistView']({
      id: '10',
      playlistId: 10,
      name: 'Dias de sol',
      count: 1,
      duration: '4 min',
      songs: [],
    });
    httpMock.expectOne('/api/playlists/10').flush({
      playlist_id: 10,
      user_id: 1,
      name: 'Dias de sol',
      description: null,
      max_duration_seconds: 1800,
      is_exported: false,
      spotify_playlist_id: null,
      total_duration_seconds: 0,
      tracks: [],
    });

    component['exportCurrentToSpotify']();
    const exportReq = httpMock.expectOne('/api/playlists/10/export-spotify');
    exportReq.flush({
      playlist_id: 10,
      user_id: 1,
      name: 'Dias de sol',
      description: null,
      max_duration_seconds: 1800,
      is_exported: true,
      spotify_playlist_id: 'sp_free_10',
      total_duration_seconds: 0,
      tracks: [],
    });
    expect(component['isExportingSpotify']()).toBe(false);
    expect(state.toast()).toContain('Spotify');
  });

  it('prompts spotify connection modal when export API returns SpotifyConnectionRequiredError', () => {
    writeAuthToken('jwt-token');
    state.spotifyId.set('spotify_stale_user');
    component['openPlaylistView']({
      id: '10',
      playlistId: 10,
      name: 'Dias de sol',
      count: 1,
      duration: '4 min',
      songs: [],
    });
    httpMock.expectOne('/api/playlists/10').flush({
      playlist_id: 10,
      user_id: 1,
      name: 'Dias de sol',
      description: null,
      max_duration_seconds: 1800,
      is_exported: false,
      spotify_playlist_id: null,
      total_duration_seconds: 0,
      tracks: [],
    });

    component['exportCurrentToSpotify']();
    const exportReq = httpMock.expectOne('/api/playlists/10/export-spotify');
    exportReq.flush(
      {
        error: 'SpotifyConnectionRequiredError',
        message: 'Conecte sua conta do Spotify para exportar playlists.',
        details: { rule_name: 'spotify_connection_required' },
      },
      { status: 403, statusText: 'Forbidden' },
    );
    expect(component['isExportingSpotify']()).toBe(false);
    expect(state.activeModal()).toBe('spotify-connect');
    expect(state.spotifyPromptReason()).toBe(
      'Conecte sua conta do Spotify para exportar playlists.',
    );
  });

  it('should allow vertical page scroll on playlist swipe card and stack playlist grid on mobile', () => {
    const globalStyles = readFileSync(resolve(__dirname, '../../../styles.css'), 'utf8');
    const componentStyles = readFileSync(resolve(__dirname, './playlists.component.css'), 'utf8');

    expect(componentStyles).toMatch(/\.playlist-swipe-card\s*\{[^}]*touch-action:\s*none/);
    expect(componentStyles).toMatch(
      /\.playlists-grid[\s\S]*grid-template-columns:\s*repeat\(4,\s*minmax\(0,\s*1fr\)\)/,
    );
    expect(globalStyles).toMatch(
      /@media\s*\(max-width:\s*480px\)[\s\S]*\.playlist-grid\s*\{[^}]*grid-template-columns:\s*minmax\(0,\s*1fr\)/,
    );
    expect(componentStyles).toMatch(
      /@media\s*\(hover:\s*none\)[\s\S]*\.hero-play-badge\s*\{[^}]*opacity:\s*1/,
    );
    expect(componentStyles.lastIndexOf('.hero-play-badge')).toBeGreaterThan(
      componentStyles.indexOf('.hero-cover:hover .hero-play-badge'),
    );
    expect(componentStyles.indexOf('@media (max-width: 680px)')).toBeGreaterThan(
      componentStyles.indexOf('.song-duration {'),
    );
  });

  it('should respect empty tracks when backend deck returns empty list', () => {
    writeAuthToken('jwt-token');
    component['selectedPlaylist'].set({
      id: '20',
      playlistId: 20,
      name: 'Vazia',
      count: 0,
      duration: '0 min',
      songs: [],
    });

    component['loadPlaylistDeck']();
    const req = httpMock.expectOne('/api/playlists/20/deck?limit=25');
    req.flush({ items: [], next_cursor: null, has_more: false });

    expect(component['deckCandidates']().length).toBe(0);
    expect(component['activeTrack']()).toBeNull();
  });

  it('should upload playlist cover image on file select', () => {
    writeAuthToken('jwt-token');
    component['selectedPlaylist'].set({
      id: '20',
      playlistId: 20,
      name: 'Vazia',
      count: 0,
      duration: '0 min',
      songs: [],
    });

    const file = new File(['image-bytes'], 'cover.jpg', { type: 'image/jpeg' });
    const dummyEvent = {
      target: {
        files: [file],
      },
    } as unknown as Event;

    component['uploadPlaylistCover'](dummyEvent);
    expect(component['isUploadingCover']()).toBe(true);

    const uploadReq = httpMock.expectOne('/api/playlists/20/image');
    expect(uploadReq.request.method).toBe('PUT');
    uploadReq.flush({
      playlist_id: 20,
      user_id: 1,
      name: 'Vazia',
      description: null,
      max_duration_seconds: null,
      is_exported: false,
      spotify_playlist_id: null,
      total_duration_seconds: 0,
      cover_image_url: '/api/playlists/20/image',
      tracks: [],
    });

    expect(component['isUploadingCover']()).toBe(false);
    expect(component['selectedPlaylist']()?.coverImageUrl).toBe('/api/playlists/20/image');
    expect(state.toast()).toContain('Capa da playlist atualizada');
  });

  it('should add track to playlist via swipe-add and advance deck cursor in swipe mode', () => {
    writeAuthToken('jwt-token');
    component['selectedPlaylist'].set({
      id: '25',
      playlistId: 25,
      name: 'Vibes',
      count: 0,
      duration: '0 min',
      coverImageUrl: '/api/playlists/25/image',
      songs: [],
    });
    component['deckCandidates'].set([
      {
        trackId: 101,
        title: 'Song A',
        artist: 'Artist A',
        genre: 'Indie',
        time: '3:30',
        image: 'img-a',
        album: 'Album A',
        year: '2023',
        match: 95,
      },
      {
        trackId: 102,
        title: 'Song B',
        artist: 'Artist B',
        genre: 'Rock',
        time: '4:00',
        image: 'img-b',
        album: 'Album B',
        year: '2022',
        match: 90,
      },
    ]);
    component['deckCursor'].set(0);

    expect(component['currentDeckTrack']()?.title).toBe('Song A');
    expect(component['selectedPlaylist']()?.coverImageUrl).toBe('/api/playlists/25/image');

    // Swipe right (like)
    component['swipeDeckTrack']('like');

    const addReq = httpMock.expectOne('/api/playlists/25/swipe-add');
    expect(addReq.request.method).toBe('POST');
    expect(addReq.request.body).toEqual({ track_id: 101, action: 'like' });
    addReq.flush({ success: true, message: 'Track added' });

    expect(component['deckCursor']()).toBe(1);
    expect(component['currentDeckTrack']()?.title).toBe('Song B');
    expect(component['selectedPlaylist']()?.count).toBe(1);
    expect(component['selectedPlaylist']()?.songs?.[0]?.trackId).toBe(101);
  });

  it('should advance deck cursor on swipe dislike without adding track to playlist', () => {
    writeAuthToken('jwt-token');
    component['selectedPlaylist'].set({
      id: '25',
      playlistId: 25,
      name: 'Vibes',
      count: 0,
      duration: '0 min',
      songs: [],
    });
    component['deckCandidates'].set([
      {
        trackId: 101,
        title: 'Song A',
        artist: 'Artist A',
        genre: 'Indie',
        time: '3:30',
        image: 'img-a',
        album: 'Album A',
        year: '2023',
        match: 95,
      },
    ]);
    component['deckCursor'].set(0);

    component['swipeDeckTrack']('dislike');

    httpMock.expectNone('/api/playlists/25/swipe-add');
    expect(component['deckCursor']()).toBe(1);
    expect(component['currentDeckTrack']()).toBeNull();
  });

  it('should export playlist to Spotify using exportPlaylist method', () => {
    writeAuthToken('jwt-token');
    state.spotifyId.set('spotify_user_test');
    component['exportPlaylist'](50, 'Minha Playlist Especial');
    expect(component['isExportingSpotify']()).toBe(true);

    const exportReq = httpMock.expectOne('/api/playlists/50/export-spotify');
    expect(exportReq.request.method).toBe('POST');
    exportReq.flush({
      playlist_id: 50,
      user_id: 1,
      name: 'Minha Playlist Especial',
      description: null,
      max_duration_seconds: null,
      is_exported: true,
      spotify_playlist_id: 'sp_50',
      total_duration_seconds: 0,
      tracks: [],
    });

    expect(component['isExportingSpotify']()).toBe(false);
    expect(state.toast()).toContain('exportada com sucesso');
  });

  it('should reset selected playlist back to all playlists when state.resetPlaylistsView is triggered', () => {
    component['openPlaylistView']('Dias de sol');
    expect(component['selectedPlaylist']()?.name).toBe('Dias de sol');

    state.resetPlaylistsView();
    TestBed.flushEffects();

    expect(component['selectedPlaylist']()).toBeNull();
    expect(component['isSwipeMode']()).toBe(false);
  });

  it('should render Discover-style swipe card without green action buttons below library playlist cards', () => {
    const template = readFileSync(resolve(__dirname, './playlists.component.html'), 'utf8');

    expect(template).toContain('class="discovery-stage"');
    expect(template).toContain('class="discovery-card playlist-swipe-card"');
    expect(template).toContain('class="swipe-controls"');
    expect(template).not.toContain('playlist-card-actions');
    expect(template).not.toContain('quick-spotify-btn');
  });

  it('passes next_cursor on loadMoreRecommendations when has_more is true and resets after end', () => {
    writeAuthToken('jwt-token');
    component['selectedPlaylist'].set({
      id: '24',
      playlistId: 24,
      name: 'pedra',
      count: 0,
      duration: '0 min',
      songs: [],
    });

    component['loadMoreRecommendations']();
    const firstReq = httpMock.expectOne('/api/playlists/24/deck?limit=25');
    firstReq.flush({
      items: [
        {
          track_id: 901,
          title: 'First Pick',
          artist: 'Artist A',
          album: null,
          genre: 'rock',
          duration_seconds: 180,
          cover_url: null,
          itunes_preview_url: null,
        },
      ],
      next_cursor: 901,
      has_more: true,
    });

    component['loadMoreRecommendations']();
    const secondReq = httpMock.expectOne('/api/playlists/24/deck?limit=25&cursor_id=901');
    secondReq.flush({
      items: [
        {
          track_id: 512,
          title: 'Second Pick',
          artist: 'Artist B',
          album: null,
          genre: 'pop',
          duration_seconds: 180,
          cover_url: null,
          itunes_preview_url: null,
        },
      ],
      next_cursor: null,
      has_more: false,
    });

    component['loadMoreRecommendations']();
    const resetReq = httpMock.expectOne('/api/playlists/24/deck?limit=25');
    resetReq.flush({ items: [], next_cursor: null, has_more: false });

    expect(component['deckCandidates']()).toEqual([]);
  });

  it('allows one track to surpass max duration then blocks further swipe and drag until removal', () => {
    writeAuthToken('jwt-token');
    component['selectedPlaylist'].set({
      id: '30',
      playlistId: 30,
      name: 'Sprint 5 min',
      count: 1,
      duration: '3 min',
      totalDurationSeconds: 180,
      maxDurationSeconds: 300,
      songs: [
        {
          trackId: 1,
          title: 'First Track',
          artist: 'Artist 1',
          genre: 'Pop',
          time: '3:00',
          durationSeconds: 180,
          image: 'img-1',
          album: 'A1',
          year: '2024',
          match: 95,
        },
      ],
    });
    component['isSwipeMode'].set(true);
    component['deckCandidates'].set([
      {
        trackId: 2,
        title: 'Crossing Track',
        artist: 'Artist 2',
        genre: 'Pop',
        time: '4:00',
        durationSeconds: 240,
        image: 'img-2',
        album: 'A2',
        year: '2024',
        match: 94,
      },
      {
        trackId: 3,
        title: 'Blocked Next Track',
        artist: 'Artist 3',
        genre: 'Pop',
        time: '2:00',
        durationSeconds: 120,
        image: 'img-3',
        album: 'A3',
        year: '2024',
        match: 93,
      },
    ]);
    component['deckCursor'].set(0);

    expect(component['isDurationLimitReached']()).toBe(false);
    expect(component['isSwipeBlocked']()).toBe(false);

    // Crossing track brings duration to 420s >= 300s (allowed once!)
    component['swipeDeckTrack']('like');
    const addReq = httpMock.expectOne('/api/playlists/30/swipe-add');
    addReq.flush({ success: true, message: 'Track added' });

    expect(component['isDurationLimitReached']()).toBe(true);
    expect(component['isSwipeBlocked']()).toBe(true);
    expect(component['activeTrack']()).toBeNull();
    expect(state.toast()).toContain('Limite de duração');

    // Subsequent swipe or drag is blocked
    component['swipeDeckTrack']('like');
    httpMock.expectNone('/api/playlists/30/swipe-add');
    component['startDeckCardDrag']({
      clientX: 10,
      clientY: 10,
      pointerId: 1,
      target: document.createElement('div'),
      currentTarget: document.createElement('div'),
    } as unknown as PointerEvent);
    expect(component['isDragging']()).toBe(false);

    // Removing the crossing track drops total back to 180s < 300s and unblocks swipe
    component['removeTrackFromCurrent'](1);
    const delReq = httpMock.expectOne('/api/playlists/30/tracks/2');
    expect(delReq.request.method).toBe('DELETE');
    delReq.flush({ success: true });

    expect(component['isDurationLimitReached']()).toBe(false);
    expect(component['isSwipeBlocked']()).toBe(false);
    const reloadDeck = httpMock.expectOne('/api/playlists/30/deck?limit=25');
    reloadDeck.flush({ items: [], next_cursor: null, has_more: false });
  });

  it('blocks swipe when reference playlist tracks finish without additional source', () => {
    writeAuthToken('jwt-token');
    component['selectedPlaylist'].set({
      id: '40',
      playlistId: 40,
      name: 'Só da Referência',
      count: 0,
      duration: '0 min',
      totalDurationSeconds: 0,
      sourcePlaylistId: 7,
      songs: [],
    });

    component['loadPlaylistDeck']();
    const firstReq = httpMock.expectOne('/api/playlists/40/deck?limit=25');
    firstReq.flush({
      items: [
        {
          track_id: 701,
          title: 'Ref Track Only',
          artist: 'Ref Artist',
          album: null,
          genre: 'rock',
          duration_seconds: 180,
          cover_url: null,
          itunes_preview_url: null,
        },
      ],
      next_cursor: null,
      has_more: false,
    });

    component['swipeDeckTrack']('dislike');
    httpMock.expectNone('/api/playlists/40/deck?limit=25');
    httpMock.expectNone('/api/playlists/40/deck?limit=25&phase=additional');

    expect(component['referenceExhausted']()).toBe(true);
    expect(component['isSwipeBlocked']()).toBe(true);
    expect(component['activeTrack']()).toBeNull();
  });

  it('warns and transitions to additional reference source when base reference finishes', () => {
    writeAuthToken('jwt-token');
    component['selectedPlaylist'].set({
      id: '41',
      playlistId: 41,
      name: 'Ref + Curtidas',
      count: 0,
      duration: '0 min',
      totalDurationSeconds: 0,
      sourcePlaylistId: 7,
      referenceSource: 'curtidas',
      songs: [],
    });

    component['loadPlaylistDeck']();
    const firstReq = httpMock.expectOne('/api/playlists/41/deck?limit=25');
    firstReq.flush({
      items: [
        {
          track_id: 801,
          title: 'Primary Ref Track',
          artist: 'Artist A',
          album: null,
          genre: 'rock',
          duration_seconds: 180,
          cover_url: null,
          itunes_preview_url: null,
        },
      ],
      next_cursor: null,
      has_more: false,
    });

    component['swipeDeckTrack']('dislike');

    expect(component['additionalReferenceWarning']()).toContain('Minhas Curtidas');
    expect(state.toast()).toContain('Minhas Curtidas');

    const additionalReq = httpMock.expectOne('/api/playlists/41/deck?limit=25&phase=additional');
    additionalReq.flush({
      items: [
        {
          track_id: 802,
          title: 'Additional Liked Track',
          artist: 'Artist B',
          album: null,
          genre: 'pop',
          duration_seconds: 200,
          cover_url: null,
          itunes_preview_url: null,
        },
      ],
      next_cursor: null,
      has_more: false,
    });

    expect(component['referenceExhausted']()).toBe(false);
    expect(component['activeTrack']()?.trackId).toBe(802);
  });
});

describe('PlaylistsComponent DOM', () => {
  let state: RibbitStateService;
  let player: AudioPlayerService;

  beforeEach(() => {
    localStorage.clear();
    const html = readFileSync(resolve(__dirname, './playlists.component.html'), 'utf8');
    TestBed.overrideComponent(PlaylistsComponent, {
      set: {
        template: html,
        templateUrl: undefined,
        styleUrl: undefined,
        styles: [],
        imports: [],
        schemas: [NO_ERRORS_SCHEMA],
      },
    });
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    state = TestBed.inject(RibbitStateService);
    player = TestBed.inject(AudioPlayerService);
  });

  it('should not start deck card drag when pointerdown targets SVG icon inside preview play button', () => {
    const playlist = {
      id: '10',
      playlistId: 10,
      name: 'Dias de sol',
      count: 0,
      duration: '0 min',
      songs: [],
    };
    state.playlists.set([playlist]);
    state.songs.set([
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
    ]);

    const fixture = TestBed.createComponent(PlaylistsComponent);
    const instance = fixture.componentInstance;
    instance['selectedPlaylist'].set(playlist);
    instance['isSwipeMode'].set(true);
    fixture.detectChanges();

    const deckTrack = instance['activeTrack']();
    if (!deckTrack) {
      throw new Error('Expected active deck track');
    }
    instance['toggleDeckPlay'](deckTrack);
    expect(player.isPlaying()).toBe(true);
    fixture.detectChanges();

    const root = fixture.nativeElement;
    if (!(root instanceof HTMLElement)) {
      throw new TypeError('Expected root element');
    }
    const card = root.querySelector('.discovery-card.playlist-swipe-card');
    const playButton = root.querySelector('.preview-play');
    if (!(card instanceof HTMLElement) || !(playButton instanceof HTMLButtonElement)) {
      throw new Error('Expected playlist deck card and play button');
    }

    const iconHost = playButton.querySelector('app-icon') ?? playButton;
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    const rect = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
    svg.appendChild(rect);
    iconHost.appendChild(svg);

    const setPointerCaptureSpy = vi.fn();
    Object.defineProperty(card, 'setPointerCapture', {
      value: setPointerCaptureSpy,
      configurable: true,
    });

    rect.dispatchEvent(new MouseEvent('pointerdown', { bubbles: true, cancelable: true }));
    expect(instance['isDragging']()).toBe(false);
    expect(setPointerCaptureSpy).not.toHaveBeenCalled();

    playButton.click();
    expect(player.isPlaying()).toBe(false);
  });

  it('plays and pauses saved playlist tracks from the track list row button', () => {
    const fixture = TestBed.createComponent(PlaylistsComponent);
    const instance = fixture.componentInstance;
    const track = {
      trackId: 55,
      title: 'Midnight',
      artist: 'M83',
      genre: 'Electronic',
      time: '4:00',
      image: '',
      album: 'Hurry Up',
      year: '2011',
      match: 95,
      previewUrl: 'https://example.com/midnight.mp3',
    };
    const playlist = {
      id: '55',
      playlistId: 55,
      name: 'Synth',
      count: 1,
      duration: '4 min',
      songs: [track],
    };
    state.playlists.set([playlist]);
    instance['selectedPlaylist'].set(playlist);
    instance['isSwipeMode'].set(false);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const playBtn = root.querySelector('.track-row .play-track-btn');
    expect(playBtn).toBeTruthy();

    instance['toggleTrackPlay'](track);
    expect(player.isPlaying()).toBe(true);
    expect(instance['isTrackPlaying'](track)).toBe(true);
    expect(state.isTrackSeen(55)).toBe(true);

    instance['toggleTrackPlay'](track);
    expect(player.isPlaying()).toBe(false);
    expect(instance['isTrackPlaying'](track)).toBe(false);
  });

  it('handles deck card drag lifecycle and opens track details', () => {
    const fixture = TestBed.createComponent(PlaylistsComponent);
    fixture.detectChanges();
    const instance = fixture.componentInstance;

    instance['cancelDeckCardDrag']();
    expect(instance['isDragging']()).toBe(false);
    instance['finishDeckCardDrag']();

    const song = {
      trackId: 50,
      title: 'Playlist Track',
      artist: 'Artist',
      genre: 'Pop',
      time: '3:00',
      image: '',
      album: 'Album',
      year: '2024',
      match: 90,
    };
    instance['openTrackDetails'](song);
    expect(state.activeModal()).toBe('details');
    state.setModal(null);

    instance['closePlaylistView']();
    expect(instance['selectedPlaylist']()).toBeNull();
  });

  it('removes tracks, deletes current playlist, and resolves playlist cover fallbacks', () => {
    const fixture = TestBed.createComponent(PlaylistsComponent);
    fixture.detectChanges();
    const instance = fixture.componentInstance;

    const pl = {
      id: '77',
      playlistId: 77,
      name: 'Temp List',
      count: 1,
      duration: '3 min',
      isExported: false,
      songs: [
        {
          trackId: 10,
          title: 'Song A',
          artist: 'Artist A',
          genre: 'Pop',
          time: '3:00',
          image: '',
          album: 'Album',
          year: '2024',
          match: 90,
        },
      ],
    };
    state.playlists.set([pl]);
    instance['selectedPlaylist'].set(pl);
    expect(instance['getPlaylistCoverSrc'](pl, 0)).toBeTruthy();

    instance['removeTrackFromCurrent'](0);
    instance['deleteCurrentPlaylist']();
    expect(instance['selectedPlaylist']()).toBeNull();

    instance['openCreateModal']();
    expect(state.activeModal()).toBe('playlist');
    state.setModal(null);

    instance['startDeckCardDrag']({
      clientX: 10,
      clientY: 20,
      pointerId: 1,
      target: document.createElement('div'),
      currentTarget: null,
    } as unknown as PointerEvent);
    instance['moveDeckCardDrag']({ clientX: 50, clientY: 20 } as unknown as PointerEvent);
    instance['cancelDeckCardDrag']();

    instance['openPlaylistView']('Temp List');
    instance['exportCurrentToSpotify']();
  });
});
