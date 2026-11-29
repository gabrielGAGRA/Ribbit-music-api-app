import { HttpErrorResponse } from '@angular/common/http';
import { describe, expect, it } from 'vitest';
import {
  ApiError,
  isPremiumRequiredError,
  toApiError,
  translateApiErrorMessage,
} from './api-error';

describe('api-error', () => {
  it('normalizes HttpErrorResponse into ApiError', () => {
    const httpErr = new HttpErrorResponse({
      status: 403,
      error: { message: 'Premium required', error: 'PremiumRequiredError' },
    });
    const apiErr = toApiError(httpErr);
    expect(apiErr).toBeInstanceOf(ApiError);
    expect(apiErr.status).toBe(403);
    expect(isPremiumRequiredError(apiErr)).toBe(true);
  });

  it('wraps standard Error instances', () => {
    const apiErr = toApiError(new Error('Network failure'));
    expect(apiErr.message).toBe('Network failure');
    expect(apiErr.status).toBe(500);
  });

  it('handles validation details, status fallbacks, and unknown error values', () => {
    expect(
      toApiError(new HttpErrorResponse({ status: 422, error: { detail: 'Bad field' } })).message,
    ).toBe('Bad field');
    expect(
      toApiError(new HttpErrorResponse({ status: 422, error: { detail: [{ msg: 'Invalid' }] } }))
        .message,
    ).toBe('Invalid');
    expect(
      toApiError(new HttpErrorResponse({ status: 422, error: { detail: [{ not_msg: 123 }] } }))
        .message,
    ).toBe('Não foi possível concluir a operação no servidor.');
    expect(toApiError(new HttpErrorResponse({ status: 0, error: 'raw' })).errorCode).toBe(
      'NetworkError',
    );
    expect(toApiError(new HttpErrorResponse({ status: 401 })).errorCode).toBe(
      'AuthenticationRequiredError',
    );
    expect(toApiError(new HttpErrorResponse({ status: 403 })).errorCode).toBe(
      'PermissionDeniedError',
    );
    expect(toApiError('unknown').status).toBe(500);
    expect(
      toApiError(
        new HttpErrorResponse({
          status: 401,
          error: { message: 'Current password is required and must match.' },
        }),
      ).message,
    ).toBe('A senha atual é obrigatória e deve estar correta.');
    expect(
      toApiError(
        new HttpErrorResponse({
          status: 400,
          error: { message: 'This Spotify account is already linked to another Ribbit profile.' },
        }),
      ).message,
    ).toBe('Esta conta do Spotify já está vinculada a outro perfil do Ribbit.');
    expect(
      toApiError(
        new HttpErrorResponse({
          status: 409,
          error: { message: 'You have already reviewed this track.' },
        }),
      ).message,
    ).toBe(
      'Você já avaliou esta música. Para alterar sua nota ou comentário, exclua sua avaliação atual e envie uma nova.',
    );
  });

  it('translates backend validation and resource error patterns', () => {
    expect(translateApiErrorMessage('Email user@example.com is already in use.')).toBe(
      'Este e-mail já está em uso.',
    );
    expect(translateApiErrorMessage('Primary user 12 not found.')).toBe(
      'Conta principal não encontrada.',
    );
    expect(translateApiErrorMessage("Track 'Night Drive' by 'DJ Ribbit' already exists.")).toBe(
      'Esta faixa já existe no catálogo.',
    );
    expect(translateApiErrorMessage('String should have at least 8 characters')).toBe(
      'O campo deve ter pelo menos 8 caracteres.',
    );
    expect(translateApiErrorMessage('Rating must be between 1 and 5.')).toBe(
      'A nota deve ser entre 1 e 5 estrelas.',
    );
    expect(translateApiErrorMessage('Input should be greater than or equal to -2')).toBe(
      'O valor deve ser maior ou igual a -2.',
    );
    expect(translateApiErrorMessage('Year must be between 1900 and 2100')).toBe(
      'O ano deve estar entre 1900 e 2100.',
    );
    expect(translateApiErrorMessage('Family plan profile limit of 4 reached.')).toBe(
      'Limite de 4 perfis do Plano Família atingido.',
    );
  });

  it('translates all remaining pattern-matched error messages', () => {
    const cases: Array<[input: string, expected: string]> = [
      ['Dependent user 5 not found.', 'Conta dependente não encontrada.'],
      ['Member user 99 not found.', 'Conta dependente não encontrada.'],
      ['Host user 42 not found.', 'Anfitrião não encontrado.'],
      ['User with ID 100 not found.', 'Usuário não encontrado.'],
      ['User 123 not found.', 'Usuário não encontrado.'],
      ['Plan with ID 2 not found.', 'Plano não encontrado.'],
      ['Plan 7 not found.', 'Plano não encontrado.'],
      ['Track with ID 55 not found or inactive.', 'Faixa não encontrada ou indisponível.'],
      ['Track 77 not found.', 'Faixa não encontrada.'],
      ['Playlist with ID 10 not found.', 'Playlist não encontrada.'],
      ['Jam session 333 not found.', 'Sala Jam não encontrada.'],
      [
        'Spotify OAuth state mismatch or expired.',
        'Sessão de conexão com o Spotify expirada ou inválida. Tente novamente.',
      ],
      ['String should have at most 30 characters', 'O campo deve ter no máximo 30 caracteres.'],
      ['value is not a valid email address: missing @', 'Informe um endereço de e-mail válido.'],
      ['Input should be less than or equal to 10', 'O valor deve ser menor ou igual a 10.'],
    ];

    for (const [input, expected] of cases) {
      expect(translateApiErrorMessage(input)).toBe(expected);
    }
  });
});
