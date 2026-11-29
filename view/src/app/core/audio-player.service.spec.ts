import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AudioPlayerService } from './audio-player.service';

describe('AudioPlayerService', () => {
  let player: AudioPlayerService;

  beforeEach(() => {
    vi.useFakeTimers();
    player = new AudioPlayerService();
  });

  afterEach(() => {
    player.ngOnDestroy();
    vi.useRealTimers();
  });

  it('should initialize with playing false and default progress/volume', () => {
    expect(player.isPlaying()).toBe(false);
    expect(player.progress()).toBe(24);
    expect(player.volume()).toBe(70);
  });

  it('should toggle playing state', () => {
    player.togglePlay();
    expect(player.isPlaying()).toBe(true);

    player.togglePlay();
    expect(player.isPlaying()).toBe(false);
  });

  it('should advance progress over time while playing via ticker fallback', () => {
    player.play();
    expect(player.isPlaying()).toBe(true);

    const initial = player.progress();
    vi.advanceTimersByTime(1000);
    expect(player.progress()).toBeGreaterThan(initial);
  });

  it('should fall back gracefully to visual ticker when HTMLAudioElement play rejects', async () => {
    player.loadTrack('https://cdn.ribbit.app/broken-preview.m4a');
    player.play();
    await Promise.resolve();

    expect(player.isPlaying()).toBe(true);
    vi.advanceTimersByTime(1000);
    expect(player.progress()).toBeGreaterThan(0);
  });

  it('should allow setting custom progress, volume, and resetting progress', () => {
    player.setProgress(50);
    expect(player.progress()).toBe(50);

    player.setVolume(85);
    expect(player.volume()).toBe(85);

    player.resetProgress();
    expect(player.progress()).toBe(0);
  });

  it('should keep audio paused if pause is called before play promise resolves', async () => {
    let resolvePlay!: () => void;
    const pauseSpy = vi.fn();
    const fakeAudio = {
      preload: 'metadata',
      volume: 0.7,
      duration: 30,
      currentTime: 0,
      addEventListener: vi.fn(),
      removeAttribute: vi.fn(),
      play: vi.fn(
        () =>
          new Promise<void>((resolve) => {
            resolvePlay = resolve;
          }),
      ),
      pause: pauseSpy,
    };
    const originalAudio = globalThis.Audio;
    function MockAudio() {
      return fakeAudio;
    }
    vi.stubGlobal('Audio', MockAudio);

    try {
      player.loadTrack('https://cdn.ribbit.app/preview.mp3');
      player.play();
      expect(player.isPlaying()).toBe(true);

      player.pause();
      expect(player.isPlaying()).toBe(false);
      expect(pauseSpy).toHaveBeenCalledTimes(1);

      resolvePlay();
      await Promise.resolve();

      expect(player.isPlaying()).toBe(false);
      expect(pauseSpy).toHaveBeenCalledTimes(2);
    } finally {
      vi.stubGlobal('Audio', originalAudio);
    }
  });

  it('should preserve audio element when play rejects after pause (AbortError)', async () => {
    let rejectPlay!: (reason?: unknown) => void;
    const playSpy = vi.fn(
      () =>
        new Promise<void>((_resolve, reject) => {
          rejectPlay = reject;
        }),
    );
    const pauseSpy = vi.fn();
    const fakeAudio = {
      preload: 'metadata',
      volume: 0.7,
      duration: 30,
      currentTime: 0,
      addEventListener: vi.fn(),
      removeAttribute: vi.fn(),
      play: playSpy,
      pause: pauseSpy,
    };
    const originalAudio = globalThis.Audio;
    function MockAudio() {
      return fakeAudio;
    }
    vi.stubGlobal('Audio', MockAudio);

    try {
      player.loadTrack('https://cdn.ribbit.app/preview.mp3');
      player.play();
      expect(player.isPlaying()).toBe(true);

      player.pause();
      expect(player.isPlaying()).toBe(false);

      rejectPlay(
        new DOMException('The play() request was interrupted by a call to pause()', 'AbortError'),
      );
      await Promise.resolve();

      expect(player.isPlaying()).toBe(false);
      expect(fakeAudio.removeAttribute).not.toHaveBeenCalled();

      player.play();
      expect(playSpy).toHaveBeenCalledTimes(2);
    } finally {
      vi.stubGlobal('Audio', originalAudio);
    }
  });

  it('unlocks once on a persistent HTMLAudioElement and reuses it across loadTrack calls', async () => {
    const originalAudio = globalThis.Audio;
    const playSpy = vi.fn(() => Promise.resolve());
    const pauseSpy = vi.fn();
    const audioConstructor = vi.fn();
    const instances: MockAudio[] = [];

    class MockAudio {
      src = '';
      preload = '';
      volume = 1;
      muted = false;
      duration = 30;
      currentTime = 5;
      addEventListener = vi.fn();
      removeAttribute = vi.fn();
      play = playSpy;
      pause = pauseSpy;
      constructor(src?: string) {
        audioConstructor(src);
        if (src) this.src = src;
        instances.push(this);
      }
    }

    vi.stubGlobal('Audio', MockAudio);
    try {
      player.unlock();
      await Promise.resolve();

      expect(audioConstructor).toHaveBeenCalledTimes(1);
      expect(playSpy).toHaveBeenCalledTimes(1);
      expect(pauseSpy).toHaveBeenCalledTimes(1);
      expect(instances[0]?.muted).toBe(false);
      expect(player.isPlaying()).toBe(false);

      player.loadTrack('https://example.com/track-1.mp3');
      player.play();
      await Promise.resolve();
      expect(instances[0]?.src).toBe('https://example.com/track-1.mp3');

      player.loadTrack('https://example.com/track-2.mp3');
      player.play();
      await Promise.resolve();

      expect(audioConstructor).toHaveBeenCalledTimes(1);
      expect(instances[0]?.src).toBe('https://example.com/track-2.mp3');
      expect(playSpy).toHaveBeenCalledTimes(3);
      expect(player.isPlaying()).toBe(true);
    } finally {
      vi.stubGlobal('Audio', originalAudio);
    }
  });

  it('handles unlock() early return, sync non-promise play, and play throw', async () => {
    const originalAudio = globalThis.Audio;

    // 1. Audio undefined early return
    vi.stubGlobal('Audio', undefined);
    player.unlock();
    expect(player['unlocked']).toBe(false);

    // 2. Sync non-promise play (returns undefined)
    const syncAudio = {
      muted: true,
      addEventListener: vi.fn(),
      play: vi.fn(() => undefined),
    };
    function MockSyncAudio() {
      return syncAudio;
    }
    vi.stubGlobal('Audio', MockSyncAudio);
    player.unlock();
    expect(player['unlocked']).toBe(true);
    expect(syncAudio.muted).toBe(false);

    // 3. Already unlocked early return
    syncAudio.play.mockClear();
    player.unlock();
    expect(syncAudio.play).not.toHaveBeenCalled();

    // 4. Sync throw during unlock
    const freshPlayer = new AudioPlayerService();
    const throwingAudio = {
      muted: true,
      addEventListener: vi.fn(),
      play: vi.fn(() => {
        throw new Error('Sync unlock error');
      }),
    };
    function MockThrowingAudio() {
      return throwingAudio;
    }
    vi.stubGlobal('Audio', MockThrowingAudio);
    freshPlayer.unlock();
    expect(freshPlayer['unlocked']).toBe(false);
    expect(throwingAudio.muted).toBe(false);
    freshPlayer.ngOnDestroy();

    vi.stubGlobal('Audio', originalAudio);
  });

  it('handles loadTrack(undefined) after unlock and play(newUrl)', async () => {
    const originalAudio = globalThis.Audio;
    const removeAttributeSpy = vi.fn();
    const mockAudioInstance = {
      preload: '',
      volume: 1,
      muted: false,
      src: '',
      addEventListener: vi.fn(),
      removeAttribute: removeAttributeSpy,
      play: vi.fn(() => Promise.resolve()),
      pause: vi.fn(),
    };
    function MockAudio() {
      return mockAudioInstance;
    }
    vi.stubGlobal('Audio', MockAudio);

    try {
      player.unlock();
      await Promise.resolve();

      // loadTrack(undefined) after unlock invokes removeAttribute('src')
      player.loadTrack(undefined);
      expect(removeAttributeSpy).toHaveBeenCalledWith('src');
      expect(player.activePreviewUrl()).toBeNull();
      expect(player.usingRealAudio()).toBe(false);

      // play(newUrl) triggers loadTrack(newUrl)
      player.play('https://example.com/stream.mp3');
      expect(player.activePreviewUrl()).toBe('https://example.com/stream.mp3');
      expect(mockAudioInstance.src).toBe('https://example.com/stream.mp3');
    } finally {
      vi.stubGlobal('Audio', originalAudio);
    }
  });

  it('updates currentTime and volume on real audio element when setProgress and setVolume are called', async () => {
    const originalAudio = globalThis.Audio;
    const mockAudioInstance = {
      preload: '',
      volume: 0.7,
      muted: false,
      src: '',
      duration: 100,
      currentTime: 0,
      addEventListener: vi.fn(),
      removeAttribute: vi.fn(),
      play: vi.fn(() => Promise.resolve()),
      pause: vi.fn(),
    };
    function MockAudio() {
      return mockAudioInstance;
    }
    vi.stubGlobal('Audio', MockAudio);

    try {
      player.loadTrack('https://example.com/song.mp3');
      player.play();
      await Promise.resolve();

      expect(player.usingRealAudio()).toBe(true);

      player.setProgress(50);
      expect(player.progress()).toBe(50);
      expect(mockAudioInstance.currentTime).toBe(50);

      player.setVolume(40);
      expect(player.volume()).toBe(40);
      expect(mockAudioInstance.volume).toBe(0.4);
    } finally {
      vi.stubGlobal('Audio', originalAudio);
    }
  });

  it('handles HTMLAudioElement timeupdate, ended, and error event listeners', () => {
    const originalAudio = globalThis.Audio;
    const listeners: Record<string, () => void> = {};
    const mockAudioInstance = {
      preload: '',
      volume: 0.7,
      muted: false,
      src: '',
      duration: 60,
      currentTime: 15,
      addEventListener: vi.fn((event: string, callback: () => void) => {
        listeners[event] = callback;
      }),
      removeAttribute: vi.fn(),
      play: vi.fn(() => Promise.resolve()),
      pause: vi.fn(),
    };
    function MockAudio() {
      return mockAudioInstance;
    }
    vi.stubGlobal('Audio', MockAudio);

    try {
      player.loadTrack('https://example.com/song.mp3');
      expect(listeners['timeupdate']).toBeDefined();
      expect(listeners['ended']).toBeDefined();
      expect(listeners['error']).toBeDefined();

      // timeupdate
      listeners['timeupdate']?.();
      expect(player.progress()).toBe(25);

      // ended
      player.play();
      listeners['ended']?.();
      expect(player.isPlaying()).toBe(false);
      expect(player.progress()).toBe(0);

      // error falls back to ticker
      player.play();
      listeners['error']?.();
      expect(player.usingRealAudio()).toBe(false);
      expect(player.isPlaying()).toBe(true);
    } finally {
      vi.stubGlobal('Audio', originalAudio);
    }
  });

  it('falls back to ticker when Audio constructor throws, or play returns undefined or throws', () => {
    const originalAudio = globalThis.Audio;

    // 1. Audio constructor throws
    function ThrowingAudio() {
      throw new Error('NotSupported');
    }
    vi.stubGlobal('Audio', ThrowingAudio);
    player.loadTrack('https://example.com/audio.mp3');
    expect(player['audioElement']).toBeNull();
    expect(player.usingRealAudio()).toBe(false);

    // 2. play() returns non-promise (undefined)
    const mockAudio1 = {
      preload: '',
      volume: 0.7,
      muted: false,
      addEventListener: vi.fn(),
      removeAttribute: vi.fn(),
      pause: vi.fn(),
      play: vi.fn(() => undefined),
    };
    function MockAudio1() {
      return mockAudio1;
    }
    vi.stubGlobal('Audio', MockAudio1);
    player.loadTrack('https://example.com/audio1.mp3');
    player.play();
    expect(player.usingRealAudio()).toBe(false);

    // 3. play() throws synchronously
    const mockAudio2 = {
      preload: '',
      volume: 0.7,
      muted: false,
      addEventListener: vi.fn(),
      removeAttribute: vi.fn(),
      pause: vi.fn(),
      play: vi.fn(() => {
        throw new Error('Playback error');
      }),
    };
    function MockAudio2() {
      return mockAudio2;
    }
    vi.stubGlobal('Audio', MockAudio2);
    player.loadTrack('https://example.com/audio2.mp3');
    player.play();
    expect(player.usingRealAudio()).toBe(false);

    vi.stubGlobal('Audio', originalAudio);
  });
});
