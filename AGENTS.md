# AGENTS.md

## Project Workflow Context

- Workflow project type: `new-project`
- Workflow track: `lite`
- Primary flow: `/workflow-status --sync` → follow single next action.
- Major steps in fresh sessions: `/plan`, `/cook`, `/fix`, `/test`, `/code-review`.

## Project Context

- Full context: `docs/project-context.md`
- Architecture: `docs/project-architecture.md`
- Spec & acceptance criteria: `docs/project-spec.md`

## Non-Negotiable Engineering Guardrails

<!-- WORKFLOW-GUARDRAILS-START -->
1. No hard-coded secrets/config:
- Never hard-code API keys, tokens, passwords, DSN, or env-specific endpoints.
- Use environment variables or secure config providers.
2. Lint and conventions are mandatory:
- Do not mark work done unless lint/style/convention checks pass.
3. Typecheck and build are mandatory when applicable:
- Changes that affect typed/buildable code must pass typecheck and build.
4. Tests are mandatory when applicable:
- New code and changed behavior require passing tests for impacted scope.
5. Security baseline is mandatory:
- Run secret scan and dependency audit before release/review sign-off.
6. Evidence before completion claim:
- Never claim "done" without command outputs showing pass status.
<!-- WORKFLOW-GUARDRAILS-END -->

<!-- WORKFLOW-INJECT-START -->
## Workflow Inject (Auto)
- Updated at: `2026-12-23T02:41:58+00:00`
- Project type: `new-project`
- Track: `lite`
- Session guidance: start a fresh session for major workflow steps.
<!-- WORKFLOW-INJECT-END -->
