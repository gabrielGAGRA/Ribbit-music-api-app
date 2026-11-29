import { describe, expect, it } from 'vitest';
import { AdminDomainError } from './admin-domain-error';

describe('AdminDomainError', () => {
  it('sets Error properties and defaults code to RULE', () => {
    const error = new AdminDomainError('Regra violada');

    expect(error).toBeInstanceOf(Error);
    expect(error).toBeInstanceOf(AdminDomainError);
    expect(error.name).toBe('AdminDomainError');
    expect(error.message).toBe('Regra violada');
    expect(error.code).toBe('RULE');
  });

  it('preserves explicit error codes', () => {
    const codes = ['AUTH', 'FORBIDDEN', 'NOT_FOUND', 'RULE', 'DUPLICATE', 'API'] as const;

    for (const code of codes) {
      const error = new AdminDomainError(`Erro ${code}`, code);
      expect(error.code).toBe(code);
      expect(error.message).toBe(`Erro ${code}`);
    }
  });
});
