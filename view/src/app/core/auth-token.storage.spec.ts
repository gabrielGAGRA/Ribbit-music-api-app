import type { UserApiDto } from '@ribbit/shared-types';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  AUTH_USER_KEY,
  clearAdminAuthToken,
  clearAuthStorage,
  readAdminAuthToken,
  readAuthToken,
  readStoredUser,
  writeAdminAuthToken,
  writeAuthToken,
  writeStoredUser,
} from './auth-token.storage';

describe('auth-token.storage', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('persists and clears user and admin auth tokens', () => {
    writeAuthToken('user-jwt');
    writeAdminAuthToken('admin-jwt');
    expect(readAuthToken()).toBe('user-jwt');
    expect(readAdminAuthToken()).toBe('admin-jwt');

    clearAuthStorage();
    clearAdminAuthToken();
    expect(readAuthToken()).toBeNull();
    expect(readAdminAuthToken()).toBeNull();
  });

  it('handles whitespace-only tokens and storage exceptions gracefully', () => {
    writeAuthToken('   ');
    expect(readAuthToken()).toBeNull();

    writeAdminAuthToken('   \n\t ');
    expect(readAdminAuthToken()).toBeNull();

    const getItemSpy = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('DOMException: SecurityError');
    });

    try {
      expect(readAuthToken()).toBeNull();
      expect(readAdminAuthToken()).toBeNull();
    } finally {
      getItemSpy.mockRestore();
    }
  });

  it('handles readStoredUser and writeStoredUser round-trips and corrupt data', () => {
    const validUser: UserApiDto = {
      user_id: 42,
      display_name: 'Froggy',
      email: 'froggy@ribbit.app',
      is_admin: false,
      plan_id: 3,
    };

    expect(readStoredUser()).toBeNull();

    writeStoredUser(validUser);
    expect(readStoredUser()).toEqual(validUser);

    clearAuthStorage();
    expect(readStoredUser()).toBeNull();

    // Corrupted JSON
    localStorage.setItem(AUTH_USER_KEY, '{ malformed json');
    expect(readStoredUser()).toBeNull();

    // Primitive values
    localStorage.setItem(AUTH_USER_KEY, JSON.stringify(12345));
    expect(readStoredUser()).toBeNull();

    // Missing required identity fields
    localStorage.setItem(AUTH_USER_KEY, JSON.stringify({ user_id: 'not-a-number' }));
    expect(readStoredUser()).toBeNull();

    // Identity present but missing role/plan_id
    localStorage.setItem(
      AUTH_USER_KEY,
      JSON.stringify({
        user_id: 1,
        display_name: 'Incomplete',
        email: 'incomplete@example.com',
      }),
    );
    expect(readStoredUser()).toBeNull();
  });
});
