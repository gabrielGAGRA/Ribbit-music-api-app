import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { Router } from '@angular/router';
import type {
  CommunityReview,
  DeckPlaylistApiRequest,
  ReferenceSource,
  Song,
  SubscriptionPlan,
} from '@ribbit/shared-types';
import { readInputValue, readNamedFormControl, readSelectValue } from './dom-event-values';
import { FrogComponent, type FrogMood } from './frog.component';
import { IconComponent } from './icon.component';
import { toReferenceSource } from '../core/api-mappers';
import { readAuthToken } from '../core/auth-token.storage';
import { CATALOG_GENRES, hasCanonicalGenre } from '../core/genre-catalog';
import { RibbitStateService } from '../core/ribbit-state.service';
import type { ReviewSortOption } from '../core/song.service';
import { ExploreFilterStateService } from '../features/explore/explore-filter-state.service';

interface WordCloudItem {
  readonly name: string;
}

export const MAX_FAVORITE_GENRES = 3;

export const BACKEND_GENRES: readonly string[] = CATALOG_GENRES;

function readNamedInputValue(form: HTMLFormElement, name: string): string {
  const item = form.elements.namedItem(name);
  if (
    item instanceof HTMLInputElement ||
    item instanceof HTMLSelectElement ||
    item instanceof HTMLTextAreaElement
  ) {
    return item.value.trim();
  }
  return '';
}

function readPositiveNamedId(form: HTMLFormElement, names: readonly string[]): number | undefined {
  for (const name of names) {
    const raw = readNamedInputValue(form, name);
    if (!raw) continue;
    const parsed = Number(raw);
    if (Number.isFinite(parsed) && parsed > 0) {
      return parsed;
    }
  }
  return undefined;
}

function setDefinedEntries(
  target: Record<string, unknown>,
  entries: Readonly<Record<string, unknown>>,
): void {
  for (const [key, value] of Object.entries(entries)) {
    if (value !== undefined) {
      target[key] = value;
    }
  }
}

function toJamDeckSource(value: string): 'livre' | 'curtidas' | 'playlist' {
  if (value === 'curtidas' || value === 'playlist') {
    return value;
  }
  return 'livre';
}

function toReviewSortOption(value: string): ReviewSortOption {
  if (value === 'rating_desc' || value === 'rating_asc' || value === 'recent') {
    return value;
  }
  return 'likes';
}

