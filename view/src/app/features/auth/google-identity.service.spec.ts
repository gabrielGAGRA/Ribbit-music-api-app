import { TestBed } from '@angular/core/testing';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { GoogleIdentityService } from './google-identity.service';

interface MockGoogleAccountsId {
  initialize: ReturnType<typeof vi.fn>;
  prompt: ReturnType<typeof vi.fn>;
  renderButton: ReturnType<typeof vi.fn>;
}

function setGoogleGlobal(idMock: Partial<MockGoogleAccountsId> | null): void {
  const scope = globalThis as { google?: { accounts?: { id?: unknown } } };
  if (idMock === null) {
    delete scope.google;
    return;
  }
  scope.google = {
    accounts: {
      id: idMock,
    },
  };
}

describe('GoogleIdentityService', () => {
  afterEach(() => {
    setGoogleGlobal(null);
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('validates Google OAuth authorize URLs strictly', () => {
    const service = TestBed.inject(GoogleIdentityService);

    expect(
      service.isValidAuthorizeUrl('https://accounts.google.com/o/oauth2/v2/auth?client_id=123'),
    ).toBe(true);
    expect(service.isValidAuthorizeUrl('  https://accounts.google.com/signin  ')).toBe(true);
    expect(service.isValidAuthorizeUrl('http://accounts.google.com/o/oauth2/v2/auth')).toBe(false);
    expect(service.isValidAuthorizeUrl('https://evil.example.com/auth')).toBe(false);
    expect(service.isValidAuthorizeUrl('not-a-url')).toBe(false);
    expect(service.isValidAuthorizeUrl('   ')).toBe(false);
    expect(service.isValidAuthorizeUrl(null)).toBe(false);
    expect(service.isValidAuthorizeUrl(42)).toBe(false);
  });

  it('navigates to external OAuth URL via window.location.assign', () => {
    const service = TestBed.inject(GoogleIdentityService);
    const assignMock = vi.fn();
    vi.stubGlobal('location', { assign: assignMock });

    service.navigateToExternalUrl('https://accounts.google.com/o/oauth2/v2/auth');

    expect(assignMock).toHaveBeenCalledWith('https://accounts.google.com/o/oauth2/v2/auth');
  });

  it('reports unavailability when Google Identity Services script is absent', () => {
    const service = TestBed.inject(GoogleIdentityService);
    const onCredential = vi.fn();
    const onPromptUnavailable = vi.fn();

    service.promptSignIn('client-1', {
      onCredential,
      onPromptUnavailable,
    });

    expect(onPromptUnavailable).toHaveBeenCalledWith(
      'Serviço de autenticação do Google indisponível no navegador.',
    );
    expect(onCredential).not.toHaveBeenCalled();
  });

  it('initializes GIS once per clientId, routes credentials to latest handler, and renders fallback once', () => {
    const service = TestBed.inject(GoogleIdentityService);
    let capturedCallback: ((res: { credential?: string }) => void) | undefined;

    const idMock: MockGoogleAccountsId = {
      initialize: vi.fn((cfg: { callback: (res: { credential?: string }) => void }) => {
        capturedCallback = cfg.callback;
      }),
      prompt: vi.fn(),
      renderButton: vi.fn(),
    };
    setGoogleGlobal(idMock);

    const container = document.createElement('div');
    const focusSpy = vi.spyOn(container, 'focus');
    const firstCred = vi.fn();
    const secondCred = vi.fn();
    const onFallbackRendered = vi.fn();

    service.promptSignIn('client-a', {
      container,
      onCredential: firstCred,
      onFallbackRendered,
      onPromptUnavailable: vi.fn(),
    });

    expect(idMock.initialize).toHaveBeenCalledTimes(1);
    expect(idMock.renderButton).toHaveBeenCalledTimes(1);
    expect(container.dataset['gsiRendered']).toBe('true');
    expect(container.classList.contains('visible')).toBe(true);
    expect(focusSpy).toHaveBeenCalledTimes(1);
    expect(onFallbackRendered).toHaveBeenCalledTimes(1);

    // Same clientId reuses initialize and skips duplicate renderButton
    service.promptSignIn('client-a', {
      container,
      onCredential: secondCred,
      onFallbackRendered,
      onPromptUnavailable: vi.fn(),
    });

    expect(idMock.initialize).toHaveBeenCalledTimes(1);
    expect(idMock.renderButton).toHaveBeenCalledTimes(1);

    capturedCallback?.({ credential: 'jwt-token' });
    expect(firstCred).not.toHaveBeenCalled();
    expect(secondCred).toHaveBeenCalledWith('jwt-token');

    capturedCallback?.({});
    expect(secondCred).toHaveBeenCalledWith('');

    // Different clientId triggers initialize again
    service.promptSignIn('client-b', {
      container,
      onCredential: secondCred,
      onPromptUnavailable: vi.fn(),
    });
    expect(idMock.initialize).toHaveBeenCalledTimes(2);
  });

  it('handles prompt moment notifications for ignored, dismissed, and suppressed states', () => {
    const service = TestBed.inject(GoogleIdentityService);
    let momentListener: ((notification?: Record<string, () => unknown>) => void) | undefined;

    const idMock: MockGoogleAccountsId = {
      initialize: vi.fn(),
      prompt: vi.fn((cb?: (notification?: Record<string, () => unknown>) => void) => {
        momentListener = cb;
      }),
      renderButton: vi.fn(),
    };
    setGoogleGlobal(idMock);

    const onPromptUnavailable = vi.fn();
    const onFallbackRendered = vi.fn();
    let ignore = true;

    service.promptSignIn('client-1', {
      shouldIgnoreMoment: () => ignore,
      onCredential: vi.fn(),
      onFallbackRendered,
      onPromptUnavailable,
    });

    momentListener?.(undefined);
    momentListener?.({ isNotDisplayed: () => true });
    expect(onPromptUnavailable).not.toHaveBeenCalled();

    ignore = false;
    momentListener?.({ isNotDisplayed: () => true });
    expect(onPromptUnavailable).toHaveBeenCalledWith(
      'Não foi possível exibir o modal do Google. Verifique as permissões do navegador.',
    );

    // Dismissed with credential_returned does not re-render fallback
    const container = document.createElement('div');
    service.promptSignIn('client-1', {
      container,
      shouldIgnoreMoment: () => false,
      onCredential: vi.fn(),
      onFallbackRendered,
      onPromptUnavailable,
    });
    const callsBeforeDismiss = onFallbackRendered.mock.calls.length;

    momentListener?.({
      isDismissedMoment: () => true,
      getDismissedReason: () => 'credential_returned',
    });
    expect(onFallbackRendered).toHaveBeenCalledTimes(callsBeforeDismiss);

    momentListener?.({
      isDismissedMoment: () => true,
      getDismissedReason: () => 'tap_outside',
    });
    expect(onFallbackRendered).toHaveBeenCalledTimes(callsBeforeDismiss + 1);
  });
});
