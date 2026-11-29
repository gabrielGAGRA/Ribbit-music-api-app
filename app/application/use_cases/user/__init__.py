"""User, profile, and family plan use cases."""

from app.application.use_cases.user.add_family_member import (
    AddFamilyMemberUseCase,
)
from app.application.use_cases.user.cancel_subscription_plan import (
    CancelSubscriptionPlanUseCase,
)
from app.application.use_cases.user.change_subscription_plan import (
    ChangeSubscriptionPlanUseCase,
)
from app.application.use_cases.user.change_track_interaction import (
    ChangeTrackInteractionUseCase,
)
from app.application.use_cases.user.delete_track_interaction import (
    DeleteTrackInteractionUseCase,
)
from app.application.use_cases.user.delete_user_account import (
    DeleteUserAccountUseCase,
)
from app.application.use_cases.user.get_annual_stats import (
    GetAnnualListeningStatsUseCase,
)
from app.application.use_cases.user.get_preferred_theme import (
    GetPreferredThemeUseCase,
)
from app.application.use_cases.user.get_user_profile import (
    GetUserProfileUseCase,
)
from app.application.use_cases.user.link_spotify_account import (
    LinkSpotifyAccountUseCase,
)
from app.application.use_cases.user.list_blocked_genres import (
    ListBlockedGenresUseCase,
)
from app.application.use_cases.user.list_family_members import (
    ListFamilyMembersUseCase,
)
from app.application.use_cases.user.list_favorite_genres import (
    ListFavoriteGenresUseCase,
)
from app.application.use_cases.user.list_plans import ListPlansUseCase
from app.application.use_cases.user.list_user_access_history import (
    ListUserAccessHistoryUseCase,
    UserAccessHistoryResult,
)
from app.application.use_cases.user.list_user_interactions import (
    ListUserInteractionsUseCase,
)
from app.application.use_cases.user.remove_family_member import (
    RemoveFamilyMemberUseCase,
)
from app.application.use_cases.user.update_blocked_genres import (
    UpdateBlockedGenresUseCase,
)
from app.application.use_cases.user.update_favorite_genres import (
    UpdateFavoriteGenresUseCase,
)
from app.application.use_cases.user.update_preferred_theme import (
    UpdatePreferredThemeUseCase,
)
from app.application.use_cases.user.update_profile import UpdateProfileUseCase

__all__ = [
    "AddFamilyMemberUseCase",
    "CancelSubscriptionPlanUseCase",
    "ChangeSubscriptionPlanUseCase",
    "ChangeTrackInteractionUseCase",
    "DeleteTrackInteractionUseCase",
    "DeleteUserAccountUseCase",
    "GetAnnualListeningStatsUseCase",
    "GetPreferredThemeUseCase",
    "GetUserProfileUseCase",
    "LinkSpotifyAccountUseCase",
    "ListBlockedGenresUseCase",
    "ListFamilyMembersUseCase",
    "ListFavoriteGenresUseCase",
    "ListPlansUseCase",
    "ListUserAccessHistoryUseCase",
    "ListUserInteractionsUseCase",
    "RemoveFamilyMemberUseCase",
    "UpdateBlockedGenresUseCase",
    "UpdateFavoriteGenresUseCase",
    "UpdatePreferredThemeUseCase",
    "UpdateProfileUseCase",
    "UserAccessHistoryResult",
]
