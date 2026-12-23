# CLAUDE.md

## Project Workflow Context

- Generated at: `2026-12-23T02:41:58+00:00`
- Workflow project type: `new-project`
- Workflow track: `lite`

## Project Context

- Full context: `docs/project-context.md`
- Architecture: `docs/project-architecture.md`
- Spec & acceptance criteria: `docs/project-spec.md`

## Working Agreements

1. Run `/workflow-status --sync` before major work.
2. Run major steps in fresh sessions: `/plan`, `/cook`, `/fix`, `/debug`, `/test`, `/code-review`, `/git`.
3. For brownfield discovery, run `/document-project` before planning.
4. For medium/large/hotfix work, run `/check-readiness` before `/cook`.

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
- Never claim \"done\" without command outputs showing pass status.
<!-- WORKFLOW-GUARDRAILS-END -->

## Notes

- Keep this file concise and project-specific.
- Add architecture and build/test conventions below this section.

<!-- WORKFLOW-INJECT-START -->
## Workflow Inject (Auto)
- Updated at: `2026-12-23T02:41:58+00:00`
- Project type: `new-project`
- Track: `lite`
- Session guidance: start a fresh session for major workflow steps.
<!-- WORKFLOW-INJECT-END -->
