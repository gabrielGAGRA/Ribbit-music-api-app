"""Unit tests for AddFamilyMemberUseCase."""

from unittest.mock import MagicMock

import pytest

from app.application.dtos.user_dtos import AddFamilyMemberCommand
from app.application.ports.repositories.plan_repository import PlanRepositoryPort
from app.application.ports.repositories.user_repository import UserRepositoryPort
from app.application.ports.services.password_hasher import PasswordHasherPort
from app.application.use_cases.user.add_family_member import AddFamilyMemberUseCase
from app.domain.exceptions import (
    AuthenticationRequiredError,
    BusinessRuleViolationError,
    DuplicateEntityError,
    EntityNotFoundError,
    PermissionDeniedError,
)
from app.domain.models.plan import Plan
from app.domain.models.user import User


def test_add_family_member_primary_user_not_found_raises_error() -> None:
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = None
    plan_repo = MagicMock(spec=PlanRepositoryPort)

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    with pytest.raises(EntityNotFoundError, match="Primary user 1 not found"):
        use_case.execute(primary_user_id=1, dependent_user_id=2)

    user_repo.save.assert_not_called()


def test_add_family_member_plan_not_found_raises_error() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=99,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = primary_user
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = None

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    with pytest.raises(EntityNotFoundError, match="Plan with ID 99 not found"):
        use_case.execute(primary_user_id=1, dependent_user_id=2)

    user_repo.save.assert_not_called()