/** Central modal overlay handling playlist creation, filters, track reviews, Jams, 403 upgrade notices, and mock checkout. */
@Component({
  selector: 'app-modals',
  standalone: true,
  imports: [IconComponent, FrogComponent],
  templateUrl: './modals.component.html',
  styleUrl: './modals.component.css',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ModalsComponent {
  protected readonly state = inject(RibbitStateService);
  private readonly exploreFilters = inject(ExploreFilterStateService);
  private readonly router = inject(Router, { optional: true });

  protected readonly allGenres: readonly string[] = BACKEND_GENRES;

  protected readonly blockableGenres: readonly string[] = BACKEND_GENRES;

  protected readonly searchGenreOptions: readonly string[] = ['Todos', ...BACKEND_GENRES];

  protected readonly availableFilters: readonly string[] = [
    'Referência',
    'Gênero',
    'País',
    'Duração',
    'Data Início / Fim',
    'Lineup',
  ];

  protected readonly wordCloudGenres: readonly WordCloudItem[] = BACKEND_GENRES.map((name) => ({
    name,
  }));

  protected readonly onboardingStep = signal<number>(1);
  protected readonly selectedWordCloudGenres = signal<readonly string[]>([]);
  protected readonly tutorialDemoAction = signal<'idle' | 'like' | 'love' | 'reject'>('idle');
  protected readonly tutorialTopic = signal<'swipe' | 'playlists' | 'jams' | 'family'>('swipe');
  private readonly lastToggledGenre = signal<string>('Rock');
  private readonly ribbyCustomSpeech = signal<string>('');

  protected readonly ribbyMood = computed<FrogMood>(() => {
    const demo = this.tutorialDemoAction();
    if (demo === 'love' || demo === 'like') return 'excited';
    const step = this.onboardingStep();
    if (step === 1) return 'wave';
    if (step === 2) return 'talk';
    return 'celebrate';
  });

  protected readonly ribbySpeech = computed<string>(() => {
    const custom = this.ribbyCustomSpeech();
    if (custom) return custom;
    const step = this.onboardingStep();
    if (step === 1) {
      const topic = this.tutorialTopic();
      if (topic === 'playlists') {
        return 'Nas Playlists Contextuais, você escolhe uma playlist de referência ou intervalo de datas e eu monto um deck sob medida pra você aprovar no swipe!';
      }
      if (topic === 'jams') {
        return 'Nas Jams Colaborativas, você cria uma sala ao vivo com seus amigos: todo mundo vota nas faixas e o som só entra na fila quando a galera aprova!';
      }
      if (topic === 'family') {
        return 'No Plano Família, a Conta Pai gerencia até 3 Contas Filhas com proteção automática contra músicas explícitas para menores de 18 anos!';
      }
      return 'Ei! Que bom que você pulou aqui no Lago! Eu sou o Ribby. Testa aí embaixo como funciona o nosso Swipe Musical ou clique nos temas pra eu te contar os segredos!';
    }
    if (step === 2) {
      const count = this.selectedWordCloudGenres().length;
      if (count === 0) {
        return 'Toque em até 3 bolhas que têm a sua cara — ou siga direto sem marcar nenhuma para explorar todo o catálogo!';
      }
      return `Boa! "${this.lastToggledGenre()}" tem uma vibe única! Já anotei ${count}/${MAX_FAVORITE_GENRES} estilo(s) pra calibrar as suas descobertas.`;
    }
    const chosen = this.selectedWordCloudGenres();
    if (chosen.length === 0) {
      return `Tudo pronto, ${this.state.userName()}! Seu radar está aberto para todos os gêneros do catálogo. Para onde vamos saltar agora?`;
    }
    return `Tudo sintonizado, ${this.state.userName()}! Seu radar já está vibrando com ${chosen.join(', ')}. Para onde vamos saltar agora?`;
  });

  private readonly activeFilters = signal<readonly string[]>(['Referência', 'Gênero']);
  protected readonly jamDeckSource = signal<'livre' | 'curtidas' | 'playlist'>('livre');
  protected readonly rating = signal<number>(5);
  protected readonly paymentMethod = signal<'card' | 'pix'>('card');
  protected readonly searchGenreDraft = signal<string>('Todos');
  protected readonly searchArtistDraft = signal<string>('');
  protected readonly searchAlbumDraft = signal<string>('');
  protected readonly searchCountryDraft = signal<string>('');
  protected readonly searchMinDurationDraft = signal<number | null>(null);
  protected readonly searchMaxDurationDraft = signal<number | null>(null);
  protected readonly searchStartDateDraft = signal<string>('');
  protected readonly searchEndDateDraft = signal<string>('');
  protected readonly searchMinRatingDraft = signal<number | null>(null);
  protected readonly starScale: readonly number[] = [1, 2, 3, 4, 5];

  constructor() {
    effect(() => {
      const modal = this.state.activeModal();
      if (modal === 'search-filters') {
        this.searchGenreDraft.set(this.state.searchFilterGenre());
        this.searchArtistDraft.set(this.state.searchFilterArtist());
        this.searchAlbumDraft.set(this.exploreFilters.album());
        this.searchCountryDraft.set(this.exploreFilters.country());
        this.searchMinDurationDraft.set(this.exploreFilters.minDuration());
        this.searchMaxDurationDraft.set(this.exploreFilters.maxDuration());
        this.searchStartDateDraft.set(this.state.searchFilterStartDate());
        this.searchEndDateDraft.set(this.state.searchFilterEndDate());
        this.searchMinRatingDraft.set(this.state.searchFilterMinRating());
      } else if (modal === 'filters') {
        untracked(() => {
          if (readAuthToken()) {
            this.state.setSelectedGenres(this.state.favoriteGenres());
          }
        });
      } else if (modal === 'onboarding') {
        untracked(() => {
          this.selectedWordCloudGenres.set(
            [...this.state.favoriteGenres()].slice(0, MAX_FAVORITE_GENRES),
          );
        });
      } else if (modal === 'details') {
        this.rating.set(5);
      }
    });
  }

  protected readonly currentSong = computed<Song>(() => this.state.currentSong());
  protected readonly detailsSong = computed<Song>(() => this.state.detailsTargetSong());
  protected readonly trackReviews = computed<readonly CommunityReview[]>(() =>
    this.state.activeTrackReviews(),
  );
  protected readonly hasOwnReview = computed<boolean>(() => {
    const uid = this.state.userId();
    return uid !== null && this.trackReviews().some((r) => r.userId === uid);
  });
  protected readonly checkoutPlan = computed<SubscriptionPlan | null>(() =>
    this.state.pendingCheckoutPlan(),
  );

  protected readonly playlistViewName = computed<string>(() => {
    const modal = this.state.activeModal();
    if (modal && modal.startsWith('playlist-view:')) {
      return modal.split('playlist-view:')[1] ?? 'Playlist';
    }
    return 'Playlist';
  });

  protected readonly playlistViewSongs = computed<readonly Song[]>(() => {
    const name = this.playlistViewName();
    const matched = this.state.playlists().find((p) => p.name === name);
    return matched?.songs ?? this.state.songs().slice(0, 4);
  });

  protected closeOnBackdrop(event: MouseEvent): void {
    if (event.target === event.currentTarget) {
      if (this.state.activeModal() === 'onboarding') {
        this.finishOnboarding();
        return;
      }
      this.closeModal();
    }
  }

  protected closeModal(): void {
    this.state.setModal(null);
  }

  protected isPlaylistViewModal(): boolean {
    const modal = this.state.activeModal();
    return modal !== null && modal.startsWith('playlist-view');
  }

  protected saveQueueAsPlaylist(event: Event): void {
    event.preventDefault();
    if (!(event.target instanceof HTMLFormElement)) return;
    const form = event.target;
    const queueName = readNamedInputValue(form, 'queueName') || 'Fim de tarde sem pressa';
    const description = readNamedInputValue(form, 'queueDescription');
    this.state.createPlaylist(
      queueName,
      null,
      description ? { description } : {},
      this.state.queueSongs(),
    );
    this.closeModal();
    this.state.setPage('playlists');
    void this.router?.navigate(['/playlists']).catch(() => false);
  }

  protected selectSearchGenre(genre: string): void {
    this.searchGenreDraft.set(genre);
  }

  protected updateSearchArtistDraft(event: Event): void {
    this.searchArtistDraft.set(readInputValue(event));
  }

  protected updateSearchAlbumDraft(event: Event): void {
    this.searchAlbumDraft.set(readInputValue(event));
  }

  protected updateSearchCountryDraft(event: Event): void {
    this.searchCountryDraft.set(readInputValue(event));
  }

  private parseNonNegativeInt(raw: string): number | null {
    const trimmed = raw.trim();
    if (!trimmed) return null;
    const parsed = Number(trimmed);
    return Number.isFinite(parsed) && parsed >= 0 ? Math.floor(parsed) : null;
  }

  protected updateSearchMinDurationDraft(event: Event): void {
    this.searchMinDurationDraft.set(this.parseNonNegativeInt(readInputValue(event)));
  }

  protected updateSearchMaxDurationDraft(event: Event): void {
    this.searchMaxDurationDraft.set(this.parseNonNegativeInt(readInputValue(event)));
  }

  protected updateSearchStartDateDraft(event: Event): void {
    this.searchStartDateDraft.set(readInputValue(event));
  }

  protected updateSearchEndDateDraft(event: Event): void {
    this.searchEndDateDraft.set(readInputValue(event));
  }

  protected updateSearchMinRating(event: Event): void {
    const raw = readSelectValue(event).trim();
    if (!raw) {
      this.searchMinRatingDraft.set(null);
      return;
    }
    const parsed = Number(raw);
    this.searchMinRatingDraft.set(
      Number.isFinite(parsed) && parsed >= 1 && parsed <= 5 ? parsed : null,
    );
  }

  protected applyFilters(): void {
    this.state.searchFilterGenre.set(this.searchGenreDraft());
    this.state.searchFilterArtist.set(this.searchArtistDraft().trim());
    this.exploreFilters.album.set(this.searchAlbumDraft().trim());
    this.exploreFilters.country.set(this.searchCountryDraft().trim());
    this.exploreFilters.minDuration.set(this.searchMinDurationDraft());
    this.exploreFilters.maxDuration.set(this.searchMaxDurationDraft());
    this.state.searchFilterStartDate.set(this.searchStartDateDraft());
    this.state.searchFilterEndDate.set(this.searchEndDateDraft());
    this.state.searchFilterMinRating.set(this.searchMinRatingDraft());
    this.state.searchFilterYear.set(undefined);
    this.closeModal();
    this.state.notify('Filtros de busca aplicados.');
  }

  protected isGenreSelected(genre: string): boolean {
    return hasCanonicalGenre(this.state.selectedGenres(), genre);
  }

  protected toggleSelectedGenre(genre: string): void {
    const list = this.state.selectedGenres();
    if (hasCanonicalGenre(list, genre)) {
      this.state.setSelectedGenres(list.filter((g) => !hasCanonicalGenre([g], genre)));
      return;
    }
    if (list.length >= MAX_FAVORITE_GENRES) {
      this.state.notify(`Selecione no máximo ${MAX_FAVORITE_GENRES} gêneros favoritos.`);
      return;
    }
    this.state.setSelectedGenres([...list, genre]);
    if (hasCanonicalGenre(this.state.blockedGenres(), genre)) {
      this.state.setBlockedGenres(
        this.state.blockedGenres().filter((g) => !hasCanonicalGenre([g], genre)),
      );
    }
  }

  protected isGenreBlocked(genre: string): boolean {
    return hasCanonicalGenre(this.state.blockedGenres(), genre);
  }

  protected toggleBlockedGenre(genre: string): void {
    const list = this.state.blockedGenres();
    const alreadyBlocked = hasCanonicalGenre(list, genre);
    const updated = alreadyBlocked
      ? list.filter((g) => !hasCanonicalGenre([g], genre))
      : [...list, genre];
    if (
      !alreadyBlocked &&
      this.state.hasPaidAccess() &&
      hasCanonicalGenre(this.state.selectedGenres(), genre)
    ) {
      this.state.setSelectedGenres(
        this.state.selectedGenres().filter((g) => !hasCanonicalGenre([g], genre)),
      );
    }
    this.state.setBlockedGenres(updated);
  }

  protected saveFrequencies(): void {
    this.state.saveFavoriteGenres(this.state.selectedGenres());
    this.closeModal();
    if (!readAuthToken()) {
      this.state.notify('Sua frequência foi atualizada.');
    }
  }

  protected isFilterActive(filter: string): boolean {
    return this.activeFilters().includes(filter);
  }

  protected toggleFilter(filter: string): void {
    const list = this.activeFilters();
    this.activeFilters.set(
      list.includes(filter) ? list.filter((f) => f !== filter) : [...list, filter],
    );
  }

  protected createPlaylistFromForm(event: Event): void {
    event.preventDefault();
    if (!(event.target instanceof HTMLFormElement)) return;
    const form = event.target;
    const name = readNamedInputValue(form, 'name') || 'Minha nova frequência';
    let duration: number | null = null;
    if (this.isFilterActive('Duração')) {
      const rawDuration = Number(readNamedInputValue(form, 'duration'));
      if (Number.isFinite(rawDuration) && rawDuration >= 1) {
        duration = Math.min(600, Math.round(rawDuration));
      }
    }
    const extraFilters = this.extractPlaylistFilters(form);

    this.state.createPlaylist(name, duration, extraFilters);
    this.closeModal();
    this.state.setPage('playlists');
    void this.router?.navigate(['/playlists']).catch(() => false);
  }

  protected addToExistingPlaylist(index: number): void {
    this.state.addSongToPlaylist(index);
    this.closeModal();
  }

  protected openCreateFromAdd(): void {
    this.state.setModal('playlist');
  }

  protected updateJamDeckSource(event: Event): void {
    this.jamDeckSource.set(toJamDeckSource(readSelectValue(event)));
  }

  protected createJamFromForm(event: Event): void {
    event.preventDefault();
    if (!(event.target instanceof HTMLFormElement)) return;
    const form = event.target;
    const roomName = readNamedInputValue(form, 'roomName') || this.state.jamState().roomName;
    const durationMinutes = this.parseJamDuration(form);
    const threshold = Number(readNamedInputValue(form, 'threshold')) || 3;
    const deckSource = toJamDeckSource(
      readNamedInputValue(form, 'deck_source') || this.jamDeckSource() || 'livre',
    );
    const sourcePlaylistId = this.parseJamSourcePlaylist(form, deckSource);
    const maxSuperlikes = Number(readNamedInputValue(form, 'max_superlikes')) || 5;

    this.state.createJamRoom({
      room_name: roomName,
      duration_minutes: durationMinutes,
      skip_votes_threshold: threshold,
      deck_source: deckSource,
      source_playlist_id: sourcePlaylistId,
      max_superlikes: maxSuperlikes,
    });
    this.closeModal();
    this.state.setPage('jams');
    void this.router?.navigate(['/jams']).catch(() => false);
  }

  private parseJamDuration(form: HTMLFormElement): number {
    const hours = Number(readNamedInputValue(form, 'hours')) || 0;
    const minutes = Number(readNamedInputValue(form, 'minutes')) || 0;
    return Math.max(15, hours * 60 + minutes);
  }

  private parseJamSourcePlaylist(
    form: HTMLFormElement,
    deckSource: 'livre' | 'curtidas' | 'playlist',
  ): number | null {
    if (deckSource !== 'playlist') {
      return null;
    }
    const raw = readNamedInputValue(form, 'source_playlist_id');
    const parsed = Number(raw);
    return parsed > 0 ? parsed : null;
  }

  protected rateSong(stars: number): void {
    if (this.hasOwnReview()) {
      this.state.notifyDuplicateReviewAttempt();
      return;
    }
    this.rating.set(stars);
  }

  protected submitTrackComment(event: Event): void {
    event.preventDefault();
    const input = readNamedFormControl(event.target, 'commentText');
    if (!input) return;
    const text = input.value.trim();
    const currentRating = this.rating();
    if (currentRating >= 1 && currentRating <= 5) {
      this.state.publishTrackReview(currentRating, text);
      input.value = '';
    }
  }

  protected updateTrackReviewSort(event: Event): void {
    const sortBy = toReviewSortOption(readSelectValue(event));
    this.state.loadReviewsForTrack(this.detailsSong(), sortBy);
  }

  protected deleteReview(reviewId: number): void {
    this.state.deleteTrackReview(reviewId);
  }

  protected isOwnReview(review: CommunityReview): boolean {
    const uid = this.state.userId();
    return uid !== null && review.userId === uid;
  }

  protected selectPaymentMethod(method: 'card' | 'pix'): void {
    this.paymentMethod.set(method);
  }

  protected submitCheckout(event: Event): void {
    event.preventDefault();
    this.state.confirmMockPlanCheckout(this.paymentMethod());
  }

  protected goToPlansFromUpgrade(): void {
    this.closeModal();
    this.state.setPage('plans');
    void this.router?.navigate(['/plans']).catch(() => false);
  }

  protected goToSettingsFromSpotify(): void {
    this.closeModal();
    this.state.setPage('settings');
    void this.router?.navigate(['/settings']).catch(() => false);
  }

  protected addBySwipe(): void {
    this.closeModal();
    this.state.setPage('discover');
    void this.router?.navigate(['/discover']).catch(() => false);
    this.state.notify('Descubra músicas e use + para adicionar à playlist.');
  }

  protected confirmDeleteAccount(): void {
    this.state.deleteAccount();
  }

  protected goToExploreRadar(): void {
    this.closeModal();
    this.state.setPage('explore');
    void this.router?.navigate(['/explore']).catch(() => false);
  }

  private extractPlaylistFilters(
    form: HTMLFormElement,
  ): Omit<DeckPlaylistApiRequest, 'name' | 'duration_minutes'> {
    const res: Record<string, unknown> = {};
    const genre = this.isFilterActive('Gênero') ? readNamedInputValue(form, 'genre') : '';
    const artists = this.extractPlaylistArtists(form);
    const artist = artists.length === 1 ? artists[0] : artists.length > 1 ? artists : undefined;
    const { referencePlaylistId, sourcePlaylistId, referenceSource } =
      this.extractPlaylistSources(form);

    setDefinedEntries(res, {
      genre: genre || undefined,
      artist,
      country: readNamedInputValue(form, 'country') || undefined,
      description: readNamedInputValue(form, 'description') || undefined,
      year: this.extractPlaylistYears(form),
      reference_playlist_id: referencePlaylistId,
      source_playlist_id: sourcePlaylistId,
      reference_source: referenceSource,
    });
    Object.assign(res, this.extractPlaylistDates(form));

    return res;
  }

  private extractPlaylistDates(form: HTMLFormElement): { startDate?: string; endDate?: string } {
    const startDate = readNamedInputValue(form, 'startDate');
    const endDate = readNamedInputValue(form, 'endDate');
    return {
      ...(startDate ? { startDate } : {}),
      ...(endDate ? { endDate } : {}),
    };
  }

  private extractPlaylistArtists(form: HTMLFormElement): string[] {
    if (!this.isFilterActive('Lineup')) {
      return [];
    }
    const lineup = readNamedInputValue(form, 'lineup');
    return lineup
      ? lineup
          .split(',')
          .map((a) => a.trim())
          .filter((item) => item.length > 0)
      : [];
  }

  private isDateFilterActive(): boolean {
    return (
      this.isFilterActive('Data Início / Fim') ||
      this.isFilterActive('Data Início e Fim') ||
      this.isFilterActive('Data') ||
      this.isFilterActive('Época')
    );
  }

  private extractPlaylistYears(form: HTMLFormElement): number[] | undefined {
    if (!this.isDateFilterActive()) {
      return undefined;
    }
    const startDate = readNamedInputValue(form, 'startDate');
    const endDate = readNamedInputValue(form, 'endDate');
    if (!startDate && !endDate) {
      return undefined;
    }
    const startYear = startDate ? Number(startDate.split('-')[0]) : 1970;
    const endYear = endDate ? Number(endDate.split('-')[0]) : new Date().getUTCFullYear();
    if (!Number.isNaN(startYear) && !Number.isNaN(endYear) && startYear <= endYear) {
      return Array.from({ length: endYear - startYear + 1 }, (_, i) => startYear + i);
    }
    return undefined;
  }

  private extractPlaylistSources(form: HTMLFormElement): {
    referencePlaylistId?: number;
    sourcePlaylistId?: number;
    referenceSource?: ReferenceSource;
  } {
    const isRefActive = this.isFilterActive('Referência');
    const explicitSource = readPositiveNamedId(form, ['source_playlist_id', 'sourcePlaylistId']);
    const refId = isRefActive
      ? readPositiveNamedId(form, ['referencePlaylistId', 'source_playlist_id', 'sourcePlaylistId'])
      : undefined;
    const sourcePlaylistId = explicitSource ?? refId;
    const referenceSource = isRefActive
      ? (toReferenceSource(readNamedInputValue(form, 'referenceSource')) ?? undefined)
      : undefined;

    return {
      referencePlaylistId: refId,
      sourcePlaylistId,
      ...(referenceSource ? { referenceSource } : {}),
    };
  }

  protected nextOnboardingStep(): void {
    this.ribbyCustomSpeech.set('');
    this.onboardingStep.update((s) => Math.min(3, s + 1));
  }

  protected prevOnboardingStep(): void {
    this.ribbyCustomSpeech.set('');
    this.onboardingStep.update((s) => Math.max(1, s - 1));
  }

  protected goToOnboardingStep(step: number): void {
    this.ribbyCustomSpeech.set('');
    this.onboardingStep.set(Math.max(1, Math.min(3, step)));
  }

  protected selectTutorialTopic(topic: 'swipe' | 'playlists' | 'jams' | 'family'): void {
    this.ribbyCustomSpeech.set('');
    this.tutorialTopic.set(topic);
  }

  protected triggerDemoSwipe(action: 'like' | 'love' | 'reject'): void {
    this.tutorialDemoAction.set(action);
    if (action === 'like') {
      this.ribbyCustomSpeech.set(
        'Deslizou pra direita! A música vai direto pras suas Curtidas (ou pra Playlist que você marcou no seletor)!',
      );
    } else if (action === 'love') {
      this.ribbyCustomSpeech.set(
        'Superlike! Deslizou pra cima quando a música arrepia: ela entra nas suas Amadas com destaque especial!',
      );
    } else {
      this.ribbyCustomSpeech.set(
        'Deslizou pra esquerda! Sem estresse: eu entendo o recado e não repito mais essa faixa no seu lago.',
      );
    }
    setTimeout(() => {
      if (this.tutorialDemoAction() === action) {
        this.tutorialDemoAction.set('idle');
      }
    }, 850);
  }

  protected pokeRibby(): void {
    const phrases = [
      'Ribbit! Sabia que você pode usar uma playlist sua como referência pra criar outra?',
      'Ribbit! Dica de ouro: na Descoberta você escolhe na lateral direita se o swipe salva nas Curtidas ou direto numa Playlist!',
      'Ribbit! Nas Jams, se a galera der Superlike suficiente, a música fura a fila na hora!',
    ];
    const random = phrases[Math.floor(Math.random() * phrases.length)] ?? phrases[0] ?? '';
    this.ribbyCustomSpeech.set(random);
  }

  protected isWordCloudSelected(genre: string): boolean {
    return hasCanonicalGenre(this.selectedWordCloudGenres(), genre);
  }

  protected toggleWordCloudGenre(genre: string): void {
    this.ribbyCustomSpeech.set('');
    const list = this.selectedWordCloudGenres();
    if (hasCanonicalGenre(list, genre)) {
      this.selectedWordCloudGenres.set(list.filter((g) => !hasCanonicalGenre([g], genre)));
      return;
    }
    if (list.length >= MAX_FAVORITE_GENRES) {
      this.ribbyCustomSpeech.set(
        `Você pode escolher no máximo ${MAX_FAVORITE_GENRES} gêneros! Desmarque um se quiser trocar.`,
      );
      this.state.notify(`Selecione no máximo ${MAX_FAVORITE_GENRES} gêneros.`);
      return;
    }
    this.lastToggledGenre.set(genre);
    this.selectedWordCloudGenres.set([...list, genre]);
  }

  protected savePreferencesAndNext(): void {
    this.ribbyCustomSpeech.set('');
    const chosen = this.selectedWordCloudGenres().slice(0, MAX_FAVORITE_GENRES);
    this.state.saveFavoriteGenres(chosen);
    if (typeof localStorage !== 'undefined') {
      const email = this.state.userEmail() || 'user';
      localStorage.setItem(`ribbit:onboarding_done:${email}`, 'true');
    }
    this.onboardingStep.set(3);
  }

  protected finishOnboarding(): void {
    this.ribbyCustomSpeech.set('');
    const chosen = this.selectedWordCloudGenres().slice(0, MAX_FAVORITE_GENRES);
    this.state.saveFavoriteGenres(chosen);
    if (typeof localStorage !== 'undefined') {
      const email = this.state.userEmail() || 'user';
      localStorage.setItem(`ribbit:onboarding_done:${email}`, 'true');
    }
    this.closeModal();
    this.onboardingStep.set(1);
  }

  protected finishAndNavigate(page: string): void {
    this.finishOnboarding();
    this.state.setPage(page);
    if (this.router) {
      void this.router.navigate([`/${page}`]).catch(() => false);
    }
  }
}
