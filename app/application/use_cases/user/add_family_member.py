"""Use case for adding a dependent member to a family plan."""

import hashlib
import secrets
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from app.domain.exceptions import (
    AuthenticationRequiredError,
    BusinessRuleViolationError,
    DuplicateEntityError,
    EntityNotFoundError,
    PermissionDeniedError,
)
from app.domain.services import FamilyPlanService
lazy from app.application.dtos.user_dtos import AddFamilyMemberCommand
lazy from app.application.ports.repositories.plan_repository import PlanRepositoryPort
lazy from app.application.ports.repositories.user_repository import UserRepositoryPort
lazy from app.application.ports.services.password_hasher import PasswordHasherPort
lazy from app.domain.models.plan import Plan
lazy from app.domain.models.user import User


def _default_hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return f"{salt.hex()}${key.hex()}"


@dataclass(slots=True, frozen=True)
class AddFamilyMemberUseCase:
    """Links or provisions a dependent account under a primary Family plan account."""

    user_repo: UserRepositoryPort
    plan_repo: PlanRepositoryPort
    password_hasher: PasswordHasherPort | None = None
    family_plan_service: FamilyPlanService = field(default_factory=FamilyPlanService)

    def _link_existing(
        self,
        primary_user: User,
        dependent_user_id: int,
        plan: Plan,
    ) -> User:
        dependent_user = self.user_repo.find_by_id(dependent_user_id)
        if not dependent_user:
            raise EntityNotFoundError(f"Dependent user {dependent_user_id} not found.")

        return self._link_existing_user(primary_user, dependent_user, plan)

    def _link_existing_user(
        self,
        primary_user: User,
        dependent_user: User,
        plan: Plan,
    ) -> User:
        if dependent_user.primary_account_id == primary_user.user_id:
            return dependent_user

        if primary_user.user_id is None:
            raise EntityNotFoundError("Primary user has no valid identifier.")
        current_dependents = self.user_repo.list_dependents(primary_user.user_id)
        self.family_plan_service.link_dependent(
            primary_user=primary_user,
            dependent_user=dependent_user,
            plan=plan,
            current_dependents_count=len(current_dependents),
        )
        return self.user_repo.save(dependent_user)

    def _provision_dependent(
        self,
        primary_user: User,
        plan: Plan,
        email: str,
        password: str,
        display_name: str | None,
        birth_date: str | None,
    ) -> User:
        if primary_user.user_id is None:
            raise EntityNotFoundError("Primary user has no valid identifier.")
        current_dependents = self.user_repo.list_dependents(primary_user.user_id)
        if len(current_dependents) + 1 >= plan.max_profiles:
            raise BusinessRuleViolationError(
                f"Family plan profile limit of {plan.max_profiles} reached."
            )

        email_clean = email.strip().lower()
        if self.user_repo.find_by_email(email_clean):
            raise DuplicateEntityError(f"Email {email_clean} is already in use.")

        birth_date_str = birth_date.strip() if birth_date else None
        if not birth_date_str:
            raise BusinessRuleViolationError(
                "Birth date is required when creating a dependent profile."
            )

        try:
            bdate = date.fromisoformat(birth_date_str)
        except (ValueError, TypeError) as exc:
            raise BusinessRuleViolationError("Invalid birth date.") from exc

        today = datetime.now(tz=UTC).date()
        if bdate > today:
            raise BusinessRuleViolationError("Birth date cannot be in the future.")
        age = (
            today.year
            - bdate.year
            - ((today.month, today.day) < (bdate.month, bdate.day))
        )

        if self.password_hasher is not None:
            pw_hash = self.password_hasher.hash_password(password)
        else:
            pw_hash = _default_hash_password(password)

        new_dependent = User(
            user_id=None,
            email=email_clean,
            password_hash=pw_hash,
            display_name=(display_name or "").strip(),
            age=age,
            plan_id=plan.plan_id if plan.plan_id is not None else primary_user.plan_id,
            primary_account_id=primary_user.user_id,
            birth_date=birth_date_str,
        )
        return self.user_repo.save(new_dependent)

    def _add_by_credentials(
        self,
        primary_user: User,
        plan: Plan,
        email: str,
        password: str,
        display_name: str | None,
        birth_date: str | None,
    ) -> User:
        email_clean = email.strip().lower()
        existing_user = self.user_repo.find_by_email(email_clean)
        if existing_user:
            if self.password_hasher is None:
                raise RuntimeError(
                    "Password hasher is required to verify existing account credentials."
                )
            if not self.password_hasher.verify_password(
                password, existing_user.password_hash
            ):
                raise AuthenticationRequiredError("Invalid credentials.")
            if existing_user.user_id is None:
                raise RuntimeError(
                    "Existing family member account is missing its persisted ID."
                )
            return self._link_existing_user(primary_user, existing_user, plan)

        return self._provision_dependent(
            primary_user=primary_user,
            plan=plan,
            email=email_clean,
            password=password,
            display_name=display_name,
            birth_date=birth_date,
        )

    def _resolve_effective_family_plan(self, primary_user: User, plan: Plan) -> Plan:
        if plan.allows_dependents:
            return plan
        if not primary_user.is_admin:
            raise PermissionDeniedError(
                "Current plan does not support adding family members."
            )
        family_plans = [
            candidate
            for candidate in self.plan_repo.list_all()
            if candidate.allows_dependents
        ]
        if family_plans:
            return max(family_plans, key=lambda candidate: candidate.max_profiles)
        return Plan(
            plan_id=plan.plan_id,
            name="Família",
            initial_monthly_price=0.01,
            initial_max_profiles=4,
        )

    def execute(
        self,
        primary_user_id: int,
        dependent_user_id: int | None = None,
        *,
        command: AddFamilyMemberCommand | None = None,
        email: str | None = None,
        password: str | None = None,
        display_name: str | None = None,
        birth_date: str | None = None,
    ) -> User:
        if command is not None:
            primary_user_id = command.primary_user_id
            email = command.email or email
            password = command.password or password
            display_name = command.display_name or display_name
            birth_date = command.birth_date or birth_date
            if command.dependent_user_id is not None:
                dependent_user_id = command.dependent_user_id

        primary_user = self.user_repo.find_by_id(primary_user_id)
        if not primary_user or primary_user.user_id is None:
            raise EntityNotFoundError(f"Primary user {primary_user_id} not found.")

        plan = self.plan_repo.find_by_id(primary_user.plan_id)
        if not plan:
            raise EntityNotFoundError(f"Plan with ID {primary_user.plan_id} not found.")

        if primary_user.primary_account_id is not None:
            raise PermissionDeniedError(
                "A dependent user cannot manage family members."
            )

        if primary_user.is_minor() and not primary_user.is_admin:
            raise PermissionDeniedError("Minor users cannot manage a Family plan.")

        effective_plan = self._resolve_effective_family_plan(primary_user, plan)

        if dependent_user_id is not None and not (email and password):
            return self._link_existing(primary_user, dependent_user_id, effective_plan)

        if email and password:
            return self._add_by_credentials(
                primary_user=primary_user,
                plan=effective_plan,
                email=email,
                password=password,
                display_name=display_name,
                birth_date=birth_date,
            )

        raise BusinessRuleViolationError("Family member details are incomplete.")
