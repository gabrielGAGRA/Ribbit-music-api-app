import { TestBed } from '@angular/core/testing';
import { describe, expect, it, vi } from 'vitest';
import { AuthSessionNotifier } from './auth-session.notifier';

describe('AuthSessionNotifier', () => {
  it('notifies listener subscribers and supports unsubscribing without affecting admin listeners', () => {
    const notifier = TestBed.inject(AuthSessionNotifier);
    const listenerA = vi.fn();
    const listenerB = vi.fn();
    const adminListener = vi.fn();

    const unsubA = notifier.onUnauthorized(listenerA);
    const unsubB = notifier.onUnauthorized(listenerB);
    const unsubAdmin = notifier.onAdminUnauthorized(adminListener);

    notifier.notifyUnauthorized();
    expect(listenerA).toHaveBeenCalledTimes(1);
    expect(listenerB).toHaveBeenCalledTimes(1);
    expect(adminListener).not.toHaveBeenCalled();

    unsubA();
    notifier.notifyUnauthorized();
    expect(listenerA).toHaveBeenCalledTimes(1);
    expect(listenerB).toHaveBeenCalledTimes(2);

    unsubB();
    unsubAdmin();
  });

  it('notifies admin subscribers and supports unsubscribing without affecting listener subscribers', () => {
    const notifier = TestBed.inject(AuthSessionNotifier);
    const listener = vi.fn();
    const adminA = vi.fn();
    const adminB = vi.fn();

    const unsubListener = notifier.onUnauthorized(listener);
    const unsubAdminA = notifier.onAdminUnauthorized(adminA);
    const unsubAdminB = notifier.onAdminUnauthorized(adminB);

    notifier.notifyAdminUnauthorized();
    expect(adminA).toHaveBeenCalledTimes(1);
    expect(adminB).toHaveBeenCalledTimes(1);
    expect(listener).not.toHaveBeenCalled();

    unsubAdminA();
    notifier.notifyAdminUnauthorized();
    expect(adminA).toHaveBeenCalledTimes(1);
    expect(adminB).toHaveBeenCalledTimes(2);

    unsubListener();
    unsubAdminB();
  });
});