def test_add_family_member_plan_disallows_dependents_raises_permission_denied() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=2,
    )
    individual_plan = Plan(
        plan_id=2,
        name="Premium Individual",
        initial_monthly_price=19.90,
        initial_max_profiles=1,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = primary_user
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = individual_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    with pytest.raises(
        PermissionDeniedError,
        match="Current plan does not support adding family members",
    ):
        use_case.execute(primary_user_id=1, dependent_user_id=2)

    user_repo.save.assert_not_called()


def test_add_family_member_by_dependent_user_raises_permission_denied() -> None:
    dependent_caller = User(
        user_id=2,
        email="dep@test.com",
        password_hash="hash",
        display_name="Dependent",
        age=20,
        plan_id=3,
        primary_account_id=1,
    )
    family_plan = Plan(
        plan_id=3,
        name="Family",
        initial_monthly_price=34.90,
        initial_max_profiles=6,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = dependent_caller
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    with pytest.raises(
        PermissionDeniedError,
        match="A dependent user cannot manage family members",
    ):
        use_case.execute(primary_user_id=2, dependent_user_id=3)

    user_repo.save.assert_not_called()


def test_add_family_member_self_link_raises_business_rule_violation() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    family_plan = Plan(
        plan_id=3,
        name="Family",
        initial_monthly_price=34.90,
        initial_max_profiles=6,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = primary_user
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    with pytest.raises(
        BusinessRuleViolationError,
        match="A user cannot add themselves as a dependent",
    ):
        use_case.execute(primary_user_id=1, dependent_user_id=1)

    user_repo.save.assert_not_called()


def test_add_family_member_dependent_user_not_found_raises_error() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    family_plan = Plan(
        plan_id=3,
        name="Family",
        initial_monthly_price=34.90,
        initial_max_profiles=6,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.side_effect = [primary_user, None]
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    with pytest.raises(EntityNotFoundError, match="Dependent user 2 not found"):
        use_case.execute(primary_user_id=1, dependent_user_id=2)

    user_repo.save.assert_not_called()


def test_add_family_member_already_linked_to_same_primary_is_idempotent() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    dependent_user = User(
        user_id=2,
        email="dep@test.com",
        password_hash="hash",
        display_name="Dependent",
        age=19,
        plan_id=3,
        primary_account_id=1,
    )
    family_plan = Plan(
        plan_id=3,
        name="Family",
        initial_monthly_price=34.90,
        initial_max_profiles=6,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.side_effect = [primary_user, dependent_user]
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)
    result = use_case.execute(primary_user_id=1, dependent_user_id=2)

    assert result is dependent_user
    user_repo.list_dependents.assert_not_called()
    user_repo.save.assert_not_called()


def test_add_family_member_linked_to_another_family_raises_business_rule_violation() -> (
    None
):
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    dependent_user = User(
        user_id=2,
        email="dep@test.com",
        password_hash="hash",
        display_name="Dependent",
        age=19,
        plan_id=3,
        primary_account_id=99,
    )
    family_plan = Plan(
        plan_id=3,
        name="Family",
        initial_monthly_price=34.90,
        initial_max_profiles=6,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.side_effect = [primary_user, dependent_user]
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    with pytest.raises(
        BusinessRuleViolationError,
        match="already linked to another family account",
    ):
        use_case.execute(primary_user_id=1, dependent_user_id=2)

    user_repo.save.assert_not_called()


def test_add_family_member_quota_exceeded_raises_business_rule_violation() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    existing_dependent = User(
        user_id=2,
        email="dep1@test.com",
        password_hash="hash",
        display_name="Dep1",
        age=18,
        plan_id=3,
        primary_account_id=1,
    )
    new_dependent = User(
        user_id=3,
        email="dep2@test.com",
        password_hash="hash",
        display_name="Dep2",
        age=16,
        plan_id=1,
    )
    duo_plan = Plan(
        plan_id=3,
        name="Duo",
        initial_monthly_price=24.90,
        initial_max_profiles=2,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.side_effect = [primary_user, new_dependent]
    user_repo.list_dependents.return_value = [existing_dependent]
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = duo_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    with pytest.raises(
        BusinessRuleViolationError,
        match="Family plan profile limit of 2 reached",
    ):
        use_case.execute(primary_user_id=1, dependent_user_id=3)

    user_repo.save.assert_not_called()


def test_add_family_member_links_account_and_updates_plan_successfully() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    dependent_user = User(
        user_id=2,
        email="dep@test.com",
        password_hash="hash",
        display_name="Dependent",
        age=15,
        plan_id=1,
    )
    family_plan = Plan(
        plan_id=3,
        name="Family",
        initial_monthly_price=34.90,
        initial_max_profiles=6,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.side_effect = [primary_user, dependent_user]
    user_repo.list_dependents.return_value = []
    user_repo.save.side_effect = lambda u: u
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)
    result = use_case.execute(primary_user_id=1, dependent_user_id=2)

    assert result is dependent_user
    assert result.primary_account_id == 1
    assert result.plan_id == 3
    user_repo.save.assert_called_once_with(dependent_user)


def test_add_family_member_authenticates_and_links_existing_account() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="primary-hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    existing_user = User(
        user_id=2,
        email="existing@test.com",
        password_hash="existing-hash",
        display_name="Existing",
        age=25,
        plan_id=1,
    )
    family_plan = Plan(
        plan_id=3,
        name="Family",
        initial_monthly_price=34.90,
        initial_max_profiles=6,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = primary_user
    user_repo.find_by_email.return_value = existing_user
    user_repo.list_dependents.return_value = []
    user_repo.save.side_effect = lambda user: user
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan
    password_hasher = MagicMock(spec=PasswordHasherPort)
    password_hasher.verify_password.return_value = True

    use_case = AddFamilyMemberUseCase(
        user_repo=user_repo,
        plan_repo=plan_repo,
        password_hasher=password_hasher,
    )
    result = use_case.execute(
        primary_user_id=1,
        email=" EXISTING@Test.com ",
        password="account-password",
    )

    assert result is existing_user
    assert result.primary_account_id == 1
    assert result.plan_id == 3
    assert result.password_hash == "existing-hash"
    password_hasher.verify_password.assert_called_once_with(
        "account-password",
        "existing-hash",
    )
    user_repo.find_by_email.assert_called_once_with("existing@test.com")
    user_repo.save.assert_called_once_with(existing_user)


def test_add_family_member_rejects_existing_account_with_wrong_password() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="primary-hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    existing_user = User(
        user_id=2,
        email="existing@test.com",
        password_hash="existing-hash",
        display_name="Existing",
        age=25,
        plan_id=1,
    )
    family_plan = Plan(
        plan_id=3,
        name="Family",
        initial_monthly_price=34.90,
        initial_max_profiles=6,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = primary_user
    user_repo.find_by_email.return_value = existing_user
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan
    password_hasher = MagicMock(spec=PasswordHasherPort)
    password_hasher.verify_password.return_value = False

    use_case = AddFamilyMemberUseCase(
        user_repo=user_repo,
        plan_repo=plan_repo,
        password_hasher=password_hasher,
    )

    with pytest.raises(AuthenticationRequiredError, match="Invalid credentials"):
        use_case.execute(
            primary_user_id=1,
            email="existing@test.com",
            password="wrong-password",
        )

    user_repo.save.assert_not_called()
    user_repo.list_dependents.assert_not_called()


def test_add_family_member_provisioning_minor_succeeds() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    family_plan = Plan(
        plan_id=3,
        name="Family",
        initial_monthly_price=34.90,
        initial_max_profiles=6,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = primary_user
    user_repo.find_by_email.return_value = None
    user_repo.list_dependents.return_value = []
    user_repo.save.side_effect = lambda u: u

    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)
    result = use_case.execute(
        primary_user_id=1,
        email="child@test.com",
        password="secretpassword",
        display_name="Child Profile",
        birth_date="2014-06-10",
    )

    assert result.email == "child@test.com"
    assert result.display_name == "Child Profile"
    assert result.primary_account_id == 1
    assert result.plan_id == 3
    assert result.birth_date == "2014-06-10"
    assert result.is_minor() is True
    user_repo.save.assert_called_once()


def test_add_family_member_provisioning_email_conflict_after_lookup_raises() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    existing_user = User(
        user_id=5,
        email="taken@test.com",
        password_hash="hash",
        display_name="Taken",
        age=22,
        plan_id=1,
    )
    family_plan = Plan(
        plan_id=3,
        name="Family",
        initial_monthly_price=34.90,
        initial_max_profiles=6,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = primary_user
    user_repo.find_by_email.side_effect = [None, existing_user]
    user_repo.list_dependents.return_value = []

    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    with pytest.raises(DuplicateEntityError, match="is already in use"):
        use_case.execute(
            primary_user_id=1,
            email="taken@test.com",
            password="secretpassword",
            display_name="Taken",
            birth_date="2012-01-01",
        )


def test_add_family_member_provisioning_future_birth_date_raises_violation() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    family_plan = Plan(
        plan_id=3,
        name="Family",
        initial_monthly_price=34.90,
        initial_max_profiles=6,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = primary_user
    user_repo.find_by_email.return_value = None
    user_repo.list_dependents.return_value = []

    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    with pytest.raises(BusinessRuleViolationError, match="cannot be in the future"):
        use_case.execute(
            primary_user_id=1,
            email="future@test.com",
            password="secretpassword",
            display_name="Future",
            birth_date="2099-01-01",
        )


def test_add_family_member_allows_admin_on_free_plan_to_link_and_provision() -> None:
    admin_user = User(
        user_id=1,
        email="admin@test.com",
        password_hash="hash",
        display_name="Admin",
        age=30,
        plan_id=1,
        is_admin=True,
    )
    dependent_existing = User(
        user_id=2,
        email="child1@test.com",
        password_hash="hash",
        display_name="Child One",
        age=14,
        plan_id=1,
    )
    free_plan = Plan(
        plan_id=1,
        name="Free",
        initial_monthly_price=0.0,
        initial_max_profiles=1,
    )
    family_plan = Plan(
        plan_id=3,
        name="Família",
        initial_monthly_price=27.90,
        initial_max_profiles=4,
    )

    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.side_effect = {1: admin_user, 2: dependent_existing}.get
    user_repo.find_by_email.return_value = None
    user_repo.list_dependents.return_value = []
    user_repo.save.side_effect = lambda user: user

    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = free_plan
    plan_repo.list_all.return_value = [free_plan, family_plan]

    hasher = MagicMock(spec=PasswordHasherPort)
    hasher.hash_password.return_value = "hashed_pw"

    use_case = AddFamilyMemberUseCase(
        user_repo=user_repo,
        plan_repo=plan_repo,
        password_hasher=hasher,
    )

    linked = use_case.execute(primary_user_id=1, dependent_user_id=2)
    assert linked.primary_account_id == 1
    assert linked.plan_id == 3

    provisioned = use_case.execute(
        primary_user_id=1,
        email="newchild@test.com",
        password="secretpassword",
        display_name="New Child",
        birth_date="2014-05-01",
    )
    assert provisioned.primary_account_id == 1
    assert provisioned.plan_id == 3


def test_add_family_member_rejects_minor_as_primary_account() -> None:
    minor_primary = User(
        user_id=1,
        email="minor@test.com",
        password_hash="hash",
        display_name="Minor",
        age=16,
        plan_id=3,
    )
    family_plan = Plan(
        plan_id=3,
        name="Família",
        initial_monthly_price=27.90,
        initial_max_profiles=4,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = minor_primary
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)
    with pytest.raises(
        PermissionDeniedError, match="Minor users cannot manage a Family plan"
    ):
        use_case.execute(primary_user_id=1, dependent_user_id=2)


def test_add_family_member_provisioning_missing_birth_date_raises_violation() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    family_plan = Plan(
        plan_id=3,
        name="Família",
        initial_monthly_price=27.90,
        initial_max_profiles=4,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = primary_user
    user_repo.find_by_email.return_value = None
    user_repo.list_dependents.return_value = []

    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    with pytest.raises(BusinessRuleViolationError, match="Birth date is required"):
        use_case.execute(
            primary_user_id=1,
            email="adult-dep@test.com",
            password="secretpassword",
            display_name="Adult Dep",
            birth_date=None,
        )

    with pytest.raises(BusinessRuleViolationError, match="Birth date is required"):
        use_case.execute(
            primary_user_id=1,
            email="adult-dep@test.com",
            password="secretpassword",
            display_name="Adult Dep",
            birth_date="   ",
        )

    user_repo.save.assert_not_called()


def test_add_family_member_command_links_and_provisions() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    dependent_user = User(
        user_id=2,
        email="dep@test.com",
        password_hash="hash",
        display_name="Dep",
        age=14,
        plan_id=1,
    )
    family_plan = Plan(
        plan_id=3,
        name="Família",
        initial_monthly_price=27.90,
        initial_max_profiles=4,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.side_effect = lambda uid: (
        primary_user if uid == 1 else dependent_user
    )
    user_repo.find_by_email.return_value = None
    user_repo.list_dependents.return_value = []
    user_repo.save.side_effect = lambda u: u
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    linked = use_case.execute(
        0,
        command=AddFamilyMemberCommand(primary_user_id=1, dependent_user_id=2),
    )
    assert linked.primary_account_id == 1

    provisioned = use_case.execute(
        0,
        command=AddFamilyMemberCommand(
            primary_user_id=1,
            email="child@test.com",
            password="secretpassword",
            display_name="Child",
            birth_date="2015-03-10",
        ),
    )
    assert provisioned.primary_account_id == 1
    assert provisioned.email == "child@test.com"


def test_add_family_member_malformed_and_future_birth_date() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    family_plan = Plan(
        plan_id=3,
        name="Família",
        initial_monthly_price=27.90,
        initial_max_profiles=4,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = primary_user
    user_repo.find_by_email.return_value = None
    user_repo.list_dependents.return_value = []
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    with pytest.raises(BusinessRuleViolationError, match="Invalid birth date"):
        use_case.execute(
            primary_user_id=1,
            email="dep@test.com",
            password="secretpassword",
            display_name="Dep",
            birth_date="not-a-date",
        )

    with pytest.raises(
        BusinessRuleViolationError, match="Birth date cannot be in the future"
    ):
        use_case.execute(
            primary_user_id=1,
            email="dep@test.com",
            password="secretpassword",
            display_name="Dep",
            birth_date="2099-01-01",
        )


def test_add_family_member_incomplete_details_raises_violation() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    family_plan = Plan(
        plan_id=3,
        name="Família",
        initial_monthly_price=27.90,
        initial_max_profiles=4,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = primary_user
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    with pytest.raises(
        BusinessRuleViolationError, match="Family member details are incomplete"
    ):
        use_case.execute(primary_user_id=1, email="only-email@test.com")


def test_add_family_member_admin_fallback_synthetic_family_plan() -> None:
    admin = User(
        user_id=1,
        email="admin@test.com",
        password_hash="hash",
        display_name="Admin",
        age=30,
        plan_id=1,
        is_admin=True,
    )
    free_plan = Plan(
        plan_id=1,
        name="Free",
        initial_monthly_price=0.0,
        initial_max_profiles=1,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = admin
    user_repo.find_by_email.return_value = None
    user_repo.list_dependents.return_value = []
    user_repo.save.side_effect = lambda u: u

    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = free_plan
    plan_repo.list_all.return_value = [free_plan]

    use_case = AddFamilyMemberUseCase(user_repo=user_repo, plan_repo=plan_repo)

    created = use_case.execute(
        primary_user_id=1,
        email="dep@test.com",
        password="secretpassword",
        display_name="Dep",
        birth_date="2014-01-01",
    )
    assert created.primary_account_id == 1
    assert created.plan_id == 1


def test_add_family_member_existing_user_guards_for_hasher_and_user_id() -> None:
    primary_user = User(
        user_id=1,
        email="primary@test.com",
        password_hash="hash",
        display_name="Primary",
        age=30,
        plan_id=3,
    )
    family_plan = Plan(
        plan_id=3,
        name="Família",
        initial_monthly_price=27.90,
        initial_max_profiles=4,
    )
    existing_no_id = User(
        user_id=None,
        email="existing@test.com",
        password_hash="hashed-pw",
        display_name="Existing",
        age=25,
        plan_id=1,
    )
    user_repo = MagicMock(spec=UserRepositoryPort)
    user_repo.find_by_id.return_value = primary_user
    user_repo.find_by_email.return_value = existing_no_id
    plan_repo = MagicMock(spec=PlanRepositoryPort)
    plan_repo.find_by_id.return_value = family_plan

    uc_no_hasher = AddFamilyMemberUseCase(
        user_repo=user_repo, plan_repo=plan_repo, password_hasher=None
    )
    with pytest.raises(RuntimeError, match="Password hasher is required"):
        uc_no_hasher.execute(
            primary_user_id=1,
            email="existing@test.com",
            password="secret",
        )

    hasher = MagicMock(spec=PasswordHasherPort)
    hasher.verify_password.return_value = True
    uc_with_hasher = AddFamilyMemberUseCase(
        user_repo=user_repo, plan_repo=plan_repo, password_hasher=hasher
    )
    with pytest.raises(RuntimeError, match="missing its persisted ID"):
        uc_with_hasher.execute(
            primary_user_id=1,
            email="existing@test.com",
            password="secret",
        )

    primary_no_id = User(
        user_id=None,
        email="noid@test.com",
        password_hash="hash",
        display_name="NoId",
        age=30,
        plan_id=3,
    )
    user_repo.find_by_id.return_value = primary_no_id
    with pytest.raises(EntityNotFoundError, match="Primary user 1 not found"):
        uc_with_hasher.execute(primary_user_id=1, dependent_user_id=2)
