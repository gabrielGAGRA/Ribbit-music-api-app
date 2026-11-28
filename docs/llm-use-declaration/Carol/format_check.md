Please review and fix all code quality, linting, formatting, typing, and repository compliance issues in my current changes.

Your goal is to make my changes fully compliant with all standards and rules enforced by this repository, without changing any existing functionality or intended behavior.

1. Understand the repository first
Inspect the repository's instructions, configuration files, linting rules, formatting settings, type-checking configuration, and contribution guidelines.
Identify all applicable checks and standards, including but not limited to:
Ruff linting
Ruff formatting (ruff format --check)
Pyrefly type checking
Tests and other quality checks
CI/CD requirements
Any project-specific conventions or custom validation scripts.
Follow the repository's own configuration as the source of truth. Do not introduce alternative standards.
2. Fix all compliance issues
Inspect my current changes and identify every issue that could cause linting, formatting, typing, testing, or CI failures.
Fix all applicable issues, not just the ones explicitly listed in this prompt.
Follow existing code patterns and conventions.
Prefer minimal, localized changes.
Avoid unnecessary refactoring or unrelated modifications.
Do not suppress lint or type errors just to make checks pass (e.g., unnecessary noqa, type: ignore, or disabling rules).
Do not weaken repository configurations or modify quality gates to bypass errors.
3. Preserve functionality — STRICT REQUIREMENT
Do NOT change business logic, runtime behavior, APIs, interfaces, or intended functionality.
Do NOT change algorithms, execution flows, validation rules, or error-handling behavior unless strictly necessary to fix a compliance issue without altering semantics.
Do NOT remove functionality, simplify logic, or introduce behavioral changes.
Do NOT modify unrelated files or existing user changes.
If a compliance issue cannot be fixed without potentially changing functionality, leave it untouched and explain the issue instead of making assumptions.
4. Validate everything

After applying the fixes:

Run all relevant repository checks.
Run Ruff linting.
Run Ruff formatting checks.
Run Pyrefly type checking.
Run relevant tests and other repository-required validations.
Verify that your changes did not introduce regressions.
Re-run checks after fixing any issues until all applicable checks pass.

Do not claim that a check passed unless you actually executed it and verified its result.

5. Final report

At the end, provide a concise summary containing:

What issues were found and fixed.
Which files were modified and why.
Which checks were executed and their results.
Any remaining issues that could not be safely fixed.
Confirmation that no intentional functionality or behavioral changes were made.

Definition of done: My changes must comply with all applicable repository rules and quality gates, with the smallest possible diff and no intentional changes to existing functionality or behavior.